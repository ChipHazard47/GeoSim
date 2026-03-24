"""
LLM Client - Grok via xAI (OpenAI-compatible)
Automatically injects today's date into every system message so the model
never defaults to stale training-data dates.
"""

import json
import re
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Iterator
from openai import OpenAI

from ..config import Config


def _date_prefix() -> str:
    """Returns a date/time string injected into every system prompt."""
    now = datetime.now()
    utc = datetime.now(timezone.utc)
    return (
        f"[SYSTEM CONTEXT — IMMUTABLE]\n"
        f"Current date: {now.strftime('%A, %d %B %Y')}\n"
        f"Current UTC time: {utc.strftime('%H:%M UTC')}\n"
        f"You have access to real-time data provided below. "
        f"Do NOT rely on training data for current events, prices, or dates. "
        f"The year is {now.year}.\n"
        f"[END SYSTEM CONTEXT]\n\n"
    )


def _inject_date(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Prepend the date prefix to the first system message found.
    If no system message exists, insert one at position 0.
    Returns a new list — does not mutate the original.
    """
    msgs = list(messages)
    prefix = _date_prefix()
    for i, m in enumerate(msgs):
        if m.get("role") == "system":
            msgs[i] = {**m, "content": prefix + m["content"]}
            return msgs
    # No system message — prepend one
    msgs.insert(0, {"role": "system", "content": prefix})
    return msgs


class LLMClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.api_key = api_key or Config.LLM_API_KEY
        self.base_url = base_url or Config.LLM_BASE_URL
        self.model = model or Config.LLM_MODEL_NAME

        if not self.api_key:
            raise ValueError("LLM_API_KEY is not configured")

        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[Dict] = None,
    ) -> str:
        messages = _inject_date(messages)
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        response = self.client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content
        content = re.sub(r"<think>[\s\S]*?</think>", "", content).strip()
        return content

    def chat_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> Dict[str, Any]:
        response = self.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
        cleaned = response.strip()
        cleaned = re.sub(r"^```(?:json)?\s*\n?", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\n?```\s*$", "", cleaned).strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            raise ValueError(f"LLM returned invalid JSON: {cleaned[:200]}")

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> Iterator[str]:
        messages = _inject_date(messages)
        stream = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
