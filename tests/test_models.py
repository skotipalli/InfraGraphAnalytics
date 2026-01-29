"""Tests for ITSM data models."""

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
    ChangeType,
    ChangeStatus,
    RiskLevel,
    RelationshipType,
    ProblemStatus,
)


class TestEnums:
    """Tests for enum types."""

    def test_ci_type_values(self):
        """Test CIType enum values."""
        assert CIType.SERVER.value == "server"
        assert CIType.DATABASE.value == "database"
        assert CIType.APPLICATION.value == "application"
        assert CIType.KUBERNETES_CLUSTER.value == "kubernetes_cluster"

    def test_ci_status_values(self):
        """Test CIStatus enum values."""
        assert CIStatus.ACTIVE.value == "active"
        assert CIStatus.INACTIVE.value == "inactive"
        assert CIStatus.MAINTENANCE.value == "maintenance"
        assert CIStatus.DECOMMISSIONED.value == "decommissioned"

    def test_criticality_values(self):
        """Test CICriticality enum values."""
        assert CICriticality.CRITICAL.value == "critical"
        assert CICriticality.HIGH.value == "high"
        assert CICriticality.MEDIUM.value == "medium"
        assert CICriticality.LOW.value == "low"

    def test_incident_severity_values(self):
        """Test IncidentSeverity enum values."""
        assert IncidentSeverity.SEV1.value == "sev1"
        assert IncidentSeverity.SEV2.value == "sev2"
        assert IncidentSeverity.SEV3.value == "sev3"
        assert IncidentSeverity.SEV4.value == "sev4"

    def test_change_type_values(self):
        """Test ChangeType enum values."""
        assert ChangeType.STANDARD.value == "standard"
        assert ChangeType.NORMAL.value == "normal"
        assert ChangeType.EMERGENCY.value == "emergency"

    def test_relationship_type_values(self):
        """Test RelationshipType enum values."""
        assert RelationshipType.DEPENDS_ON.value == "depends_on"
        assert RelationshipType.HOSTS.value == "hosts"
        assert RelationshipType.PROVIDES.value == "provides"
        assert RelationshipType.STORES_DATA_IN.value == "stores_data_in"


class TestConfigurationItem:
    """Tests for ConfigurationItem model."""

    def test_create_ci(self, session, sample_ci_data):
        """Test creating a configuration item."""
        ci = ConfigurationItem(**sample_ci_data)
        session.add(ci)
        session.flush()

        assert ci.id == sample_ci_data["id"]
        assert ci.name == sample_ci_data["name"]
        assert ci.ci_type == CIType.SERVER
        assert ci.status == CIStatus.ACTIVE
        assert ci.criticality == CICriticality.HIGH

    def test_ci_default_values(self, session):
        """Test CI default values."""
        ci = ConfigurationItem(
            id=uuid.uuid4(),
            name="test-ci",
            ci_type=CIType.APPLICATION,
        )
        session.add(ci)
        session.flush()

        assert ci.status == CIStatus.ACTIVE
        assert ci.criticality == CICriticality.MEDIUM

    def test_ci_metadata(self, session, sample_ci):
        """Test CI metadata storage."""
        assert sample_ci.metadata_ is not None
        assert sample_ci.metadata_.get("os") == "Ubuntu 22.04"
        assert sample_ci.metadata_.get("cpu_cores") == 8

    def test_ci_query_by_type(self, session, multiple_cis):
        """Test querying CIs by type."""
        from sqlalchemy import select

        stmt = select(ConfigurationItem).where(
            ConfigurationItem.ci_type == CIType.DATABASE
        )
        results = list(session.execute(stmt).scalars().all())

        assert len(results) == 1
        assert results[0].name == "prod-postgres"

    def test_ci_query_by_criticality(self, session, multiple_cis):
        """Test querying CIs by criticality."""
        from sqlalchemy import select

        stmt = select(ConfigurationItem).where(
            ConfigurationItem.criticality == CICriticality.CRITICAL
        )
        results = list(session.execute(stmt).scalars().all())

        assert len(results) == 2  # Database and load balancer
        names = [ci.name for ci in results]
        assert "prod-postgres" in names
        assert "prod-alb" in names


class TestCIRelationship:
    """Tests for CIRelationship model."""

    def test_create_relationship(self, session, multiple_cis):
        """Test creating a CI relationship."""
        from sqlalchemy import select

        stmt = select(CIRelationship)
        results = list(session.execute(stmt).scalars().all())

        # We created 3 relationships in the fixture
        assert len(results) == 3

    def test_relationship_types(self, session, multiple_cis):
        """Test different relationship types."""
        from sqlalchemy import select

        # Check DEPENDS_ON relationship
        stmt = select(CIRelationship).where(
            CIRelationship.relationship_type == RelationshipType.DEPENDS_ON
        )
        results = list(session.execute(stmt).scalars().all())
        assert len(results) == 1

        # Check HOSTS relationship
        stmt = select(CIRelationship).where(
            CIRelationship.relationship_type == RelationshipType.HOSTS
        )
        results = list(session.execute(stmt).scalars().all())
        assert len(results) == 1

        # Check LOAD_BALANCES relationship
        stmt = select(CIRelationship).where(
            CIRelationship.relationship_type == RelationshipType.LOAD_BALANCES
        )
        results = list(session.execute(stmt).scalars().all())
        assert len(results) == 1


class TestIncident:
    """Tests for Incident model."""

    def test_create_incident(self, session, sample_incident_data):
        """Test creating an incident."""
        incident = Incident(**sample_incident_data)
        session.add(incident)
        session.flush()

        assert incident.incident_number == "INC0000001"
        assert incident.severity == IncidentSeverity.SEV2
        assert incident.status == IncidentStatus.OPEN

    def test_incident_ci_link(self, session, sample_incident, sample_ci):
        """Test linking incident to CI."""
        link = IncidentCILink(
            id=uuid.uuid4(),
            incident_id=sample_incident.id,
            ci_id=sample_ci.id,
            impact_type="affected",
        )
        session.add(link)
        session.flush()

        assert link.incident_id == sample_incident.id
        assert link.ci_id == sample_ci.id
        assert link.impact_type == "affected"

    def test_incident_timestamps(self, session, sample_incident_data):
        """Test incident timestamp fields."""
        now = datetime.now(timezone.utc)
        sample_incident_data["acknowledged_at"] = now
        sample_incident_data["resolved_at"] = now
        sample_incident_data["time_to_acknowledge_minutes"] = 5
        sample_incident_data["time_to_resolve_minutes"] = 60

        incident = Incident(**sample_incident_data)
        session.add(incident)
        session.flush()

        assert incident.time_to_acknowledge_minutes == 5
        assert incident.time_to_resolve_minutes == 60


class TestChange:
    """Tests for Change model."""

    def test_create_change(self, session, sample_change_data):
        """Test creating a change request."""
        change = Change(**sample_change_data)
        session.add(change)
        session.flush()

        assert change.change_number == "CHG0000001"
        assert change.change_type == ChangeType.NORMAL
        assert change.status == ChangeStatus.SUBMITTED
        assert change.risk_level == RiskLevel.MEDIUM

    def test_change_ci_link(self, session, sample_change, sample_ci):
        """Test linking change to CI."""
        link = ChangeCILink(
            id=uuid.uuid4(),
            change_id=sample_change.id,
            ci_id=sample_ci.id,
            change_action="modify",
        )
        session.add(link)
        session.flush()

        assert link.change_id == sample_change.id
        assert link.ci_id == sample_ci.id
        assert link.change_action == "modify"

    def test_change_risk_score(self, session, sample_change_data):
        """Test change risk score field."""
        sample_change_data["risk_score"] = 75.5
        change = Change(**sample_change_data)
        session.add(change)
        session.flush()

        assert change.risk_score == 75.5


class TestResolution:
    """Tests for Resolution model."""

    def test_create_resolution(self, session, sample_incident):
        """Test creating a resolution."""
        resolution = Resolution(
            id=uuid.uuid4(),
            incident_id=sample_incident.id,
            resolution_summary="Fixed by restarting the service",
            resolution_steps="1. SSH into server\n2. Restart service\n3. Verify",
            root_cause_category="config_change",
            preventive_actions="Add monitoring alerts",
            resolved_by="Test Engineer",
        )
        session.add(resolution)
        session.flush()

        assert resolution.incident_id == sample_incident.id
        assert resolution.root_cause_category == "config_change"


class TestMetric:
    """Tests for Metric model."""

    def test_create_metric(self, session, sample_ci):
        """Test creating a metric."""
        metric = Metric(
            id=uuid.uuid4(),
            ci_id=sample_ci.id,
            metric_name="cpu_usage",
            metric_value=75.5,
            unit="percent",
            timestamp=datetime.now(timezone.utc),
        )
        session.add(metric)
        session.flush()

        assert metric.metric_name == "cpu_usage"
        assert metric.metric_value == 75.5
        assert metric.unit == "percent"

    def test_multiple_metrics(self, session, sample_ci):
        """Test creating multiple metrics for same CI."""
        now = datetime.now(timezone.utc)
        metrics = [
            Metric(
                id=uuid.uuid4(),
                ci_id=sample_ci.id,
                metric_name="cpu_usage",
                metric_value=float(i * 10),
                unit="percent",
                timestamp=now,
            )
            for i in range(5)
        ]
        session.add_all(metrics)
        session.flush()

        from sqlalchemy import select

        stmt = select(Metric).where(Metric.ci_id == sample_ci.id)
        results = list(session.execute(stmt).scalars().all())

        assert len(results) == 5


class TestProblem:
    """Tests for Problem model."""

    def test_create_problem(self, session):
        """Test creating a problem record."""
        problem = Problem(
            id=uuid.uuid4(),
            problem_number="PRB0000001",
            title="Recurring database connection issues",
            description="Multiple incidents related to DB connections",
            status=ProblemStatus.OPEN,
            assigned_team="Database Team",
        )
        session.add(problem)
        session.flush()

        assert problem.problem_number == "PRB0000001"
        assert problem.status == ProblemStatus.OPEN

    def test_problem_with_root_cause(self, session):
        """Test problem with root cause identified."""
        problem = Problem(
            id=uuid.uuid4(),
            problem_number="PRB0000002",
            title="Memory leaks in API service",
            status=ProblemStatus.ROOT_CAUSE_IDENTIFIED,
            root_cause="Memory leak in connection pool management",
            workaround="Restart service every 6 hours",
            permanent_fix="Upgrade to v2.0 with fixed connection pool",
        )
        session.add(problem)
        session.flush()

        assert problem.status == ProblemStatus.ROOT_CAUSE_IDENTIFIED
        assert problem.root_cause is not None
        assert problem.workaround is not None
