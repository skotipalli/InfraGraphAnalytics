"""ITSM data models for PostgreSQL."""

from datetime import datetime
from typing import Optional
import uuid

from sqlalchemy import (
    String,
    Text,
    Float,
    Integer,
    ForeignKey,
    Index,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin
from .enums import (
    CIType,
    CIStatus,
    CICriticality,
    IncidentSeverity,
    IncidentStatus,
    ChangeType,
    ChangeStatus,
    RiskLevel,
    RelationshipType,
    ProblemStatus,
)


class ConfigurationItem(Base, TimestampMixin):
    """Configuration Item (CI) representing infrastructure components."""

    __tablename__ = "configuration_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    ci_type: Mapped[CIType] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[CIStatus] = mapped_column(
        String(50), nullable=False, default=CIStatus.ACTIVE
    )
    criticality: Mapped[CICriticality] = mapped_column(
        String(50), nullable=False, default=CICriticality.MEDIUM
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    team: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    environment: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )  # prod, staging, dev
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    metadata_: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSON, nullable=True, default=dict
    )

    # Relationships
    incidents: Mapped[list["IncidentCILink"]] = relationship(
        back_populates="configuration_item"
    )
    changes: Mapped[list["ChangeCILink"]] = relationship(
        back_populates="configuration_item"
    )
    metrics: Mapped[list["Metric"]] = relationship(back_populates="configuration_item")
    outgoing_relationships: Mapped[list["CIRelationship"]] = relationship(
        foreign_keys="CIRelationship.source_ci_id", back_populates="source_ci"
    )
    incoming_relationships: Mapped[list["CIRelationship"]] = relationship(
        foreign_keys="CIRelationship.target_ci_id", back_populates="target_ci"
    )

    __table_args__ = (
        Index("idx_ci_type_status", "ci_type", "status"),
        Index("idx_ci_criticality", "criticality"),
    )


class CIRelationship(Base, TimestampMixin):
    """Relationships between Configuration Items."""

    __tablename__ = "ci_relationships"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    source_ci_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("configuration_items.id"), nullable=False
    )
    target_ci_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("configuration_items.id"), nullable=False
    )
    relationship_type: Mapped[RelationshipType] = mapped_column(
        String(50), nullable=False
    )
    metadata_: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSON, nullable=True, default=dict
    )

    # Relationships
    source_ci: Mapped["ConfigurationItem"] = relationship(
        foreign_keys=[source_ci_id], back_populates="outgoing_relationships"
    )
    target_ci: Mapped["ConfigurationItem"] = relationship(
        foreign_keys=[target_ci_id], back_populates="incoming_relationships"
    )

    __table_args__ = (
        UniqueConstraint(
            "source_ci_id", "target_ci_id", "relationship_type", name="uq_ci_relationship"
        ),
        Index("idx_ci_rel_source", "source_ci_id"),
        Index("idx_ci_rel_target", "target_ci_id"),
        Index("idx_ci_rel_type", "relationship_type"),
    )


class Incident(Base, TimestampMixin):
    """Incident records from ITSM system."""

    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    incident_number: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    severity: Mapped[IncidentSeverity] = mapped_column(String(20), nullable=False)
    status: Mapped[IncidentStatus] = mapped_column(
        String(50), nullable=False, default=IncidentStatus.OPEN
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=3)

    # Assignment
    assigned_to: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    assigned_team: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Timestamps
    reported_at: Mapped[datetime] = mapped_column(nullable=False)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    # Metrics
    time_to_acknowledge_minutes: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )
    time_to_resolve_minutes: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )

    # Root cause
    root_cause_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    problem_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("problems.id"), nullable=True
    )

    # Relationships
    affected_cis: Mapped[list["IncidentCILink"]] = relationship(back_populates="incident")
    resolution: Mapped[Optional["Resolution"]] = relationship(back_populates="incident")
    problem: Mapped[Optional["Problem"]] = relationship(back_populates="incidents")

    __table_args__ = (
        Index("idx_incident_severity_status", "severity", "status"),
        Index("idx_incident_reported_at", "reported_at"),
    )


class IncidentCILink(Base):
    """Link table between Incidents and Configuration Items."""

    __tablename__ = "incident_ci_links"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id"), nullable=False
    )
    ci_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("configuration_items.id"), nullable=False
    )
    impact_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="affected"
    )  # affected, caused_by, discovered_on

    # Relationships
    incident: Mapped["Incident"] = relationship(back_populates="affected_cis")
    configuration_item: Mapped["ConfigurationItem"] = relationship(
        back_populates="incidents"
    )

    __table_args__ = (
        UniqueConstraint("incident_id", "ci_id", "impact_type", name="uq_incident_ci"),
        Index("idx_incident_ci_incident", "incident_id"),
        Index("idx_incident_ci_ci", "ci_id"),
    )


class Problem(Base, TimestampMixin):
    """Problem records for recurring incident patterns."""

    __tablename__ = "problems"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    problem_number: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[ProblemStatus] = mapped_column(
        String(50), nullable=False, default=ProblemStatus.OPEN
    )
    root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    workaround: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    permanent_fix: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Assignment
    assigned_to: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    assigned_team: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Relationships
    incidents: Mapped[list["Incident"]] = relationship(back_populates="problem")


class Resolution(Base, TimestampMixin):
    """Resolution details for closed incidents."""

    __tablename__ = "resolutions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id"), nullable=False, unique=True
    )
    resolution_summary: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_steps: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    root_cause_category: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True
    )  # config_change, capacity, bug, external, human_error
    preventive_actions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Relationships
    incident: Mapped["Incident"] = relationship(back_populates="resolution")


class Change(Base, TimestampMixin):
    """Change request records."""

    __tablename__ = "changes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    change_number: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    change_type: Mapped[ChangeType] = mapped_column(String(50), nullable=False)
    status: Mapped[ChangeStatus] = mapped_column(
        String(50), nullable=False, default=ChangeStatus.DRAFT
    )

    # Risk assessment
    risk_level: Mapped[RiskLevel] = mapped_column(
        String(50), nullable=False, default=RiskLevel.MEDIUM
    )
    risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    impact_analysis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rollback_plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Assignment
    requested_by: Mapped[str] = mapped_column(String(255), nullable=False)
    assigned_to: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    approved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Schedule
    scheduled_start: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    scheduled_end: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    actual_start: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    actual_end: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    # Outcome
    success: Mapped[Optional[bool]] = mapped_column(nullable=True)
    post_implementation_review: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    affected_cis: Mapped[list["ChangeCILink"]] = relationship(back_populates="change")

    __table_args__ = (
        Index("idx_change_status", "status"),
        Index("idx_change_scheduled", "scheduled_start"),
    )


class ChangeCILink(Base):
    """Link table between Changes and Configuration Items."""

    __tablename__ = "change_ci_links"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    change_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("changes.id"), nullable=False
    )
    ci_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("configuration_items.id"), nullable=False
    )
    change_action: Mapped[str] = mapped_column(
        String(50), nullable=False, default="modify"
    )  # modify, add, remove, upgrade

    # Relationships
    change: Mapped["Change"] = relationship(back_populates="affected_cis")
    configuration_item: Mapped["ConfigurationItem"] = relationship(
        back_populates="changes"
    )

    __table_args__ = (
        UniqueConstraint("change_id", "ci_id", name="uq_change_ci"),
        Index("idx_change_ci_change", "change_id"),
        Index("idx_change_ci_ci", "ci_id"),
    )


class Metric(Base):
    """Time-series metrics for Configuration Items."""

    __tablename__ = "metrics"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    ci_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("configuration_items.id"), nullable=False
    )
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(nullable=False, index=True)
    metadata_: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSON, nullable=True, default=dict
    )

    # Relationships
    configuration_item: Mapped["ConfigurationItem"] = relationship(
        back_populates="metrics"
    )

    __table_args__ = (
        Index("idx_metrics_ci_name_time", "ci_id", "metric_name", "timestamp"),
        Index("idx_metrics_timestamp", "timestamp"),
    )
