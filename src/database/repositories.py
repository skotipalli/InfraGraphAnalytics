"""Repository classes for database operations."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import Session, joinedload

from src.models import (
    ConfigurationItem,
    CIRelationship,
    Incident,
    IncidentCILink,
    Change,
    ChangeCILink,
    Resolution,
    Metric,
    Problem,
)
from src.models.enums import (
    CIType,
    CIStatus,
    CICriticality,
    IncidentSeverity,
    IncidentStatus,
    ChangeStatus,
    RiskLevel,
    RelationshipType,
)


class CIRepository:
    """Repository for Configuration Item operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, ci_id: UUID) -> Optional[ConfigurationItem]:
        """Get CI by ID."""
        return self.session.get(ConfigurationItem, ci_id)

    def get_by_name(self, name: str) -> Optional[ConfigurationItem]:
        """Get CI by name."""
        stmt = select(ConfigurationItem).where(ConfigurationItem.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def list_all(
        self,
        ci_type: Optional[CIType] = None,
        status: Optional[CIStatus] = None,
        criticality: Optional[CICriticality] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[ConfigurationItem]:
        """List CIs with optional filters."""
        stmt = select(ConfigurationItem)

        if ci_type:
            stmt = stmt.where(ConfigurationItem.ci_type == ci_type)
        if status:
            stmt = stmt.where(ConfigurationItem.status == status)
        if criticality:
            stmt = stmt.where(ConfigurationItem.criticality == criticality)

        stmt = stmt.order_by(ConfigurationItem.name).limit(limit).offset(offset)
        return list(self.session.execute(stmt).scalars().all())

    def get_dependencies(self, ci_id: UUID) -> list[ConfigurationItem]:
        """Get CIs that this CI depends on."""
        stmt = (
            select(ConfigurationItem)
            .join(
                CIRelationship, CIRelationship.target_ci_id == ConfigurationItem.id
            )
            .where(CIRelationship.source_ci_id == ci_id)
            .where(CIRelationship.relationship_type == RelationshipType.DEPENDS_ON)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_dependents(self, ci_id: UUID) -> list[ConfigurationItem]:
        """Get CIs that depend on this CI."""
        stmt = (
            select(ConfigurationItem)
            .join(
                CIRelationship, CIRelationship.source_ci_id == ConfigurationItem.id
            )
            .where(CIRelationship.target_ci_id == ci_id)
            .where(CIRelationship.relationship_type == RelationshipType.DEPENDS_ON)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_critical_cis(self) -> list[ConfigurationItem]:
        """Get all critical CIs."""
        stmt = (
            select(ConfigurationItem)
            .where(ConfigurationItem.criticality == CICriticality.CRITICAL)
            .where(ConfigurationItem.status == CIStatus.ACTIVE)
        )
        return list(self.session.execute(stmt).scalars().all())

    def count_by_type(self) -> dict[str, int]:
        """Count CIs by type."""
        stmt = (
            select(ConfigurationItem.ci_type, func.count(ConfigurationItem.id))
            .group_by(ConfigurationItem.ci_type)
        )
        results = self.session.execute(stmt).all()
        return {str(row[0]): row[1] for row in results}

    def create(self, ci: ConfigurationItem) -> ConfigurationItem:
        """Create a new CI."""
        self.session.add(ci)
        self.session.flush()
        return ci

    def add_relationship(
        self,
        source_id: UUID,
        target_id: UUID,
        relationship_type: RelationshipType,
    ) -> CIRelationship:
        """Add a relationship between CIs."""
        rel = CIRelationship(
            source_ci_id=source_id,
            target_ci_id=target_id,
            relationship_type=relationship_type,
        )
        self.session.add(rel)
        self.session.flush()
        return rel


class IncidentRepository:
    """Repository for Incident operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, incident_id: UUID) -> Optional[Incident]:
        """Get incident by ID with related data."""
        stmt = (
            select(Incident)
            .options(joinedload(Incident.affected_cis))
            .options(joinedload(Incident.resolution))
            .where(Incident.id == incident_id)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_by_number(self, incident_number: str) -> Optional[Incident]:
        """Get incident by incident number."""
        stmt = select(Incident).where(Incident.incident_number == incident_number)
        return self.session.execute(stmt).scalar_one_or_none()

    def list_recent(
        self,
        severity: Optional[IncidentSeverity] = None,
        status: Optional[IncidentStatus] = None,
        days: int = 30,
        limit: int = 100,
    ) -> list[Incident]:
        """List recent incidents."""
        stmt = select(Incident)

        if severity:
            stmt = stmt.where(Incident.severity == severity)
        if status:
            stmt = stmt.where(Incident.status == status)

        cutoff = datetime.utcnow().replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        # Note: In production, use proper date arithmetic

        stmt = stmt.order_by(Incident.reported_at.desc()).limit(limit)
        return list(self.session.execute(stmt).scalars().all())

    def get_open_incidents(self) -> list[Incident]:
        """Get all open incidents."""
        stmt = (
            select(Incident)
            .where(
                Incident.status.in_([
                    IncidentStatus.OPEN,
                    IncidentStatus.INVESTIGATING,
                    IncidentStatus.IDENTIFIED,
                ])
            )
            .order_by(Incident.severity, Incident.reported_at)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_incidents_for_ci(self, ci_id: UUID) -> list[Incident]:
        """Get all incidents affecting a CI."""
        stmt = (
            select(Incident)
            .join(IncidentCILink)
            .where(IncidentCILink.ci_id == ci_id)
            .order_by(Incident.reported_at.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_mttr_by_severity(self) -> dict[str, float]:
        """Calculate mean time to resolve by severity."""
        stmt = (
            select(
                Incident.severity,
                func.avg(Incident.time_to_resolve_minutes),
            )
            .where(Incident.time_to_resolve_minutes.isnot(None))
            .group_by(Incident.severity)
        )
        results = self.session.execute(stmt).all()
        return {str(row[0]): float(row[1]) if row[1] else 0 for row in results}

    def create(self, incident: Incident) -> Incident:
        """Create a new incident."""
        self.session.add(incident)
        self.session.flush()
        return incident

    def link_to_ci(
        self, incident_id: UUID, ci_id: UUID, impact_type: str = "affected"
    ) -> IncidentCILink:
        """Link an incident to a CI."""
        link = IncidentCILink(
            incident_id=incident_id, ci_id=ci_id, impact_type=impact_type
        )
        self.session.add(link)
        self.session.flush()
        return link


class ChangeRepository:
    """Repository for Change operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, change_id: UUID) -> Optional[Change]:
        """Get change by ID with related data."""
        stmt = (
            select(Change)
            .options(joinedload(Change.affected_cis))
            .where(Change.id == change_id)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_by_number(self, change_number: str) -> Optional[Change]:
        """Get change by change number."""
        stmt = select(Change).where(Change.change_number == change_number)
        return self.session.execute(stmt).scalar_one_or_none()

    def list_pending(self) -> list[Change]:
        """List pending changes awaiting approval or execution."""
        stmt = (
            select(Change)
            .where(
                Change.status.in_([
                    ChangeStatus.SUBMITTED,
                    ChangeStatus.APPROVED,
                    ChangeStatus.SCHEDULED,
                ])
            )
            .order_by(Change.scheduled_start)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_changes_for_ci(self, ci_id: UUID) -> list[Change]:
        """Get all changes affecting a CI."""
        stmt = (
            select(Change)
            .join(ChangeCILink)
            .where(ChangeCILink.ci_id == ci_id)
            .order_by(Change.scheduled_start.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_high_risk_changes(self) -> list[Change]:
        """Get high and critical risk changes."""
        stmt = (
            select(Change)
            .where(Change.risk_level.in_([RiskLevel.HIGH, RiskLevel.CRITICAL]))
            .where(
                Change.status.in_([
                    ChangeStatus.SUBMITTED,
                    ChangeStatus.APPROVED,
                    ChangeStatus.SCHEDULED,
                ])
            )
        )
        return list(self.session.execute(stmt).scalars().all())

    def create(self, change: Change) -> Change:
        """Create a new change."""
        self.session.add(change)
        self.session.flush()
        return change

    def link_to_ci(
        self, change_id: UUID, ci_id: UUID, change_action: str = "modify"
    ) -> ChangeCILink:
        """Link a change to a CI."""
        link = ChangeCILink(
            change_id=change_id, ci_id=ci_id, change_action=change_action
        )
        self.session.add(link)
        self.session.flush()
        return link


class MetricRepository:
    """Repository for Metric operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_latest_metrics(
        self, ci_id: UUID, metric_names: Optional[list[str]] = None
    ) -> list[Metric]:
        """Get latest metrics for a CI."""
        subquery = (
            select(
                Metric.metric_name,
                func.max(Metric.timestamp).label("max_timestamp"),
            )
            .where(Metric.ci_id == ci_id)
            .group_by(Metric.metric_name)
            .subquery()
        )

        stmt = (
            select(Metric)
            .join(
                subquery,
                and_(
                    Metric.metric_name == subquery.c.metric_name,
                    Metric.timestamp == subquery.c.max_timestamp,
                ),
            )
            .where(Metric.ci_id == ci_id)
        )

        if metric_names:
            stmt = stmt.where(Metric.metric_name.in_(metric_names))

        return list(self.session.execute(stmt).scalars().all())

    def get_metric_history(
        self,
        ci_id: UUID,
        metric_name: str,
        start_time: datetime,
        end_time: datetime,
    ) -> list[Metric]:
        """Get metric history for a CI within time range."""
        stmt = (
            select(Metric)
            .where(Metric.ci_id == ci_id)
            .where(Metric.metric_name == metric_name)
            .where(Metric.timestamp >= start_time)
            .where(Metric.timestamp <= end_time)
            .order_by(Metric.timestamp)
        )
        return list(self.session.execute(stmt).scalars().all())

    def create(self, metric: Metric) -> Metric:
        """Create a new metric record."""
        self.session.add(metric)
        self.session.flush()
        return metric

    def bulk_create(self, metrics: list[Metric]) -> list[Metric]:
        """Bulk create metrics."""
        self.session.add_all(metrics)
        self.session.flush()
        return metrics
