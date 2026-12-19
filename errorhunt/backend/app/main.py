import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api.routes import router
from .db import Base, engine

logging.basicConfig(level=logging.INFO, format='{"t":"%(asctime)s","lvl":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')
app = FastAPI(title="ErrorHunt AI", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"], allow_credentials=True)
app.include_router(router)

@app.on_event("startup")
def init():
    Base.metadata.create_all(engine)  # TODO: replace with Alembic migrations (pending)

@app.get("/health")
def health(): return {"ok": True}
