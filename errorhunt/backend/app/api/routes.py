import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..auth import current_user, make_token, pwd
from ..db import get_db
from ..models import User, Incident, Investigation, Feedback
from ..memory.hindsight_service import memory as default_memory, MemoryUnavailable
from ..services.llm import llm as default_llm, LLMUnavailable
from ..agents.orchestrator import investigate
from ..band import client as band

log = logging.getLogger("errorhunt.api")
router = APIRouter(prefix="/api")

def get_llm(): return default_llm
def get_memory(): return default_memory

SEVERITIES = {"low", "medium", "high", "critical"}
OUTCOMES = {"successful", "partial", "unsuccessful", "unresolved"}

class Creds(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)

class IncidentIn(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    service: str = Field(min_length=1, max_length=100)
    severity: str
    description: str = ""
    logs: str = ""

class FeedbackIn(BaseModel):
    outcome: str
    actual_root_cause: str = ""
    solution_applied: str = ""
    failed_approaches: str = ""
    notes: str = ""

def inc_out(i: Incident):
    return {"id": i.id, "title": i.title, "service": i.service, "severity": i.severity, "status": i.status,
            "description": i.description, "is_synthetic": i.is_synthetic, "created_at": i.created_at.isoformat(),
            "has_logs": bool(i.logs)}

def get_incident(db, iid) -> Incident:
    i = db.get(Incident, iid)
    if not i:
        raise HTTPException(404, "Incident not found")
    return i

# ---- auth
@router.post("/auth/register")
def register(c: Creds, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == c.email.lower())):
        raise HTTPException(409, "Email already registered")
    first = db.scalar(select(func.count(User.id))) == 0
    u = User(email=c.email.lower(), password_hash=pwd.hash(c.password), role="admin" if first else "engineer")
    db.add(u); db.commit()
    return {"access_token": make_token(u), "token_type": "bearer", "role": u.role}

@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == form.username.lower()))
    if not u or not pwd.verify(form.password, u.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token": make_token(u), "token_type": "bearer", "role": u.role}

# ---- incidents
@router.post("/incidents", status_code=201)
def create_incident(b: IncidentIn, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if b.severity not in SEVERITIES:
        raise HTTPException(422, f"severity must be one of {sorted(SEVERITIES)}")
    i = Incident(**b.model_dump()); db.add(i); db.commit()
    return inc_out(i)

@router.post("/incidents/{iid}/logs")
async def upload_logs(iid: int, file: UploadFile = File(...), db: Session = Depends(get_db), _: User = Depends(current_user)):
    i = get_incident(db, iid)
    raw = await file.read(1_000_001)
    if len(raw) > 1_000_000:
        raise HTTPException(413, "Log file too large (max 1 MB)")
    i.logs = raw.decode("utf-8", errors="replace"); db.commit()
    return inc_out(i)

@router.get("/incidents")
def list_incidents(q: str = "", severity: str = "", status: str = "", service: str = "",
                   db: Session = Depends(get_db), _: User = Depends(current_user)):
    s = select(Incident).order_by(Incident.created_at.desc())
    if q: s = s.where(Incident.title.ilike(f"%{q}%") | Incident.description.ilike(f"%{q}%"))
    if severity: s = s.where(Incident.severity == severity)
    if status: s = s.where(Incident.status == status)
    if service: s = s.where(Incident.service == service)
    return [inc_out(i) for i in db.scalars(s)]

@router.get("/incidents/{iid}")
def incident_detail(iid: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    i = get_incident(db, iid)
    return {**inc_out(i), "logs": i.logs,
            "investigations": [{"id": v.id, "memory_enabled": v.memory_enabled, "duration_ms": v.duration_ms, "report": v.report,
                                "recalled": v.recalled, "agent_events": v.agent_events, "warnings": v.warnings,
                                "created_at": v.created_at.isoformat()} for v in i.investigations],
            "feedback": [{"id": f.id, "outcome": f.outcome, "actual_root_cause": f.actual_root_cause,
                          "solution_applied": f.solution_applied, "retained": f.retained, "retain_error": f.retain_error} for f in i.feedback]}

# ---- investigation
def run_and_store(db, inc, use_memory, llm, memory):
    try:
        res = investigate(inc, llm, memory, use_memory)
    except LLMUnavailable as e:
        raise HTTPException(503, f"LLM unavailable: {e}")
    v = Investigation(incident_id=inc.id, memory_enabled=use_memory, duration_ms=res["duration_ms"], report=res["report"],
                      recalled=res["recalled"], agent_events=res["events"], warnings=res["warnings"])
    db.add(v)
    if inc.status == "open": inc.status = "investigating"
    db.commit()
    return v

def inv_out(v): return {"id": v.id, "incident_id": v.incident_id, "memory_enabled": v.memory_enabled, "duration_ms": v.duration_ms,
                        "report": v.report, "recalled": v.recalled, "agent_events": v.agent_events, "warnings": v.warnings}

@router.post("/incidents/{iid}/investigate")
def run_investigation(iid: int, use_memory: bool = True, db: Session = Depends(get_db), _: User = Depends(current_user),
                      llm=Depends(get_llm), memory=Depends(get_memory)):
    return inv_out(run_and_store(db, get_incident(db, iid), use_memory, llm, memory))

@router.post("/incidents/{iid}/compare")
def compare(iid: int, db: Session = Depends(get_db), _: User = Depends(current_user),
            llm=Depends(get_llm), memory=Depends(get_memory)):
    inc = get_incident(db, iid)
    without = run_and_store(db, inc, False, llm, memory)
    with_m = run_and_store(db, inc, True, llm, memory)
    return {"without_memory": inv_out(without), "with_memory": inv_out(with_m),
            "note": "Same input for both runs. Durations are measured wall-clock times; no accuracy score is computed."}

# ---- feedback -> retain
@router.post("/incidents/{iid}/feedback")
def submit_feedback(iid: int, b: FeedbackIn, db: Session = Depends(get_db), _: User = Depends(current_user),
                    memory=Depends(get_memory)):
    if b.outcome not in OUTCOMES:
        raise HTTPException(422, f"outcome must be one of {sorted(OUTCOMES)}")
    inc = get_incident(db, iid)
    fb = Feedback(incident_id=iid, **b.model_dump())
    try:
        memory.retain_verified(inc.id, inc.service, inc.severity, inc.title, b.outcome, b.actual_root_cause,
                               b.solution_applied, b.failed_approaches, b.notes)
        fb.retained = True
    except MemoryUnavailable as e:
        fb.retain_error = str(e)
        log.warning("retain failed for incident %s: %s", iid, e)
    inc.status = {"successful": "resolved", "partial": "partially_resolved",
                  "unsuccessful": "unresolved", "unresolved": "unresolved"}[b.outcome]
    db.add(fb); db.commit()
    return {"feedback_id": fb.id, "status": inc.status, "retained_in_hindsight": fb.retained, "retain_error": fb.retain_error or None}

# ---- memory
@router.get("/memory/status")
def memory_status(_: User = Depends(current_user), memory=Depends(get_memory)):
    return {"hindsight_configured": memory.configured, "bank_id": memory.bank_id, "band": band.status()}

@router.get("/memory/recall")
def memory_recall(q: str, _: User = Depends(current_user), memory=Depends(get_memory)):
    try:
        return [m.__dict__ for m in memory.recall(q)]
    except MemoryUnavailable as e:
        raise HTTPException(503, str(e))

@router.post("/memory/reflect")
def memory_reflect(query: str = "What recurring errors, root causes, services and solution patterns appear across incidents?",
                   _: User = Depends(current_user), memory=Depends(get_memory)):
    try:
        return memory.reflect(query)
    except MemoryUnavailable as e:
        raise HTTPException(503, str(e))

# ---- analytics (computed from real DB rows only)
@router.get("/analytics/summary")
def analytics(db: Session = Depends(get_db), _: User = Depends(current_user)):
    def counts(col): return {k: n for k, n in db.execute(select(col, func.count()).group_by(col))}
    return {"total_incidents": db.scalar(select(func.count(Incident.id))),
            "by_severity": counts(Incident.severity), "by_status": counts(Incident.status), "by_service": counts(Incident.service),
            "feedback_retained": db.scalar(select(func.count(Feedback.id)).where(Feedback.retained.is_(True))),
            "feedback_not_retained": db.scalar(select(func.count(Feedback.id)).where(Feedback.retained.is_(False))),
            "investigations": db.scalar(select(func.count(Investigation.id)))}
