"""BaseAgent + execution wrapper: logging, timing, retries with backoff, failure injection (for recovery tests)."""
import time
import traceback
from pydantic import BaseModel
from ..database import SessionLocal
from ..models import AgentExecution, AgentLog, WorkflowRun, now


class AgentFailure(Exception):
    pass


class TransientError(Exception):
    pass


class Agent:
    name = ""
    responsibility = ""
    tools: list = []
    max_retries = 2

    class Input(BaseModel):
        run_id: int
        org_id: int
        objective: str = ""

    class Output(BaseModel):
        summary: str = ""

    def execute(self, state, ctx):  # -> dict
        raise NotImplementedError


class Ctx:
    def __init__(self, db, run_id, agent):
        self.db, self.run_id, self.agent = db, run_id, agent

    def log(self, msg, level="info"):
        self.db.add(AgentLog(run_id=self.run_id, agent=self.agent, level=level, message=msg))
        self.db.commit()


def run_agent(agent: Agent, state: dict) -> dict:
    """Execute one agent with retries. Skips agents already completed (workflow resume)."""
    if agent.name in state.get("completed", []):
        return {}
    run_id, org_id = state["run_id"], state["org_id"]
    chaos = (state.get("config") or {}).get("inject_failure") or {}
    last = None
    for attempt in range(1, agent.max_retries + 2):
        db = SessionLocal()
        ex = AgentExecution(run_id=run_id, agent=agent.name, attempt=attempt, status="running")
        db.add(ex)
        db.commit()
        ctx = Ctx(db, run_id, agent.name)
        t0 = time.perf_counter()
        try:
            ctx.log(f"Attempt {attempt}/{agent.max_retries + 1} started")
            if chaos.get("agent") == agent.name:
                if chaos.get("mode") == "permanent" or attempt == 1:
                    raise TransientError(f"[chaos test] injected {chaos.get('mode', 'transient')} failure")
            out = agent.execute(state, ctx)
            out = agent.Output.model_validate(out).model_dump()  # enforce output schema
            ex.status, ex.output = "success", out
            ex.duration_ms = int((time.perf_counter() - t0) * 1000)
            run = db.get(WorkflowRun, run_id)
            st = dict(run.state or {})
            st["completed"] = list(st.get("completed", [])) + [agent.name]
            if "plan" in out and out["plan"]:
                st["plan"] = out["plan"]
            run.state = st
            db.add(ex)
            db.commit()
            ctx.log(f"Completed in {ex.duration_ms} ms: {out.get('summary', '')}")
            return {"completed": st["completed"], "plan": st.get("plan")}
        except Exception as e:  # noqa
            db.rollback()
            ex = db.get(AgentExecution, ex.id)
            ex.status, ex.error = "failed", f"{type(e).__name__}: {e}"
            ex.duration_ms = int((time.perf_counter() - t0) * 1000)
            db.commit()
            ctx.log(f"Attempt {attempt} failed: {type(e).__name__}: {e}", "error")
            if not isinstance(e, TransientError) and not isinstance(e, OSError):
                ctx.log(traceback.format_exc(limit=3), "debug")
            last = e
            if attempt <= agent.max_retries:
                ctx.log(f"Retrying in {0.4 * attempt:.1f}s", "warn")
                time.sleep(0.4 * attempt)
        finally:
            db.close()
    raise AgentFailure(f"{agent.name} failed after {agent.max_retries + 1} attempts: {last}")
