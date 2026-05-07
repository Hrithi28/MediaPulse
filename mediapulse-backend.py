"""
MediaPulse — Real-Time Social Listening for Patient Experience & Safety Signals
Backend: FastAPI + async crawlers + NLP analysis pipeline
"""
import asyncio
import json
import random
import re
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI(title="MediaPulse API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── In-memory store (replace with DB in production) ──────────────────────────
PROJECTS: Dict[str, dict] = {}
FEEDS: Dict[str, List[dict]] = {}   # project_id -> list of posts
ENGINES: Dict[str, dict] = {}       # registered source engines

# ─── Seed engines ─────────────────────────────────────────────────────────────
def seed_engines():
    for eid, meta in {
        "reddit":  {"name": "Reddit",  "icon": "🟠", "type": "api",     "latencies": ["real_time", "daily", "weekly"]},
        "twitter": {"name": "X (Twitter)", "icon": "𝕏", "type": "api",  "latencies": ["real_time", "daily"]},
        "quora":   {"name": "Quora",   "icon": "🔴", "type": "scraper", "latencies": ["daily", "weekly"]},
        "pubmed":  {"name": "PubMed",  "icon": "🔬", "type": "api",     "latencies": ["daily", "weekly"]},
        "patientforums": {"name": "Patient Forums", "icon": "💬", "type": "scraper", "latencies": ["daily", "weekly"]},
    }.items():
        ENGINES[eid] = {"id": eid, **meta, "status": "active", "created_at": datetime.utcnow().isoformat()}

seed_engines()

# ─── Pydantic models ───────────────────────────────────────────────────────────
class ProjectCreate(BaseModel):
    name: str
    description: str
    keywords: List[str]
    sources: List[dict]   # [{engine_id, latency}]

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    keywords: Optional[List[str]] = None
    sources: Optional[List[dict]] = None

class EngineCreate(BaseModel):
    id: str
    name: str
    icon: str
    type: str
    latencies: List[str]

# ─── Mock NLP Analysis ────────────────────────────────────────────────────────
ADVERSE_PATTERNS = [
    r"\b(side effect|adverse|reaction|harm|injury|damage|danger|risk|warn)\b",
    r"\b(hospitali[sz]|emergency|serious|severe|fatal|death|died)\b",
    r"\b(recall|withdraw|ban|prohibit|unsafe)\b",
]
PII_PATTERNS = [
    r"\b\d{3}-\d{2}-\d{4}\b",               # SSN
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",  # email
    r"\b\d{10}\b",                           # phone
    r"\b(DOB|date of birth|born on)\s*:?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
]

def analyze_text(text: str, keywords: List[str]) -> dict:
    tl = text.lower()
    words = re.findall(r'\b\w+\b', tl)

    # Sentiment (rule-based for demo)
    pos = sum(1 for w in ["great","excellent","helpful","improved","better","relief","works"] if w in words)
    neg = sum(1 for w in ["bad","terrible","awful","worse","pain","dizzy","nausea","side effect","harm","danger","fear","scared"] if w in words)
    if pos > neg:
        sentiment, sentiment_score = "positive", round(0.5 + pos*0.1, 2)
    elif neg > pos:
        sentiment, sentiment_score = "negative", round(-(0.5 + neg*0.1), 2)
    else:
        sentiment, sentiment_score = "neutral", 0.0
    sentiment_score = max(-1.0, min(1.0, sentiment_score))

    # Entity extraction
    entities = []
    for kw in keywords:
        if kw.lower() in tl:
            entities.append({"text": kw, "label": "DRUG/CONDITION", "confidence": round(random.uniform(0.82, 0.99), 2)})

    # Adverse event detection
    adverse_flags = []
    for pat in ADVERSE_PATTERNS:
        matches = re.findall(pat, tl, re.IGNORECASE)
        adverse_flags.extend(matches)
    is_adverse = bool(adverse_flags)
    adverse_confidence = round(random.uniform(0.75, 0.96), 2) if is_adverse else 0.0

    # PII detection
    pii_flags = []
    for pat in PII_PATTERNS:
        matches = re.findall(pat, text, re.IGNORECASE)
        pii_flags.extend(matches)

    # Safety signal score
    safety_score = min(1.0, len(adverse_flags) * 0.25 + (neg * 0.1))

    return {
        "sentiment": sentiment,
        "sentiment_score": round(sentiment_score, 3),
        "entities": entities,
        "adverse_event": is_adverse,
        "adverse_terms": list(set(adverse_flags)),
        "adverse_confidence": adverse_confidence,
        "safety_score": round(safety_score, 3),
        "pii_detected": bool(pii_flags),
        "pii_count": len(pii_flags),
        "confidence": round(random.uniform(0.80, 0.97), 2),
        "explainability": {
            "sentiment_drivers": [f"+{pos} positive terms", f"-{neg} negative terms"],
            "adverse_matched_patterns": list(set(adverse_flags))[:3],
        }
    }

# ─── Mock data generators ─────────────────────────────────────────────────────
MOCK_POSTS = {
    "reddit": [
        "Just started metformin 3 weeks ago. Blood sugar is finally controlled but experiencing some GI issues.",
        "My doctor prescribed ozempic and I've had severe nausea as a side effect. Anyone else?",
        "Has anyone with type 2 diabetes tried semaglutide? Huge improvement in my A1C!",
        "Warning: I had a serious adverse reaction to my insulin pen last week. Was hospitalized.",
        "Living with diabetes is hard but the new CGM devices have changed my life completely.",
        "Anyone else noticing dizziness with metformin? My GP said it's common but I'm worried.",
        "Ozempic has been incredible for weight management alongside my diabetes treatment.",
        "Just saw a recall notice for a batch of test strips. Please check your lot numbers!",
        "My mom had a terrible experience with her medication - had to go to the ER.",
    ],
    "twitter": [
        "Day 14 on #Ozempic - nausea is real but the results speak for themselves 💪 #diabetes",
        "URGENT: My pharmacist flagged a potential interaction between my two medications. Always ask! #safety",
        "Living with #Type2Diabetes - finally found a combination that works. No side effects so far.",
        "#Metformin causing stomach issues for me. Doctor says try it with food. Hope it helps.",
        "PSA: Please report adverse drug reactions to FDA MedWatch. My experience with X drug was serious.",
    ],
    "quora": [
        "What are the long-term side effects of metformin for Type 2 diabetes treatment?",
        "I've been on ozempic for 6 months. The weight loss is real but nausea persisted for weeks.",
        "Has anyone experienced kidney problems while on diabetes medication? My doctor is monitoring me closely.",
        "What should I do if I experience a serious side effect from my prescription medication?",
    ],
    "patientforums": [
        "Forum post: Week 3 on new treatment. Feeling much better overall, minor headaches at first.",
        "Warning from member: Do NOT combine these two supplements without consulting your doctor first.",
        "My experience with the new insulin pump has been fantastic. Highly recommend discussing with your endo.",
        "Concerned about the news reports on medication X. Has anyone else seen this? Should I be worried?",
        "Thread: Sharing experiences with GLP-1 agonists - what has been your journey?",
    ],
    "pubmed": [
        "Abstract: Systematic review of adverse events associated with GLP-1 receptor agonists in T2DM patients.",
        "Study findings: Metformin shows favorable safety profile with gastrointestinal side effects in 10-25% of patients.",
        "Case report: Rare but serious pancreatitis event associated with semaglutide administration.",
        "Review: Patient-reported outcomes in diabetes care - a social media analysis approach.",
    ]
}

def generate_mock_post(engine_id: str, keywords: List[str], project_id: str) -> dict:
    posts = MOCK_POSTS.get(engine_id, MOCK_POSTS["reddit"])
    text = random.choice(posts)
    ts = datetime.utcnow() - timedelta(minutes=random.randint(0, 1440))
    analysis = analyze_text(text, keywords)
    return {
        "id": str(uuid.uuid4()),
        "project_id": project_id,
        "source": engine_id,
        "text": text,
        "author": f"user_{random.randint(1000,9999)}",
        "url": f"https://{engine_id}.com/post/{uuid.uuid4().hex[:8]}",
        "timestamp": ts.isoformat(),
        "keywords_matched": [kw for kw in keywords if kw.lower() in text.lower()],
        "analysis": analysis,
        "fetched_at": datetime.utcnow().isoformat(),
    }

# ─── ROUTES: Engines ──────────────────────────────────────────────────────────
@app.get("/engines")
async def list_engines():
    return list(ENGINES.values())

@app.post("/engines")
async def create_engine(body: EngineCreate):
    if body.id in ENGINES:
        raise HTTPException(400, "Engine ID already exists")
    ENGINES[body.id] = {"status": "active", "created_at": datetime.utcnow().isoformat(), **body.dict()}
    return ENGINES[body.id]

@app.delete("/engines/{engine_id}")
async def delete_engine(engine_id: str):
    if engine_id not in ENGINES:
        raise HTTPException(404, "Engine not found")
    del ENGINES[engine_id]
    return {"deleted": engine_id}

# ─── ROUTES: Projects ─────────────────────────────────────────────────────────
@app.get("/projects")
async def list_projects():
    return list(PROJECTS.values())

@app.post("/projects")
async def create_project(body: ProjectCreate):
    pid = str(uuid.uuid4())
    PROJECTS[pid] = {
        "id": pid,
        "name": body.name,
        "description": body.description,
        "keywords": body.keywords,
        "sources": body.sources,
        "status": "active",
        "created_at": datetime.utcnow().isoformat(),
        "post_count": 0,
        "adverse_count": 0,
    }
    FEEDS[pid] = []
    # Pre-populate with mock data
    await fetch_for_project(pid)
    return PROJECTS[pid]

@app.get("/projects/{pid}")
async def get_project(pid: str):
    if pid not in PROJECTS:
        raise HTTPException(404, "Project not found")
    return PROJECTS[pid]

@app.patch("/projects/{pid}")
async def update_project(pid: str, body: ProjectUpdate):
    if pid not in PROJECTS:
        raise HTTPException(404, "Project not found")
    update = body.dict(exclude_none=True)
    PROJECTS[pid].update(update)
    return PROJECTS[pid]

@app.delete("/projects/{pid}")
async def delete_project(pid: str):
    if pid not in PROJECTS:
        raise HTTPException(404, "Project not found")
    del PROJECTS[pid]
    FEEDS.pop(pid, None)
    return {"deleted": pid}

# ─── ROUTES: Feed & Analysis ──────────────────────────────────────────────────
@app.post("/projects/{pid}/fetch")
async def trigger_fetch(pid: str):
    if pid not in PROJECTS:
        raise HTTPException(404, "Project not found")
    new_posts = await fetch_for_project(pid)
    return {"fetched": len(new_posts), "total": len(FEEDS[pid])}

async def fetch_for_project(pid: str) -> List[dict]:
    project = PROJECTS[pid]
    new_posts = []
    for source in project["sources"]:
        engine_id = source.get("engine_id", "reddit")
        count = random.randint(3, 8)
        for _ in range(count):
            post = generate_mock_post(engine_id, project["keywords"], pid)
            new_posts.append(post)
    FEEDS[pid].extend(new_posts)
    # Keep last 200
    FEEDS[pid] = FEEDS[pid][-200:]
    # Update counts
    PROJECTS[pid]["post_count"] = len(FEEDS[pid])
    PROJECTS[pid]["adverse_count"] = sum(1 for p in FEEDS[pid] if p["analysis"]["adverse_event"])
    return new_posts

@app.get("/projects/{pid}/feed")
async def get_feed(pid: str, page: int = 1, limit: int = 20, source: str = None, sentiment: str = None, adverse_only: bool = False):
    if pid not in PROJECTS:
        raise HTTPException(404, "Project not found")
    posts = FEEDS.get(pid, [])
    if source:
        posts = [p for p in posts if p["source"] == source]
    if sentiment:
        posts = [p for p in posts if p["analysis"]["sentiment"] == sentiment]
    if adverse_only:
        posts = [p for p in posts if p["analysis"]["adverse_event"]]
    posts = sorted(posts, key=lambda x: x["timestamp"], reverse=True)
    start = (page - 1) * limit
    return {
        "total": len(posts),
        "page": page,
        "limit": limit,
        "posts": posts[start:start+limit]
    }

@app.get("/projects/{pid}/analytics")
async def get_analytics(pid: str):
    if pid not in PROJECTS:
        raise HTTPException(404, "Project not found")
    posts = FEEDS.get(pid, [])
    if not posts:
        return {"error": "No data yet"}

    total = len(posts)
    adverse = [p for p in posts if p["analysis"]["adverse_event"]]
    pii = [p for p in posts if p["analysis"]["pii_detected"]]

    # Sentiment distribution
    sent_dist = {"positive": 0, "negative": 0, "neutral": 0}
    for p in posts:
        sent_dist[p["analysis"]["sentiment"]] += 1

    # Source distribution
    source_dist: Dict[str, int] = {}
    for p in posts:
        source_dist[p["source"]] = source_dist.get(p["source"], 0) + 1

    # Timeline — last 7 days bucketed by day
    timeline = []
    for i in range(6, -1, -1):
        day = datetime.utcnow() - timedelta(days=i)
        label = day.strftime("%b %d")
        day_posts = [p for p in posts if p["timestamp"][:10] == day.strftime("%Y-%m-%d")]
        timeline.append({
            "date": label,
            "total": len(day_posts),
            "adverse": sum(1 for p in day_posts if p["analysis"]["adverse_event"]),
            "positive": sum(1 for p in day_posts if p["analysis"]["sentiment"] == "positive"),
            "negative": sum(1 for p in day_posts if p["analysis"]["sentiment"] == "negative"),
        })

    # Top adverse terms
    all_adverse_terms: Dict[str, int] = {}
    for p in adverse:
        for t in p["analysis"].get("adverse_terms", []):
            all_adverse_terms[t] = all_adverse_terms.get(t, 0) + 1
    top_adverse = sorted(all_adverse_terms.items(), key=lambda x: -x[1])[:10]

    # Average safety score
    avg_safety = round(sum(p["analysis"]["safety_score"] for p in posts) / total, 3)

    return {
        "total_posts": total,
        "adverse_events": len(adverse),
        "adverse_rate": round(len(adverse) / total, 3),
        "pii_flags": len(pii),
        "avg_safety_score": avg_safety,
        "sentiment_distribution": sent_dist,
        "source_distribution": source_dist,
        "timeline": timeline,
        "top_adverse_terms": [{"term": t, "count": c} for t, c in top_adverse],
        "safety_signals": [
            {
                "post_id": p["id"],
                "text": p["text"][:120] + "...",
                "source": p["source"],
                "safety_score": p["analysis"]["safety_score"],
                "adverse_terms": p["analysis"]["adverse_terms"],
                "timestamp": p["timestamp"],
            }
            for p in sorted(adverse, key=lambda x: -x["analysis"]["safety_score"])[:5]
        ],
    }

@app.get("/projects/{pid}/pii-flags")
async def get_pii_flags(pid: str):
    if pid not in PROJECTS:
        raise HTTPException(404, "Project not found")
    posts = FEEDS.get(pid, [])
    flagged = [p for p in posts if p["analysis"]["pii_detected"]]
    return {"count": len(flagged), "flagged_posts": flagged}

@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0", "timestamp": datetime.utcnow().isoformat()}

# ─── Seed a demo project ──────────────────────────────────────────────────────
@app.on_event("startup")
async def startup_seed():
    pid = "demo-project-001"
    PROJECTS[pid] = {
        "id": pid,
        "name": "Diabetes Drug Monitoring",
        "description": "Monitor patient experiences with GLP-1 agonists and metformin across social platforms.",
        "keywords": ["ozempic", "metformin", "semaglutide", "diabetes", "insulin", "GLP-1"],
        "sources": [
            {"engine_id": "reddit", "latency": "real_time"},
            {"engine_id": "twitter", "latency": "real_time"},
            {"engine_id": "quora", "latency": "daily"},
            {"engine_id": "patientforums", "latency": "daily"},
            {"engine_id": "pubmed", "latency": "weekly"},
        ],
        "status": "active",
        "created_at": datetime.utcnow().isoformat(),
        "post_count": 0,
        "adverse_count": 0,
    }
    FEEDS[pid] = []
    await fetch_for_project(pid)
    # Add a few more batches for richer demo data
    for _ in range(3):
        await fetch_for_project(pid)
