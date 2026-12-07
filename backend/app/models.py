from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, JSON
from .database import Base


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Organization(Base):
    __tablename__ = "organizations"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    created_at = Column(DateTime, default=now)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(200))
    password_hash = Column(String(300), nullable=False)
    role = Column(String(30), default="admin")
    created_at = Column(DateTime, default=now)


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), index=True)
    filename = Column(String(300))
    path = Column(String(500))
    kind = Column(String(20))            # pdf|xlsx|docx|csv|txt|image|web
    sha256 = Column(String(64), index=True)
    size = Column(Integer, default=0)
    status = Column(String(20), default="uploaded")  # uploaded|processed|failed|duplicate
    warnings = Column(JSON, default=list)
    error = Column(Text)
    source_type = Column(String(12), default="primary")  # primary|secondary
    url = Column(String(1000))
    retrieved_at = Column(DateTime)
    ocr_used = Column(Boolean, default=False)
    uploaded_at = Column(DateTime, default=now)


class Chunk(Base):  # evidence source: one retrievable unit of a document
    __tablename__ = "evidence_sources"
    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, ForeignKey("documents.id"), index=True)
    org_id = Column(Integer, index=True)
    location = Column(String(200))
    text = Column(Text)
    content_hash = Column(String(40), index=True)
    duplicate_of = Column(Integer)


class Metric(Base):
    __tablename__ = "extracted_metrics"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), index=True)
    chunk_id = Column(Integer, ForeignKey("evidence_sources.id"))
    key = Column(String(60), index=True)
    label = Column(String(200))
    category = Column(String(20))
    raw_value = Column(String(40))
    value = Column(Float)
    unit = Column(String(30))
    norm_value = Column(Float)
    norm_unit = Column(String(20))
    year = Column(String(10), index=True)
    facility = Column(String(120))
    estimated = Column(Boolean, default=False)
    confidence = Column(Float)
    location = Column(String(200))
    verification_status = Column(String(20), default="unverified")  # unverified|single_source|corroborated|conflict|approved|rejected
    citation_valid = Column(Boolean)
    created_at = Column(DateTime, default=now)


class Questionnaire(Base):
    __tablename__ = "questionnaires"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    filename = Column(String(300))
    path = Column(String(500))
    created_at = Column(DateTime, default=now)


class Question(Base):  # questionnaire answers live on the question row
    __tablename__ = "questionnaire_answers"
    id = Column(Integer, primary_key=True)
    questionnaire_id = Column(Integer, ForeignKey("questionnaires.id"), index=True)
    row_ref = Column(String(60))
    text = Column(Text)
    metric_key = Column(String(60))
    answer = Column(Text)
    answer_value = Column(Float)
    unit = Column(String(20))
    confidence = Column(Float, default=0)
    status = Column(String(20), default="pending")  # pending|answered|needs_review|unanswered|approved|rejected
    method = Column(String(30))
    note = Column(Text)
    metric_id = Column(Integer, ForeignKey("extracted_metrics.id"))
    chunk_id = Column(Integer, ForeignKey("evidence_sources.id"))
    run_id = Column(Integer)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    objective = Column(Text)
    status = Column(String(20), default="queued")  # queued|running|completed|failed
    config = Column(JSON, default=dict)
    state = Column(JSON, default=dict)
    error = Column(Text)
    started_at = Column(DateTime, default=now)
    finished_at = Column(DateTime)


class AgentRegistry(Base):
    __tablename__ = "agent_registry"
    name = Column(String(40), primary_key=True)
    position = Column(Integer)
    responsibility = Column(Text)
    tools = Column(JSON)
    input_schema = Column(JSON)
    output_schema = Column(JSON)


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    id = Column(Integer, primary_key=True)
    run_id = Column(Integer, ForeignKey("workflow_runs.id"), index=True)
    agent = Column(String(40), index=True)
    attempt = Column(Integer, default=1)
    status = Column(String(15), default="running")  # running|success|failed
    started_at = Column(DateTime, default=now)
    duration_ms = Column(Integer)
    output = Column(JSON)
    error = Column(Text)
    tokens = Column(Integer, default=0)
    cost_usd = Column(Float, default=0.0)


class AgentLog(Base):
    __tablename__ = "agent_logs"
    id = Column(Integer, primary_key=True)
    run_id = Column(Integer, index=True)
    agent = Column(String(40))
    level = Column(String(10))
    message = Column(Text)
    ts = Column(DateTime, default=now)


class Calculation(Base):
    __tablename__ = "calculation_records"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    run_id = Column(Integer)
    name = Column(String(80))
    scope = Column(String(20))
    year = Column(String(10))
    result = Column(Float)
    unit = Column(String(30))
    formula = Column(Text)
    inputs = Column(JSON)
    factors = Column(JSON)
    method_version = Column(String(40))
    factor_version = Column(String(60))
    note = Column(Text)
    created_at = Column(DateTime, default=now)


class Conflict(Base):
    __tablename__ = "conflicts"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    signature = Column(String(300), index=True)
    metric_key = Column(String(60))
    year = Column(String(10))
    facility = Column(String(120))
    kind = Column(String(30))
    description = Column(Text)
    metric_ids = Column(JSON)
    status = Column(String(12), default="open")  # open|resolved|info
    resolution_metric_id = Column(Integer)
    resolved_by = Column(String(255))
    note = Column(Text)
    created_at = Column(DateTime, default=now)
    resolved_at = Column(DateTime)


class ComplianceFinding(Base):
    __tablename__ = "compliance_findings"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    run_id = Column(Integer)
    framework = Column(String(30), index=True)
    disclosure_id = Column(String(30))
    title = Column(String(300))
    status = Column(String(20))  # compliant|missing_disclosure|non_compliant|needs_review|not_applicable
    detail = Column(Text)
    metric_ids = Column(JSON)
    created_at = Column(DateTime, default=now)


class Approval(Base):
    __tablename__ = "approval_history"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    entity_type = Column(String(20))
    entity_id = Column(Integer)
    action = Column(String(20))
    actor = Column(String(255))
    note = Column(Text)
    ts = Column(DateTime, default=now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    actor = Column(String(255))
    action = Column(String(60))
    entity = Column(String(30))
    entity_id = Column(Integer)
    detail = Column(Text)
    ts = Column(DateTime, default=now)


class Report(Base):
    __tablename__ = "reports"
    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, index=True)
    run_id = Column(Integer)
    title = Column(String(200))
    fmt = Column(String(10))
    path = Column(String(500))
    created_at = Column(DateTime, default=now)


def audit(db, org_id, actor, action, entity, entity_id=None, detail=""):
    db.add(AuditLog(org_id=org_id, actor=actor, action=action, entity=entity, entity_id=entity_id, detail=detail))
