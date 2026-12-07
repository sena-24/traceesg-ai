"""LangGraph workflow wiring + workflow runner with resume support."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from .agents import BY_NAME
from .base import run_agent, AgentFailure
from ..database import SessionLocal
from ..models import WorkflowRun, AgentLog, now, audit


class State(TypedDict, total=False):
    run_id: int
    org_id: int
    objective: str
    config: dict
    plan: dict
    completed: list


def _node(name):
    def node(state):
        return run_agent(BY_NAME[name], state)
    return node


def build_graph():
    g = StateGraph(State)
    for n in BY_NAME:
        g.add_node(n, _node(n))
    g.add_edge(START, "orchestrator")
    g.add_edge("orchestrator", "planner")
    g.add_conditional_edges("planner", lambda s: "research" if (s.get("plan") or {}).get("use_web") else "document_extraction",
                            {"research": "research", "document_extraction": "document_extraction"})
    # (order required by data flow: verification detects conflicts BEFORE questionnaire answering / calculation)
    chain = ["research", "web_search", "web_scraping", "document_extraction", "esg_mapping", "verification", "rag", "calculation",
             "compliance", "report"]
    for a, b in zip(chain, chain[1:]):
        g.add_edge(a, b)
    g.add_edge("report", END)
    return g.compile()


GRAPH = build_graph()


def run_workflow(run_id: int):
    db = SessionLocal()
    try:
        run = db.get(WorkflowRun, run_id)
        run.status, run.error = "running", None
        st = dict(run.state or {})
        st.setdefault("completed", [])
        run.state = st
        db.commit()
        init = dict(run_id=run_id, org_id=run.org_id, objective=run.objective, config=run.config or {},
                    plan=st.get("plan") or {}, completed=list(st["completed"]))
        GRAPH.invoke(init)
        run = db.get(WorkflowRun, run_id)
        run.status, run.finished_at = "completed", now()
        audit(db, run.org_id, "system", "workflow_completed", "workflow", run_id, run.objective[:200])
    except AgentFailure as e:
        db.rollback()
        run = db.get(WorkflowRun, run_id)
        run.status, run.error, run.finished_at = "failed", str(e), now()
        db.add(AgentLog(run_id=run_id, agent="orchestrator", level="error", message=f"Workflow halted: {e}. Resume is available."))
        audit(db, run.org_id, "system", "workflow_failed", "workflow", run_id, str(e)[:300])
    except Exception as e:  # noqa
        db.rollback()
        run = db.get(WorkflowRun, run_id)
        run.status, run.error, run.finished_at = "failed", f"{type(e).__name__}: {e}", now()
    db.commit()
    db.close()
