import logging
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .agents.agents import AGENTS
from .api.routes import r
from .config import settings
from .database import Base, engine, SessionLocal
from .models import AgentRegistry

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("traceesg")


def seed_registry():
    db = SessionLocal()
    for i, a in enumerate(AGENTS, 1):
        g = db.get(AgentRegistry, a.name) or AgentRegistry(name=a.name)
        g.position, g.responsibility, g.tools = i, a.responsibility, a.tools
        g.input_schema, g.output_schema = a.Input.model_json_schema(), a.Output.model_json_schema()
        db.add(g)
    db.commit()
    db.close()


def create_app():
    if settings.secret_key == "change-me-in-production":
        log.warning("SECRET_KEY is the insecure default - set a strong value in production")
    Base.metadata.create_all(engine)
    seed_registry()
    app = FastAPI(title="TraceESG AI", version="1.0.0")
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
                       allow_methods=["*"], allow_headers=["*"])
    app.include_router(r)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    static = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
    if os.path.isdir(static):  # single-container deploy: serve the built frontend
        app.mount("/assets", StaticFiles(directory=os.path.join(static, "assets")), name="assets")

        @app.get("/{path:path}")
        def spa(path: str):
            f = os.path.join(static, path)
            return FileResponse(f if path and os.path.isfile(f) else os.path.join(static, "index.html"))
    return app


app = create_app()
