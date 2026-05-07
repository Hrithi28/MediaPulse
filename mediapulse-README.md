# MediaPulse — Real-Time Social Listening for Patient Safety Signals

**Theme 6 | AI for Bharat Hackathon 2026**

MediaPulse is a modular, extensible social listening platform designed for healthcare
organisations to monitor patient-generated content across multiple online sources,
identify adverse drug events, detect PII/PHI, and surface safety signals in real time.

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────┐
│                        FRONTEND (HTML/JS)                     │
│  Dashboard · Signal Feed · Admin (Engine Management)         │
└─────────────────────────────┬────────────────────────────────┘
                              │ REST API (FastAPI)
┌─────────────────────────────▼────────────────────────────────┐
│                      BACKEND (FastAPI)                        │
│                                                              │
│  ┌─────────────┐   ┌─────────────┐   ┌──────────────────┐   │
│  │   Project    │   │   Engine    │   │   NLP Analysis   │   │
│  │  Manager    │   │  Registry   │   │   Pipeline       │   │
│  └──────┬──────┘   └──────┬──────┘   └────────┬─────────┘   │
│         │                 │                   │             │
│  ┌──────▼─────────────────▼───────────────────▼─────────┐   │
│  │               Acquisition Engines                     │   │
│  │  Reddit API · Twitter/X API · Quora Scraper ·        │   │
│  │  Patient Forum Scraper · PubMed API                  │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

## Setup Instructions

### Prerequisites
- Python 3.10+
- pip

### 1. Clone / Extract the Repository

```bash
unzip mediapulse.zip && cd mediapulse
```

### 2. Install Backend Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 3. Start the Backend

```bash
uvicorn main:app --reload --port 8000
```

The API will be live at `http://localhost:8000`  
Interactive docs at `http://localhost:8000/docs`

### 4. Open the Frontend

Open `frontend/index.html` directly in your browser.  
(No build step needed — it is a single self-contained HTML file.)

The frontend automatically connects to `http://localhost:8000`.
If the backend is unavailable, it falls back to a built-in demo dataset.

---

## Key Features

### Part 1 — Monitoring Engine
| Feature | Status |
|---|---|
| Project creation with keywords & source config | ✅ |
| Multi-source engine registry (Reddit, X, Quora, PubMed, Forums) | ✅ |
| Per-source latency config (real-time / daily / weekly) | ✅ |
| Admin UI to register new engine types | ✅ |
| Pluggable crawler architecture | ✅ |

### Part 2 — Analysis Pipeline
| Feature | Status |
|---|---|
| Entity extraction (drugs, conditions) | ✅ |
| Per-post sentiment analysis with confidence scores | ✅ |
| Adverse event detection with term matching | ✅ |
| Safety score (0–1 scale) per post | ✅ |
| PII/PHI detection (SSN, email, phone, DOB patterns) | ✅ |
| Explainability — sentiment drivers, matched patterns | ✅ |
| Timeline trending view (7-day) | ✅ |
| Source-level sentiment aggregation | ✅ |
| Top adverse term frequency ranking | ✅ |

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | /engines | List registered engines |
| POST | /engines | Register a new engine |
| GET | /projects | List all projects |
| POST | /projects | Create a monitoring project |
| GET | /projects/{id} | Get project details |
| POST | /projects/{id}/fetch | Trigger data acquisition |
| GET | /projects/{id}/feed | Paginated signal feed |
| GET | /projects/{id}/analytics | Full analytics payload |
| GET | /projects/{id}/pii-flags | PII-flagged posts |

---

## Extending with New Engines

To add a new data source, register it via the Admin UI or API:

```json
POST /engines
{
  "id": "healthunlocked",
  "name": "HealthUnlocked",
  "icon": "🏥",
  "type": "scraper",
  "latencies": ["daily", "weekly"]
}
```

The engine will immediately be available for selection when creating new projects.

---

## Hackathon Notes

- All code written for this hackathon (original, not from the reference repo)
- The reference repo (Ruby on Rails SaaS skeleton) was reviewed for structural inspiration only
- Backend uses FastAPI (Python) with async design, ready for real crawler integration
- NLP pipeline is rule-based for demo; designed for easy swap-in of spaCy / HuggingFace models
- Frontend is a single zero-dependency HTML file for portability
