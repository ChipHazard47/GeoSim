"""
Sentiment Analysis — RoBERTa-based with keyword fallback.

Uses cardiffnlp/twitter-roberta-base-sentiment-latest.
Model weights (~300MB) download once to HuggingFace cache on first use.
Falls back to keyword scoring if torch/transformers unavailable.
"""

import logging
import re
import threading
from typing import List, Optional

logger = logging.getLogger("geosim.sentiment")

# ── Keyword fallback (used if model fails to load) ────────────────────────────
_POSITIVE = {
    "deal",
    "growth",
    "peace",
    "agreement",
    "improve",
    "recover",
    "rise",
    "gain",
    "success",
    "cooperation",
    "advance",
    "positive",
    "rally",
    "surge",
    "boom",
    "progress",
    "reform",
    "ceasefire",
    "stabilize",
    "breakthrough",
    "alliance",
    "invest",
    "expand",
    "innovate",
    "prosper",
    "resolve",
    "accord",
    "truce",
}
_NEGATIVE = {
    "war",
    "attack",
    "crisis",
    "collapse",
    "sanctions",
    "conflict",
    "threat",
    "death",
    "bomb",
    "terror",
    "crash",
    "recession",
    "fail",
    "invasion",
    "protest",
    "arrest",
    "coup",
    "escalat",
    "strike",
    "tension",
    "riot",
    "drought",
    "flood",
    "default",
    "inflation",
    "unemployment",
    "bankrupt",
    "violat",
    "massacre",
    "assassin",
    "hack",
    "cyberattack",
    "shortage",
    "embargo",
    "expel",
    "deport",
    "restrict",
}


def _keyword_score(text: str) -> float:
    t = text.lower()
    pos = sum(1 for w in _POSITIVE if w in t)
    neg = sum(1 for w in _NEGATIVE if w in t)
    total = pos + neg
    if total == 0:
        return 0.0
    return round((pos - neg) / total, 3)


# ── RoBERTa singleton ─────────────────────────────────────────────────────────


class SentimentAnalyser:
    """
    Thread-safe singleton. Loads model lazily on first call.
    score(text) → float in [-1.0, +1.0]
      -1.0 = strongly negative
       0.0 = neutral
      +1.0 = strongly positive
    """

    _instance: Optional["SentimentAnalyser"] = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._ready = False
                cls._instance._pipeline = None
                cls._instance._label_map = {
                    "LABEL_0": -1.0,  # negative
                    "LABEL_1": 0.0,  # neutral
                    "LABEL_2": +1.0,  # positive
                }
        return cls._instance

    def _load(self):
        if self._ready:
            return
        try:
            from transformers import (
                pipeline,
                AutoTokenizer,
                AutoModelForSequenceClassification,
            )
            import torch

            model_name = "cardiffnlp/twitter-roberta-base-sentiment-latest"
            logger.info(f"Loading sentiment model: {model_name}")

            tokenizer = AutoTokenizer.from_pretrained(model_name)
            model = AutoModelForSequenceClassification.from_pretrained(model_name)
            model.eval()

            self._pipeline = pipeline(
                "sentiment-analysis",
                model=model,
                tokenizer=tokenizer,
                device=-1,  # CPU
                truncation=True,
                max_length=128,
                top_k=None,  # return all labels
            )
            # Update label map from model config
            id2label = model.config.id2label
            self._label_map = {}
            for idx, label in id2label.items():
                label_upper = label.upper()
                if "NEG" in label_upper:
                    self._label_map[label] = -1.0
                elif "POS" in label_upper:
                    self._label_map[label] = +1.0
                else:
                    self._label_map[label] = 0.0

            self._ready = True
            logger.info("Sentiment model loaded successfully")
        except Exception as e:
            logger.warning(f"Sentiment model load failed, using keyword fallback: {e}")
            self._ready = False
            self._pipeline = None

    def _clean(self, text: str) -> str:
        """Strip URLs, mentions, hashtags for cleaner sentiment."""
        text = re.sub(r"http\S+", "", text)
        text = re.sub(r"@\w+", "", text)
        text = re.sub(r"#\w+", "", text)
        return text[:512].strip()

    def score(self, text: str) -> float:
        """Score a single text. Returns float -1.0 to +1.0."""
        if not text or not text.strip():
            return 0.0
        if not self._ready:
            self._load()
        if not self._ready or self._pipeline is None:
            return _keyword_score(text)

        try:
            cleaned = self._clean(text)
            results = self._pipeline(cleaned)[0]  # list of {label, score} dicts
            # Weighted sum: each label contributes label_value × confidence
            total = 0.0
            for r in results:
                val = self._label_map.get(r["label"], 0.0)
                total += val * r["score"]
            return round(total, 3)
        except Exception as e:
            logger.debug(f"Sentiment pipeline error: {e}")
            return _keyword_score(text)

    def score_batch(self, texts: List[str], batch_size: int = 32) -> List[float]:
        """Score a list of texts efficiently in batches."""
        if not texts:
            return []
        if not self._ready:
            self._load()
        if not self._ready or self._pipeline is None:
            return [_keyword_score(t) for t in texts]

        results = []
        cleaned = [self._clean(t) for t in texts]
        for i in range(0, len(cleaned), batch_size):
            batch = cleaned[i : i + batch_size]
            try:
                batch_results = self._pipeline(batch)
                for item_results in batch_results:
                    total = 0.0
                    for r in item_results:
                        val = self._label_map.get(r["label"], 0.0)
                        total += val * r["score"]
                    results.append(round(total, 3))
            except Exception as e:
                logger.debug(f"Batch sentiment error: {e}")
                results.extend([_keyword_score(t) for t in batch])
        return results


# Module-level singleton
_analyser = SentimentAnalyser()


def score(text: str) -> float:
    return _analyser.score(text)


def score_batch(texts: List[str]) -> List[float]:
    return _analyser.score_batch(texts)


def preload():
    """Call at startup to trigger model download in background."""

    def _bg():
        _analyser._load()

    t = threading.Thread(target=_bg, daemon=True, name="sentiment-preload")
    t.start()
    return t
