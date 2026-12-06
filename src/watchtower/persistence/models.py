"""SQLAlchemy 2.x ORM models for WatchTower."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base for all WatchTower tables."""


class CallModel(Base):
    """Voice-agent conversation metadata."""

    __tablename__ = "calls"

    call_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    agent_id: Mapped[str] = mapped_column(String(128), nullable=False)
    customer_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    channel: Mapped[str] = mapped_column(String(64), nullable=False, default="voice")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    events: Mapped[list["ConversationEventModel"]] = relationship(
        back_populates="call", cascade="all, delete-orphan"
    )
    audit_runs: Mapped[list["AuditRunModel"]] = relationship(
        back_populates="call", cascade="all, delete-orphan"
    )


class ConversationEventModel(Base):
    """Structured conversation events with unique event_id and sequence index."""

    __tablename__ = "conversation_events"
    __table_args__ = (
        UniqueConstraint("event_id", name="uq_conversation_events_event_id"),
        Index("ix_conversation_events_call_seq", "call_id", "sequence_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0")
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    transcript_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    annotations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    call: Mapped[CallModel] = relationship(back_populates="events")


class PolicyDefinitionModel(Base):
    """Stored versioned policy definitions."""

    __tablename__ = "policy_definitions"
    __table_args__ = (
        UniqueConstraint("policy_id", "version", name="uq_policy_definitions_id_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    policy_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    condition_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


class AuditRunModel(Base):
    """Top-level differential audit run for a call."""

    __tablename__ = "audit_runs"
    __table_args__ = (
        UniqueConstraint("run_id", name="uq_audit_runs_run_id"),
        Index("ix_audit_runs_call_id", "call_id"),
        Index("ix_audit_runs_final_status", "final_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(128), nullable=False)
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False
    )
    final_status: Mapped[str] = mapped_column(String(32), nullable=False)
    overall_severity: Mapped[str] = mapped_column(String(16), nullable=False)
    total_findings: Mapped[int] = mapped_column(Integer, nullable=False)
    violations_count: Mapped[int] = mapped_column(Integer, nullable=False)
    disagreements_count: Mapped[int] = mapped_column(Integer, nullable=False)
    execution_duration_ms: Mapped[float] = mapped_column(Float, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    call: Mapped[CallModel] = relationship(back_populates="audit_runs")
    checker_results: Mapped[list["CheckerResultModel"]] = relationship(
        back_populates="audit_run", cascade="all, delete-orphan"
    )
    findings: Mapped[list["FindingModel"]] = relationship(
        back_populates="audit_run", cascade="all, delete-orphan"
    )
    disagreements: Mapped[list["DisagreementModel"]] = relationship(
        back_populates="audit_run", cascade="all, delete-orphan"
    )


class CheckerResultModel(Base):
    """Per-engine summary for an audit run."""

    __tablename__ = "checker_results"
    __table_args__ = (
        Index("ix_checker_results_run_checker", "run_id", "checker_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("audit_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False
    )
    checker_id: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    execution_duration_ms: Mapped[float] = mapped_column(Float, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    audit_run: Mapped[AuditRunModel] = relationship(back_populates="checker_results")


class FindingModel(Base):
    """Individual policy finding emitted by Engine A or Engine B."""

    __tablename__ = "findings"
    __table_args__ = (
        UniqueConstraint("finding_id", name="uq_findings_finding_id"),
        Index("ix_findings_call_policy", "call_id", "policy_id"),
        Index("ix_findings_run_id", "run_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    finding_id: Mapped[str] = mapped_column(String(128), nullable=False)
    run_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("audit_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False
    )
    policy_id: Mapped[str] = mapped_column(String(64), nullable=False)
    checker_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_event_ids_json: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    evaluation_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    audit_run: Mapped[AuditRunModel] = relationship(back_populates="findings")


class DisagreementModel(Base):
    """Flagged disagreement between Engine A and Engine B."""

    __tablename__ = "disagreements"
    __table_args__ = (
        UniqueConstraint("disagreement_id", name="uq_disagreements_id"),
        Index("ix_disagreements_call_policy", "call_id", "policy_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    disagreement_id: Mapped[str] = mapped_column(String(128), nullable=False)
    run_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("audit_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False
    )
    policy_id: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    engine_a_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    engine_b_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    engine_a_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    engine_b_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    audit_run: Mapped[AuditRunModel] = relationship(back_populates="disagreements")


class ScenarioModel(Base):
    """Synthetic test scenario metadata and independently labelled expected outcome."""

    __tablename__ = "scenarios"
    __table_args__ = (
        UniqueConstraint("scenario_id", name="uq_scenarios_scenario_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scenario_id: Mapped[str] = mapped_column(String(128), nullable=False)
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    expected_final_status: Mapped[str] = mapped_column(String(32), nullable=False)
    expected_policy_statuses_json: Mapped[dict[str, str]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


class OutboxEventModel(Base):
    """Transactional outbox record for reliable Redis Stream publishing."""

    __tablename__ = "outbox_events"
    __table_args__ = (
        UniqueConstraint("outbox_id", name="uq_outbox_events_outbox_id"),
        UniqueConstraint("idempotency_key", name="uq_outbox_events_idempotency_key"),
        Index("ix_outbox_events_status_created", "processing_status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    outbox_id: Mapped[str] = mapped_column(String(128), nullable=False)
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACCEPTED")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


class HumanReviewModel(Base):
    """Immutable human-in-the-loop review decisions (never overwrites original audit runs)."""

    __tablename__ = "human_reviews"
    __table_args__ = (
        UniqueConstraint("review_id", name="uq_human_reviews_review_id"),
        Index("ix_human_reviews_disagreement", "disagreement_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    review_id: Mapped[str] = mapped_column(String(128), nullable=False)
    disagreement_id: Mapped[str] = mapped_column(String(128), nullable=False)
    run_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("audit_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    call_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[str] = mapped_column(String(128), nullable=False)
    decision: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    resulting_regression_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


class AsyncJobModel(Base):
    """Background laboratory/benchmark job status."""

    __tablename__ = "async_jobs"
    __table_args__ = (UniqueConstraint("job_id", name="uq_async_jobs_job_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(128), nullable=False)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="QUEUED")
    progress: Mapped[float | None] = mapped_column(Float, nullable=True)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LangGraphCheckpointModel(Base):
    """Persistent LangGraph checkpoints stored in PostgreSQL."""

    __tablename__ = "langgraph_checkpoints"
    __table_args__ = (
        UniqueConstraint(
            "thread_id",
            "checkpoint_ns",
            "checkpoint_id",
            name="uq_lg_checkpoints_thread_ns_id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    thread_id: Mapped[str] = mapped_column(String(128), nullable=False)
    checkpoint_ns: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    checkpoint_id: Mapped[str] = mapped_column(String(128), nullable=False)
    parent_checkpoint_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    type_str: Mapped[str] = mapped_column(String(64), nullable=False)
    checkpoint_blob: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    metadata_blob: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


class LangGraphWriteModel(Base):
    """Persistent LangGraph pending writes (including interrupt payloads)."""

    __tablename__ = "langgraph_writes"
    __table_args__ = (
        Index("ix_lg_writes_lookup", "thread_id", "checkpoint_ns", "checkpoint_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    thread_id: Mapped[str] = mapped_column(String(128), nullable=False)
    checkpoint_ns: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    checkpoint_id: Mapped[str] = mapped_column(String(128), nullable=False)
    task_id: Mapped[str] = mapped_column(String(128), nullable=False)
    idx: Mapped[int] = mapped_column(Integer, nullable=False)
    channel: Mapped[str] = mapped_column(String(128), nullable=False)
    type_str: Mapped[str] = mapped_column(String(64), nullable=False)
    value_blob: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
