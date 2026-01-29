"""Tests for database repositories."""

import uuid
from datetime import datetime, timezone

import pytest

from src.models.itsm import (
    ConfigurationItem,
    CIRelationship,
    Incident,
    IncidentCILink,
    Change,
    ChangeCILink,
    Metric,
)
from src.models.enums import (
    CIType,
    CIStatus,
    CICriticality,
    IncidentSeverity,
    IncidentStatus,
    ChangeType,
    ChangeStatus,
    RiskLevel,
    RelationshipType,
)
from src.database.repositories import (
    CIRepository,
    IncidentRepository,
    ChangeRepository,
    MetricRepository,
)


class TestCIRepository:
    """Tests for CI Repository."""

    def test_get_by_id(self, session, sample_ci):
        """Test getting CI by ID."""
        repo = CIRepository(session)
        result = repo.get_by_id(sample_ci.id)

        assert result is not None
        assert result.id == sample_ci.id
        assert result.name == sample_ci.name

    def test_get_by_id_not_found(self, session):
        """Test getting non-existent CI."""
        repo = CIRepository(session)
        result = repo.get_by_id(uuid.uuid4())

        assert result is None

    def test_get_by_name(self, session, sample_ci):
        """Test getting CI by name."""
        repo = CIRepository(session)
        result = repo.get_by_name(sample_ci.name)

        assert result is not None
        assert result.id == sample_ci.id

    def test_get_by_name_not_found(self, session):
        """Test getting non-existent CI by name."""
        repo = CIRepository(session)
        result = repo.get_by_name("non-existent-ci")

        assert result is None

    def test_list_all(self, session, multiple_cis):
        """Test listing all CIs."""
        repo = CIRepository(session)
        results = repo.list_all()

        assert len(results) == 4

    def test_list_all_with_type_filter(self, session, multiple_cis):
        """Test listing CIs with type filter."""
        repo = CIRepository(session)
        results = repo.list_all(ci_type=CIType.DATABASE)

        assert len(results) == 1
        assert results[0].ci_type == CIType.DATABASE

    def test_list_all_with_status_filter(self, session, multiple_cis):
        """Test listing CIs with status filter."""
        repo = CIRepository(session)
        results = repo.list_all(status=CIStatus.ACTIVE)

        assert len(results) == 4  # All are active

    def test_list_all_with_criticality_filter(self, session, multiple_cis):
        """Test listing CIs with criticality filter."""
        repo = CIRepository(session)
        results = repo.list_all(criticality=CICriticality.CRITICAL)

        assert len(results) == 2  # Database and LB

    def test_list_all_with_pagination(self, session, multiple_cis):
        """Test listing CIs with pagination."""
        repo = CIRepository(session)

        results_page1 = repo.list_all(limit=2, offset=0)
        results_page2 = repo.list_all(limit=2, offset=2)

        assert len(results_page1) == 2
        assert len(results_page2) == 2
        # Ensure no overlap
        ids_page1 = {ci.id for ci in results_page1}
        ids_page2 = {ci.id for ci in results_page2}
        assert ids_page1.isdisjoint(ids_page2)

    def test_get_critical_cis(self, session, multiple_cis):
        """Test getting critical CIs."""
        repo = CIRepository(session)
        results = repo.get_critical_cis()

        assert len(results) == 2
        for ci in results:
            assert ci.criticality == CICriticality.CRITICAL
            assert ci.status == CIStatus.ACTIVE

    def test_count_by_type(self, session, multiple_cis):
        """Test counting CIs by type."""
        repo = CIRepository(session)
        counts = repo.count_by_type()

        assert counts.get("CIType.SERVER") == 1 or counts.get("server") == 1
        assert counts.get("CIType.DATABASE") == 1 or counts.get("database") == 1
        assert counts.get("CIType.APPLICATION") == 1 or counts.get("application") == 1

    def test_create(self, session):
        """Test creating a CI through repository."""
        repo = CIRepository(session)
        ci = ConfigurationItem(
            id=uuid.uuid4(),
            name="new-server",
            ci_type=CIType.SERVER,
            status=CIStatus.ACTIVE,
            criticality=CICriticality.MEDIUM,
        )

        result = repo.create(ci)

        assert result.id == ci.id
        assert repo.get_by_id(ci.id) is not None

    def test_add_relationship(self, session, multiple_cis):
        """Test adding a relationship between CIs."""
        repo = CIRepository(session)
        server = [ci for ci in multiple_cis if ci.ci_type == CIType.SERVER][0]
        database = [ci for ci in multiple_cis if ci.ci_type == CIType.DATABASE][0]

        rel = repo.add_relationship(
            server.id, database.id, RelationshipType.CONNECTS_TO
        )

        assert rel.source_ci_id == server.id
        assert rel.target_ci_id == database.id
        assert rel.relationship_type == RelationshipType.CONNECTS_TO


class TestIncidentRepository:
    """Tests for Incident Repository."""

    def test_get_by_id(self, session, sample_incident):
        """Test getting incident by ID."""
        repo = IncidentRepository(session)
        result = repo.get_by_id(sample_incident.id)

        assert result is not None
        assert result.id == sample_incident.id

    def test_get_by_number(self, session, sample_incident):
        """Test getting incident by number."""
        repo = IncidentRepository(session)
        result = repo.get_by_number(sample_incident.incident_number)

        assert result is not None
        assert result.id == sample_incident.id

    def test_list_recent(self, session, sample_incident):
        """Test listing recent incidents."""
        repo = IncidentRepository(session)
        results = repo.list_recent()

        assert len(results) >= 1

    def test_list_recent_with_severity_filter(self, session):
        """Test listing recent incidents with severity filter."""
        # Create incidents with different severities
        inc1 = Incident(
            id=uuid.uuid4(),
            incident_number="INC0000010",
            title="Sev1 incident",
            severity=IncidentSeverity.SEV1,
            status=IncidentStatus.OPEN,
            priority=1,
            reported_at=datetime.now(timezone.utc),
        )
        inc2 = Incident(
            id=uuid.uuid4(),
            incident_number="INC0000011",
            title="Sev3 incident",
            severity=IncidentSeverity.SEV3,
            status=IncidentStatus.OPEN,
            priority=3,
            reported_at=datetime.now(timezone.utc),
        )
        session.add_all([inc1, inc2])
        session.flush()

        repo = IncidentRepository(session)
        results = repo.list_recent(severity=IncidentSeverity.SEV1)

        assert len(results) == 1
        assert results[0].severity == IncidentSeverity.SEV1

    def test_get_open_incidents(self, session):
        """Test getting open incidents."""
        # Create incidents with different statuses
        inc1 = Incident(
            id=uuid.uuid4(),
            incident_number="INC0000020",
            title="Open incident",
            severity=IncidentSeverity.SEV2,
            status=IncidentStatus.OPEN,
            priority=2,
            reported_at=datetime.now(timezone.utc),
        )
        inc2 = Incident(
            id=uuid.uuid4(),
            incident_number="INC0000021",
            title="Resolved incident",
            severity=IncidentSeverity.SEV2,
            status=IncidentStatus.RESOLVED,
            priority=2,
            reported_at=datetime.now(timezone.utc),
        )
        inc3 = Incident(
            id=uuid.uuid4(),
            incident_number="INC0000022",
            title="Investigating incident",
            severity=IncidentSeverity.SEV3,
            status=IncidentStatus.INVESTIGATING,
            priority=3,
            reported_at=datetime.now(timezone.utc),
        )
        session.add_all([inc1, inc2, inc3])
        session.flush()

        repo = IncidentRepository(session)
        results = repo.get_open_incidents()

        # Should include OPEN and INVESTIGATING, not RESOLVED
        statuses = {r.status for r in results}
        assert IncidentStatus.OPEN in statuses or IncidentStatus.INVESTIGATING in statuses
        assert IncidentStatus.RESOLVED not in statuses

    def test_get_incidents_for_ci(self, session, sample_ci):
        """Test getting incidents for a CI."""
        # Create incident and link to CI
        incident = Incident(
            id=uuid.uuid4(),
            incident_number="INC0000030",
            title="CI-related incident",
            severity=IncidentSeverity.SEV2,
            status=IncidentStatus.OPEN,
            priority=2,
            reported_at=datetime.now(timezone.utc),
        )
        session.add(incident)
        session.flush()

        link = IncidentCILink(
            id=uuid.uuid4(),
            incident_id=incident.id,
            ci_id=sample_ci.id,
            impact_type="affected",
        )
        session.add(link)
        session.flush()

        repo = IncidentRepository(session)
        results = repo.get_incidents_for_ci(sample_ci.id)

        assert len(results) == 1
        assert results[0].id == incident.id

    def test_create(self, session):
        """Test creating an incident through repository."""
        repo = IncidentRepository(session)
        incident = Incident(
            id=uuid.uuid4(),
            incident_number="INC0000040",
            title="New incident",
            severity=IncidentSeverity.SEV3,
            status=IncidentStatus.OPEN,
            priority=3,
            reported_at=datetime.now(timezone.utc),
        )

        result = repo.create(incident)

        assert result.id == incident.id
        assert repo.get_by_id(incident.id) is not None

    def test_link_to_ci(self, session, sample_incident, sample_ci):
        """Test linking incident to CI through repository."""
        repo = IncidentRepository(session)
        link = repo.link_to_ci(sample_incident.id, sample_ci.id, "caused_by")

        assert link.incident_id == sample_incident.id
        assert link.ci_id == sample_ci.id
        assert link.impact_type == "caused_by"


class TestChangeRepository:
    """Tests for Change Repository."""

    def test_get_by_id(self, session, sample_change):
        """Test getting change by ID."""
        repo = ChangeRepository(session)
        result = repo.get_by_id(sample_change.id)

        assert result is not None
        assert result.id == sample_change.id

    def test_get_by_number(self, session, sample_change):
        """Test getting change by number."""
        repo = ChangeRepository(session)
        result = repo.get_by_number(sample_change.change_number)

        assert result is not None
        assert result.id == sample_change.id

    def test_list_pending(self, session):
        """Test listing pending changes."""
        # Create changes with different statuses
        chg1 = Change(
            id=uuid.uuid4(),
            change_number="CHG0000010",
            title="Submitted change",
            change_type=ChangeType.NORMAL,
            status=ChangeStatus.SUBMITTED,
            risk_level=RiskLevel.MEDIUM,
            requested_by="User1",
        )
        chg2 = Change(
            id=uuid.uuid4(),
            change_number="CHG0000011",
            title="Completed change",
            change_type=ChangeType.STANDARD,
            status=ChangeStatus.COMPLETED,
            risk_level=RiskLevel.LOW,
            requested_by="User2",
        )
        session.add_all([chg1, chg2])
        session.flush()

        repo = ChangeRepository(session)
        results = repo.list_pending()

        # Should include SUBMITTED but not COMPLETED
        numbers = [r.change_number for r in results]
        assert "CHG0000010" in numbers
        assert "CHG0000011" not in numbers

    def test_get_changes_for_ci(self, session, sample_ci):
        """Test getting changes for a CI."""
        # Create change and link to CI
        change = Change(
            id=uuid.uuid4(),
            change_number="CHG0000020",
            title="CI change",
            change_type=ChangeType.NORMAL,
            status=ChangeStatus.APPROVED,
            risk_level=RiskLevel.MEDIUM,
            requested_by="User1",
        )
        session.add(change)
        session.flush()

        link = ChangeCILink(
            id=uuid.uuid4(),
            change_id=change.id,
            ci_id=sample_ci.id,
            change_action="upgrade",
        )
        session.add(link)
        session.flush()

        repo = ChangeRepository(session)
        results = repo.get_changes_for_ci(sample_ci.id)

        assert len(results) == 1
        assert results[0].id == change.id

    def test_get_high_risk_changes(self, session):
        """Test getting high risk changes."""
        # Create changes with different risk levels
        chg1 = Change(
            id=uuid.uuid4(),
            change_number="CHG0000030",
            title="High risk change",
            change_type=ChangeType.NORMAL,
            status=ChangeStatus.SUBMITTED,
            risk_level=RiskLevel.HIGH,
            requested_by="User1",
        )
        chg2 = Change(
            id=uuid.uuid4(),
            change_number="CHG0000031",
            title="Low risk change",
            change_type=ChangeType.STANDARD,
            status=ChangeStatus.SUBMITTED,
            risk_level=RiskLevel.LOW,
            requested_by="User2",
        )
        session.add_all([chg1, chg2])
        session.flush()

        repo = ChangeRepository(session)
        results = repo.get_high_risk_changes()

        risk_levels = {r.risk_level for r in results}
        assert RiskLevel.HIGH in risk_levels or RiskLevel.CRITICAL in risk_levels

    def test_create(self, session):
        """Test creating a change through repository."""
        repo = ChangeRepository(session)
        change = Change(
            id=uuid.uuid4(),
            change_number="CHG0000040",
            title="New change",
            change_type=ChangeType.STANDARD,
            status=ChangeStatus.DRAFT,
            risk_level=RiskLevel.LOW,
            requested_by="User1",
        )

        result = repo.create(change)

        assert result.id == change.id
        assert repo.get_by_id(change.id) is not None

    def test_link_to_ci(self, session, sample_change, sample_ci):
        """Test linking change to CI through repository."""
        repo = ChangeRepository(session)
        link = repo.link_to_ci(sample_change.id, sample_ci.id, "upgrade")

        assert link.change_id == sample_change.id
        assert link.ci_id == sample_ci.id
        assert link.change_action == "upgrade"


class TestMetricRepository:
    """Tests for Metric Repository."""

    def test_get_latest_metrics(self, session, sample_ci):
        """Test getting latest metrics for a CI."""
        now = datetime.now(timezone.utc)

        # Create multiple metrics for same CI
        m1 = Metric(
            id=uuid.uuid4(),
            ci_id=sample_ci.id,
            metric_name="cpu_usage",
            metric_value=50.0,
            unit="percent",
            timestamp=now,
        )
        m2 = Metric(
            id=uuid.uuid4(),
            ci_id=sample_ci.id,
            metric_name="memory_usage",
            metric_value=70.0,
            unit="percent",
            timestamp=now,
        )
        session.add_all([m1, m2])
        session.flush()

        repo = MetricRepository(session)
        results = repo.get_latest_metrics(sample_ci.id)

        assert len(results) == 2
        names = {m.metric_name for m in results}
        assert "cpu_usage" in names
        assert "memory_usage" in names

    def test_get_latest_metrics_with_filter(self, session, sample_ci):
        """Test getting latest metrics with metric name filter."""
        now = datetime.now(timezone.utc)

        m1 = Metric(
            id=uuid.uuid4(),
            ci_id=sample_ci.id,
            metric_name="cpu_usage",
            metric_value=50.0,
            timestamp=now,
        )
        m2 = Metric(
            id=uuid.uuid4(),
            ci_id=sample_ci.id,
            metric_name="memory_usage",
            metric_value=70.0,
            timestamp=now,
        )
        session.add_all([m1, m2])
        session.flush()

        repo = MetricRepository(session)
        results = repo.get_latest_metrics(sample_ci.id, metric_names=["cpu_usage"])

        assert len(results) == 1
        assert results[0].metric_name == "cpu_usage"

    def test_create(self, session, sample_ci):
        """Test creating a metric through repository."""
        repo = MetricRepository(session)
        metric = Metric(
            id=uuid.uuid4(),
            ci_id=sample_ci.id,
            metric_name="disk_usage",
            metric_value=80.0,
            unit="percent",
            timestamp=datetime.now(timezone.utc),
        )

        result = repo.create(metric)

        assert result.id == metric.id

    def test_bulk_create(self, session, sample_ci):
        """Test bulk creating metrics."""
        repo = MetricRepository(session)
        now = datetime.now(timezone.utc)

        metrics = [
            Metric(
                id=uuid.uuid4(),
                ci_id=sample_ci.id,
                metric_name="request_count",
                metric_value=float(i * 100),
                timestamp=now,
            )
            for i in range(10)
        ]

        results = repo.bulk_create(metrics)

        assert len(results) == 10
