-- PostgreSQL schema generated from SQLAlchemy models (app/models.py).
-- The app creates these tables on startup (Base.metadata.create_all); there are no migrations yet.

CREATE TABLE agent_logs (
	id SERIAL NOT NULL, 
	run_id INTEGER, 
	agent VARCHAR(40), 
	level VARCHAR(10), 
	message TEXT, 
	ts TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_agent_logs_run_id ON agent_logs (run_id);

CREATE TABLE agent_registry (
	name VARCHAR(40) NOT NULL, 
	position INTEGER, 
	responsibility TEXT, 
	tools JSON, 
	input_schema JSON, 
	output_schema JSON, 
	PRIMARY KEY (name)
);

CREATE TABLE approval_history (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	entity_type VARCHAR(20), 
	entity_id INTEGER, 
	action VARCHAR(20), 
	actor VARCHAR(255), 
	note TEXT, 
	ts TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_approval_history_org_id ON approval_history (org_id);

CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	actor VARCHAR(255), 
	action VARCHAR(60), 
	entity VARCHAR(30), 
	entity_id INTEGER, 
	detail TEXT, 
	ts TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_audit_logs_org_id ON audit_logs (org_id);

CREATE TABLE calculation_records (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	run_id INTEGER, 
	name VARCHAR(80), 
	scope VARCHAR(20), 
	year VARCHAR(10), 
	result FLOAT, 
	unit VARCHAR(30), 
	formula TEXT, 
	inputs JSON, 
	factors JSON, 
	method_version VARCHAR(40), 
	factor_version VARCHAR(60), 
	note TEXT, 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_calculation_records_org_id ON calculation_records (org_id);

CREATE TABLE compliance_findings (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	run_id INTEGER, 
	framework VARCHAR(30), 
	disclosure_id VARCHAR(30), 
	title VARCHAR(300), 
	status VARCHAR(20), 
	detail TEXT, 
	metric_ids JSON, 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_compliance_findings_org_id ON compliance_findings (org_id);

CREATE INDEX ix_compliance_findings_framework ON compliance_findings (framework);

CREATE TABLE conflicts (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	signature VARCHAR(300), 
	metric_key VARCHAR(60), 
	year VARCHAR(10), 
	facility VARCHAR(120), 
	kind VARCHAR(30), 
	description TEXT, 
	metric_ids JSON, 
	status VARCHAR(12), 
	resolution_metric_id INTEGER, 
	resolved_by VARCHAR(255), 
	note TEXT, 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	resolved_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_conflicts_org_id ON conflicts (org_id);

CREATE INDEX ix_conflicts_signature ON conflicts (signature);

CREATE TABLE organizations (
	id SERIAL NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE TABLE questionnaires (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	filename VARCHAR(300), 
	path VARCHAR(500), 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_questionnaires_org_id ON questionnaires (org_id);

CREATE TABLE reports (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	run_id INTEGER, 
	title VARCHAR(200), 
	fmt VARCHAR(10), 
	path VARCHAR(500), 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_reports_org_id ON reports (org_id);

CREATE TABLE workflow_runs (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	objective TEXT, 
	status VARCHAR(20), 
	config JSON, 
	state JSON, 
	error TEXT, 
	started_at TIMESTAMP WITHOUT TIME ZONE, 
	finished_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_workflow_runs_org_id ON workflow_runs (org_id);

CREATE TABLE agent_executions (
	id SERIAL NOT NULL, 
	run_id INTEGER, 
	agent VARCHAR(40), 
	attempt INTEGER, 
	status VARCHAR(15), 
	started_at TIMESTAMP WITHOUT TIME ZONE, 
	duration_ms INTEGER, 
	output JSON, 
	error TEXT, 
	tokens INTEGER, 
	cost_usd FLOAT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(run_id) REFERENCES workflow_runs (id)
);

CREATE INDEX ix_agent_executions_run_id ON agent_executions (run_id);

CREATE INDEX ix_agent_executions_agent ON agent_executions (agent);

CREATE TABLE documents (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	filename VARCHAR(300), 
	path VARCHAR(500), 
	kind VARCHAR(20), 
	sha256 VARCHAR(64), 
	size INTEGER, 
	status VARCHAR(20), 
	warnings JSON, 
	error TEXT, 
	source_type VARCHAR(12), 
	url VARCHAR(1000), 
	retrieved_at TIMESTAMP WITHOUT TIME ZONE, 
	ocr_used BOOLEAN, 
	uploaded_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(org_id) REFERENCES organizations (id)
);

CREATE INDEX ix_documents_sha256 ON documents (sha256);

CREATE INDEX ix_documents_org_id ON documents (org_id);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	org_id INTEGER NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	name VARCHAR(200), 
	password_hash VARCHAR(300) NOT NULL, 
	role VARCHAR(30), 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(org_id) REFERENCES organizations (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE evidence_sources (
	id SERIAL NOT NULL, 
	document_id INTEGER, 
	org_id INTEGER, 
	location VARCHAR(200), 
	text TEXT, 
	content_hash VARCHAR(40), 
	duplicate_of INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(document_id) REFERENCES documents (id)
);

CREATE INDEX ix_evidence_sources_document_id ON evidence_sources (document_id);

CREATE INDEX ix_evidence_sources_org_id ON evidence_sources (org_id);

CREATE INDEX ix_evidence_sources_content_hash ON evidence_sources (content_hash);

CREATE TABLE extracted_metrics (
	id SERIAL NOT NULL, 
	org_id INTEGER, 
	document_id INTEGER, 
	chunk_id INTEGER, 
	key VARCHAR(60), 
	label VARCHAR(200), 
	category VARCHAR(20), 
	raw_value VARCHAR(40), 
	value FLOAT, 
	unit VARCHAR(30), 
	norm_value FLOAT, 
	norm_unit VARCHAR(20), 
	year VARCHAR(10), 
	facility VARCHAR(120), 
	estimated BOOLEAN, 
	confidence FLOAT, 
	location VARCHAR(200), 
	verification_status VARCHAR(20), 
	citation_valid BOOLEAN, 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(document_id) REFERENCES documents (id), 
	FOREIGN KEY(chunk_id) REFERENCES evidence_sources (id)
);

CREATE INDEX ix_extracted_metrics_year ON extracted_metrics (year);

CREATE INDEX ix_extracted_metrics_key ON extracted_metrics (key);

CREATE INDEX ix_extracted_metrics_org_id ON extracted_metrics (org_id);

CREATE INDEX ix_extracted_metrics_document_id ON extracted_metrics (document_id);

CREATE TABLE questionnaire_answers (
	id SERIAL NOT NULL, 
	questionnaire_id INTEGER, 
	row_ref VARCHAR(60), 
	text TEXT, 
	metric_key VARCHAR(60), 
	answer TEXT, 
	answer_value FLOAT, 
	unit VARCHAR(20), 
	confidence FLOAT, 
	status VARCHAR(20), 
	method VARCHAR(30), 
	note TEXT, 
	metric_id INTEGER, 
	chunk_id INTEGER, 
	run_id INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(questionnaire_id) REFERENCES questionnaires (id), 
	FOREIGN KEY(metric_id) REFERENCES extracted_metrics (id), 
	FOREIGN KEY(chunk_id) REFERENCES evidence_sources (id)
);

CREATE INDEX ix_questionnaire_answers_questionnaire_id ON questionnaire_answers (questionnaire_id);
