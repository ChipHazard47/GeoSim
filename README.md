# GeoSim — Geopolitical Intelligence System

A real-time geopolitical simulation and prediction platform powered by a 1,000-agent AI swarm, live global data ingestion, and Grok AI synthesis. Features a 3D interactive globe, stock market prediction with manipulation detection, and multi-horizon world event forecasting.

---

## What It Does

GeoSim continuously ingests real-world data from dozens of sources, runs it through a swarm of 1,000 AI agents with distinct factions, personalities, and hidden agendas, then uses Grok AI to synthesise predictions about world events and stock market movements.

**World Event Predictions** — 1 week, 1 month, 1 year, 5 years, and 10 years out, with probability scores and rationale grounded in live data.

**Stock Market Predictions** — Top buy picks updated each session, with entry zones, targets, stop-losses, manipulation detection flags, and a mechanical 500-agent confidence vote.

**Live Globe** — 3D rotating Earth (NASA Blue Marble textures, real day/night based on your system clock) with colour-coded overlays for conflict intensity, economic sentiment, and geopolitical hotspots per country.

**Swarm Debates** — Watch 500 geopolitical agents argue in real-time, each with a faction (Western Alliance, Eurasian Bloc, Financial Oligarchy, etc.), a personality (ruthless, paranoid, pragmatic), and a hidden agenda.

---

## System Requirements

- Windows 10/11 (the `start.bat` launcher is Windows-native; backend runs on any OS with minor changes)
- Python 3.11 or 3.12
- Node.js 18 or later
- ~1.5 GB free disk space (mainly for PyTorch CPU + RoBERTa model weights, downloaded once)
- Internet connection (for live data feeds and Grok API)

---

## Quick Start

### Step 1 — Get a Grok API Key

1. Go to [console.x.ai](https://console.x.ai)
2. Sign in with your X (Twitter) account
3. Create an API key
4. Copy it — you'll need it in the next step

### Step 2 — Set Your API Key

The project does **not** include a `.env` file — it only includes `.env.example` as a safe template. `setup.bat` automatically creates `.env` from the example, but you must add your own key.

Open `.env` in any text editor (Notepad is fine) and replace the placeholder:

```
LLM_API_KEY=your-grok-api-key-here
```

Change it to your real key:

```
LLM_API_KEY=xai-xxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

> **Security note:** `.env` is listed in `.gitignore` and will never be committed to GitHub. Never paste a real API key into `.env.example`, `README.md`, or any other file that gets committed.

The `.env` file also contains these settings you can tune:

```env
LLM_MODEL_NAME=grok-4              # or grok-3, grok-2-1212 etc.
FLASK_PORT=5001                     # backend port
SWARM_AGENT_COUNT=1000             # total agents (500 geo + 500 market)
SIMULATION_INTERVAL_SECONDS=60    # how often debates run
INGESTION_INTERVAL_SECONDS=300    # how often data is fetched (every 5 min)
```

> **Cost tip:** To reduce API spend, set `SIMULATION_INTERVAL_SECONDS=1800` (30 min) and the system runs just as accurately for ~$3-5/day instead of ~$50/day. See the [API Cost](#api-cost) section below.

### Step 3 — Run the Setup Script (one time only)

Open a Command Prompt (`cmd.exe`) — **not PowerShell** — navigate to the project folder and run:

```cmd
cd G:\Mirofish
setup.bat
```

This will:
- Create a Python virtual environment called `fish`
- Install all Python dependencies (Flask, Grok SDK, RoBERTa/PyTorch, yFinance, etc.)
- Install all Node.js frontend dependencies (Vue 3, Three.js, Vite)

The first time you run this it will download the RoBERTa sentiment model (~300 MB) from HuggingFace. This only happens once and is cached automatically.

### Step 4 — Launch

Double-click `start.bat` in the project folder (or run it from `cmd.exe`):

```cmd
G:\Mirofish\start.bat
```

This opens two windows:
- **GeoSim Backend** — Python/Flask server on `http://localhost:5001`
- **GeoSim Frontend** — Vite dev server on `http://localhost:3000`

Open your browser and go to: **http://localhost:3000**

---

## First Run Behaviour

The system boots in stages:

| Time after start | What happens |
|---|---|
| 0–5s | Both servers start, globe loads with NASA textures |
| 5–30s | RoBERTa sentiment model loads in background |
| ~30s | First data ingestion cycle begins (RSS, market, FRED, SEC) |
| ~60s | First geo debate round runs |
| ~2 min | Stock OHLCV data downloaded for 118 tickers |
| ~5 min | First predictions generated |
| ~10 min | Stock picks with full ensemble analysis appear |

The globe overlays (conflict heatmap, sentiment map) and ticker strip populate as data flows in. The **Swarm**, **Predict**, **Stocks**, and **Oracle** panels in the top-right nav all update automatically.

---

## The Interface

### Globe (main view)
- **Drag** to rotate
- **Scroll** to zoom in/out
- **Layer buttons** (top-right of globe): switch between Sentiment, Conflict, and Economy overlays
- **Colour coding**: green spikes = positive sentiment, red = conflict/negative, orange rings = prediction hotspots
- **Trends ribbon** (top-left): top trending topics weighted by source credibility and recency

### Top Nav Panels

| Button | What it shows |
|---|---|
| **Swarm** | Live faction debates — transcripts, faction stances, round counter |
| **Predict** | World event predictions across 5 time horizons with probability bars |
| **Stocks** | AI stock picks with entry/target/stop, manipulation alerts, sparklines |
| **Oracle** | Ask the AI anything — streams a response using all current live data |

### Bottom Ticker
Scrolling live feed of market prices and 24h crypto changes.

### Night Mode
Toggle the moon icon (top-right) to switch to a darker UI. The globe automatically uses the NASA Black Marble (city lights) texture at night and the Blue Marble (day) texture during daylight hours.

---

## Data Sources

### Free, no API keys required

| Source | Data |
|---|---|
| BBC, Reuters, NYT, Al Jazeera, Defense News | World news (politics, conflicts, economics, tech) |
| Reddit (r/worldnews, r/geopolitics, r/economics) | Social sentiment |
| Reddit (r/wallstreetbets) | Retail trader sentiment, ticker mentions |
| yFinance | OHLCV for 118 stocks, ETFs, commodities, FX; VIX |
| CoinGecko public API | BTC, ETH, SOL, XRP, ADA prices |
| FRED (Federal Reserve) | Yield curve spread, fed funds rate, jobless claims |
| SEC EDGAR Form 4 RSS | Insider buy/sell filings |

All sources are public and free. No additional API keys are needed beyond Grok.

---

## The AI Swarm

### 500 Geopolitical Agents
Each agent has a **faction** (Western Alliance, Eurasian Bloc, Global South, Corporate Elite, Intelligence Community, Financial Oligarchy, Far-Right Nationalist, and more), a **personality** (ruthless, paranoid, pragmatic, idealistic, etc.), and a **hidden goal** (destabilize financial markets, trigger regime change, preserve current world order, etc.).

Agents debate in groups every cycle, with topic selection driven by the highest-scoring news stories (scored by recency × source credibility × sentiment intensity). After each debate, agent beliefs are updated and persist into the next round, creating a genuine evolving consensus rather than stateless random outputs.

### 500 Market Agents
Specialised for financial analysis — Hedge Fund Wolves, Quant Algos, Retail Army, Short Sellers, Market Makers, Insider Network, and more. Each has a trading personality (momentum, contrarian, value, predatory, etc.), a time horizon (intraday/swing/position), and a hidden agenda (suppress price to accumulate, trigger stop-losses below support, distribute into retail strength, etc.).

The market swarm runs a **mechanical weighted vote** on every ticker candidate before the LLM debate — 500 agents vote based on their bias, the technical score, options flow, OBV trend, and manipulation signals. Their `capital_weight` determines how much influence each agent has. Over time, agents that back correct picks gain influence; agents that back wrong picks lose it.

---

## Stock Prediction Methodology

### Technical Indicators (pure Python, no TA-Lib required)
RSI (14), EMA (12/26), MACD, Bollinger Bands, ATR, Volume Spike ratio, On-Balance Volume trend, 5/10/63-day momentum, 52-week proximity

### New Data Signals
- **Options put/call ratio** — PCR < 0.7 = calls dominant (bullish); PCR > 2.0 = extreme fear / short squeeze setup
- **Earnings calendar** — tickers with earnings within 7 days flagged; oversold + near earnings = high-priority setup
- **SEC insider trades** — insider buys within 7 days add to composite score; insider sells reduce it
- **Reddit WSB mentions** — upvote-weighted ticker sentiment from retail crowd

### Manipulation Detection
| Flag | What it means |
|---|---|
| `QUIET_ACCUMULATION` | Low-volatility drift up on above-average volume — big money loading quietly |
| `SHORT_LADDER_ATTACK` | 4+ consecutive down closes on rising volume — short sellers attacking; potential squeeze |
| `PUMP_DUMP_REVERSAL` | 10%+ gain + volume spike + now reversing — likely being distributed into retail |
| `WASH_TRADING_PROXY` | Massive volume but near-zero price movement — artificial activity |
| `LONG_WICK_CANDLE` | Huge intraday range, close near open — spoofing/fake order pressure |

### 3x Temperature Ensemble
The final picks are generated three times at temperatures 0.5, 0.72, and 0.9 running concurrently. Only tickers that appear in at least 2 of 3 runs make the final list. Confidence scores are averaged across agreeing runs. This eliminates hallucinated one-off picks.

---

## API Cost

All data ingestion is free. The only cost is Grok API calls.

| Scenario | Daily cost (approx) |
|---|---|
| Default config (aggressive, 60s intervals) | ~$40-50/day |
| Recommended config (30 min intervals) | ~$3-5/day |
| Light config (2 hour intervals) | ~$0.50-1/day |

**To set the recommended config**, edit `.env`:
```env
SIMULATION_INTERVAL_SECONDS=1800
INGESTION_INTERVAL_SECONDS=900
```

The prediction quality is essentially the same at 30-minute intervals because geopolitical situations and market conditions don't change meaningfully faster than that.

---

## Project Structure

```
GeoSim/
├── .env                          ← API keys and config (edit this)
├── start.bat                     ← Double-click to launch everything
├── setup.bat                     ← Run once to install dependencies
├── fix-npm-path.ps1              ← Run if npm not found in PowerShell
│
├── backend/
│   ├── run.py                    ← Flask entry point
│   ├── requirements.txt          ← Python dependencies
│   └── app/
│       ├── config.py             ← Config class (reads .env)
│       ├── __init__.py           ← Flask app factory + service startup
│       ├── api/
│       │   └── geo.py            ← All REST endpoints
│       ├── services/geo/
│       │   ├── ingestion.py      ← Async data fetching (RSS, market, FRED, SEC, WSB)
│       │   ├── swarm.py          ← 500 geo agents + weighted voting
│       │   ├── debate_engine.py  ← Topic scoring + debate loop
│       │   ├── predictor.py      ← Ranked context + geo predictions
│       │   ├── stock_ingestion.py← OHLCV + technicals + options + earnings
│       │   ├── stock_swarm.py    ← 500 market agents + mechanical vote
│       │   ├── stock_predictor.py← 3x ensemble stock picks
│       │   └── scheduler.py      ← Background loop orchestration
│       └── utils/
│           ├── llm_client.py     ← Grok API client (injects today's date)
│           └── sentiment.py      ← RoBERTa singleton + keyword fallback
│
├── frontend/
│   ├── package.json
│   └── src/
│       ├── App.vue               ← Main layout, nav, night mode
│       ├── api/geo.js            ← All API calls + SSE streaming
│       └── components/
│           ├── GlobeView.vue     ← Three.js 3D globe
│           ├── DebatesPanel.vue  ← Swarm debate viewer
│           ├── PredictionsPanel.vue ← Multi-horizon predictions
│           ├── StocksPanel.vue   ← Stock picks + sparklines
│           ├── QueryPanel.vue    ← Oracle streaming chat
│           └── MarketTicker.vue  ← Bottom scrolling ticker
│
├── fish/                         ← Python virtual environment (created by setup.bat)
└── frontend/public/
    ├── earth_day.jpg             ← NASA Blue Marble texture
    └── earth_night.jpg           ← NASA Black Marble (city lights)
```

---

## API Endpoints

The backend exposes these endpoints at `http://localhost:5001`:

| Endpoint | Description |
|---|---|
| `GET /api/geo/status` | System health, agent count, ingestion status |
| `GET /api/geo/globe` | Country sentiment/conflict/economic maps for globe |
| `GET /api/geo/market` | Market tickers + crypto prices |
| `GET /api/geo/swarm` | Swarm state, faction breakdown, consensus |
| `GET /api/geo/debates` | Last 20 debate transcripts |
| `GET /api/geo/predictions` | Current predictions (all 5 horizons) |
| `GET /api/geo/predictions/history` | Past prediction log |
| `GET /api/geo/news` | Raw news feed (filterable by category) |
| `GET /api/geo/stocks` | Current stock picks + market swarm state |
| `GET /api/geo/stocks/raw?ticker=AAPL` | Full technical data for one ticker |
| `GET /api/geo/stocks/debates` | Market swarm debate transcripts |
| `POST /api/geo/query` | Ask a question (blocking, returns JSON) |
| `GET /api/geo/query/stream?question=...` | Ask a question (SSE streaming) |

---

## Troubleshooting

**`npm` not found in PowerShell**
Run `setup.bat` from `cmd.exe` (not PowerShell). Or run `fix-npm-path.ps1` as Administrator once to add Node to your PowerShell path permanently.

**Globe is black / textures not loading**
Make sure `earth_day.jpg` and `earth_night.jpg` are in `frontend/public/`. See the README section on Earth textures if you need to re-download them.

**No predictions appearing after 10 minutes**
Check that your `LLM_API_KEY` in `.env` is correct and has credits. Check the backend window for error messages.

**`ModuleNotFoundError`**
Run `setup.bat` again. If it fails, open `cmd.exe` and run:
```cmd
G:\Mirofish\fish\Scripts\pip.exe install -r G:\Mirofish\backend\requirements.txt
```

**RoBERTa model download is slow**
The 300MB model downloads once from HuggingFace on first startup. This is normal. Subsequent starts load from cache instantly. If you want to skip it entirely, the system automatically falls back to keyword-based sentiment scoring.

**High API costs**
Increase the intervals in `.env` — `SIMULATION_INTERVAL_SECONDS=1800` drops cost by ~90% with minimal accuracy impact.

---

## Earth Textures

The globe uses NASA public domain imagery:

- **Day**: Blue Marble Next Generation — `https://eoimages.gsfc.nasa.gov/images/imagerecords/74000/74117/world.200408.3x5400x2700.jpg`
- **Night**: Black Marble (city lights) — `https://eoimages.gsfc.nasa.gov/images/imagerecords/144000/144898/BlackMarble_2016_01deg.jpg`

Download both, rename to `earth_day.jpg` and `earth_night.jpg`, and place in `frontend/public/`.

---

## Disclaimer

This system is for educational and research purposes only. Stock picks, probability estimates, and geopolitical predictions are AI-generated outputs based on pattern recognition and should not be treated as financial, investment, or intelligence advice. Always do your own research before making any financial decisions.

If you’ve enjoyed this project or found it helpful, consider supporting me with a small donation — think of it as buying me a coffee for just $3. ☕️
https://www.patreon.com/posts/153860467
Your support helps keep this work going and is always deeply appreciated!
