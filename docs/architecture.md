# Architecture

```mermaid
flowchart LR
  UI[React + Vite UI] -- REST / SSE --> API[FastAPI]
  API --> DB[(PostgreSQL / SQLite)]
  API -->|background thread| WF[LangGraph workflow]
  subgraph Agents
    O[1 Orchestrator] --> P[2 Planner]
    P -- URLs present --> R[3 Research] --> WS[4 Web Search] --> WC[5 Web Scraping] --> DE
    P -- no URLs --> DE[6 Document Extraction]
    DE --> M[7 ESG Mapping] --> V[8 Verification] --> RAG[9 RAG] --> C[10 Calculation] --> CO[11 Compliance] --> RP[12 Report]
  end
  WF --> Agents
  Agents --> ENG[extraction · analysis/conflicts · calculation · compliance · questionnaire/BM25]
  ENG --> DB
```

## Why Verification runs before RAG
The brief lists Verification near the end, but conflicts must exist **before** questionnaire answers and calculations are produced, otherwise an answer could silently pick one of two conflicting values. Conflict detection therefore runs right after mapping.

## Agent contract
Each agent (`backend/app/agents/agents.py`) declares `responsibility`, `tools`, a pydantic `Input`/`Output` schema (output is validated on every run), `max_retries`, and `execute(state, ctx)`. `run_agent` (`agents/base.py`) adds timing, an `agent_executions` row per attempt, `agent_logs`, retry with linear backoff, and the optional failure-injection used by the recovery test. Progress is persisted after every agent, so `POST /api/workflows/{id}/resume` re-runs only unfinished agents.

## Data flow guarantees
- Every metric stores `document_id`, `chunk_id`, location (page / sheet!cell), raw and normalised value, unit, period, facility, estimated flag, confidence.
- Questionnaire answers are written only when a metric or an evidence chunk exists; conflicts yield `needs_review` with no value.
- Calculations use `app/calculation.py` + `data/emission_factors.json` (versioned). No LLM is involved anywhere.
- Identical files (SHA-256) are marked `duplicate` and never count as independent corroboration.
