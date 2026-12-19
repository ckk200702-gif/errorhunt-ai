"""Seed 15 SYNTHETIC incidents into PostgreSQL. Pass --retain to also push them to Hindsight
(tagged synthetic). Requires HINDSIGHT_BASE_URL/API key for --retain; failures are reported, never faked."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
from app.db import SessionLocal, Base, engine
from app.models import Incident, Feedback
from app.memory.hindsight_service import memory, MemoryUnavailable

Base.metadata.create_all(engine)
data = json.load(open(pathlib.Path(__file__).resolve().parents[1] / "demo_data/incidents.json"))
db = SessionLocal(); retain = "--retain" in sys.argv; ok = fail = 0
for d in data:
    if db.query(Incident).filter_by(title=d["title"], is_synthetic=True).first():
        continue
    v = d.pop("verified")
    i = Incident(**d); db.add(i); db.flush()
    f = Feedback(incident_id=i.id, **v)
    if retain:
        try:
            memory.retain_verified(i.id, i.service, i.severity, "[SYNTHETIC] " + i.title, v["outcome"], v["actual_root_cause"],
                                   v["solution_applied"], v["failed_approaches"], "SYNTHETIC DEMO DATA")
            f.retained = True; ok += 1
        except MemoryUnavailable as e:
            f.retain_error = str(e); fail += 1
    db.add(f)
db.commit()
print(f"Seeded. Hindsight retained: {ok}, failed: {fail}" if retain else "Seeded (not retained to Hindsight; use --retain).")
