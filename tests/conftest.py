"""Pytest configuration and fixtures for InfraGraphAnalytics tests."""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator
from uuid import UUID
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.models.base import Base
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
)


# Use SQLite for testing (in-memory)
TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(scope="function")
def engine():
    """Create a test database engine."""
    engine = create_engine(TEST_DATABASE_URL, echo=False)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture(scope="function")
def session(engine) -> Generator[Session, None, None]:
    """Create a test database session."""
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def sample_ci_data() -> dict:
    """Sample Configuration Item data."""
    return {
        "id": uuid.uuid4(),
        "name": "test-server-01",
        "ci_type": CIType.SERVER,
        "status": CIStatus.ACTIVE,
        "criticality": CICriticality.HIGH,
        "description": "Test server for unit tests",
        "owner": "Test User",
        "team": "Test Team",
        "environment": "test",
        "location": "us-east-1a",
        "metadata_": {"os": "Ubuntu 22.04", "cpu_cores": 8},
    }


@pytest.fixture
def sample_ci(session, sample_ci_data) -> ConfigurationItem:
    """Create a sample CI in the test database."""
    ci = ConfigurationItem(**sample_ci_data)
    session.add(ci)
    session.flush()
    return ci


@pytest.fixture
def sample_incident_data(sample_ci) -> dict:
    """Sample Incident data."""
    return {
        "id": uuid.uuid4(),
        "incident_number": "INC0000001",
        "title": "Test incident for unit tests",
        "description": "This is a test incident",
        "severity": IncidentSeverity.SEV2,
        "status": IncidentStatus.OPEN,
        "priority": 2,
        "assigned_to": "Test Engineer",
        "assigned_team": "Test Team",
        "reported_at": datetime.now(timezone.utc),
    }


@pytest.fixture
def sample_incident(session, sample_incident_data) -> Incident:
    """Create a sample incident in the test database."""
    incident = Incident(**sample_incident_data)
    session.add(incident)
    session.flush()
    return incident


@pytest.fixture
def sample_change_data() -> dict:
    """Sample Change data."""
    return {
        "id": uuid.uuid4(),
        "change_number": "CHG0000001",
        "title": "Test change for unit tests",
        "description": "This is a test change request",
        "change_type": ChangeType.NORMAL,
        "status": ChangeStatus.SUBMITTED,
        "risk_level": RiskLevel.MEDIUM,
        "requested_by": "Test User",
        "assigned_to": "Test Engineer",
    }


@pytest.fixture
def sample_change(session, sample_change_data) -> Change:
    """Create a sample change in the test database."""
    change = Change(**sample_change_data)
    session.add(change)
    session.flush()
    return change


@pytest.fixture
def sample_data_path() -> Path:
    """Path to sample data files."""
    return project_root / "data" / "samples"


@pytest.fixture
def multiple_cis(session) -> list[ConfigurationItem]:
    """Create multiple CIs for testing relationships and queries."""
    cis = []

    # Server
    server = ConfigurationItem(
        id=uuid.uuid4(),
        name="prod-server-01",
        ci_type=CIType.SERVER,
        status=CIStatus.ACTIVE,
        criticality=CICriticality.HIGH,
        description="Production server",
        environment="production",
    )
    session.add(server)
    cis.append(server)

    # Database
    database = ConfigurationItem(
        id=uuid.uuid4(),
        name="prod-postgres",
        ci_type=CIType.DATABASE,
        status=CIStatus.ACTIVE,
        criticality=CICriticality.CRITICAL,
        description="Production PostgreSQL database",
        environment="production",
    )
    session.add(database)
    cis.append(database)

    # Application
    app = ConfigurationItem(
        id=uuid.uuid4(),
        name="api-service",
        ci_type=CIType.APPLICATION,
        status=CIStatus.ACTIVE,
        criticality=CICriticality.HIGH,
        description="API service application",
        environment="production",
    )
    session.add(app)
    cis.append(app)

    # Load balancer
    lb = ConfigurationItem(
        id=uuid.uuid4(),
        name="prod-alb",
        ci_type=CIType.LOAD_BALANCER,
        status=CIStatus.ACTIVE,
        criticality=CICriticality.CRITICAL,
        description="Production load balancer",
        environment="production",
    )
    session.add(lb)
    cis.append(lb)

    session.flush()

    # Create relationships
    # App depends on database
    rel1 = CIRelationship(
        id=uuid.uuid4(),
        source_ci_id=app.id,
        target_ci_id=database.id,
        relationship_type=RelationshipType.DEPENDS_ON,
    )
    session.add(rel1)

    # App depends on server (hosts)
    rel2 = CIRelationship(
        id=uuid.uuid4(),
        source_ci_id=server.id,
        target_ci_id=app.id,
        relationship_type=RelationshipType.HOSTS,
    )
    session.add(rel2)

    # LB load balances server
    rel3 = CIRelationship(
        id=uuid.uuid4(),
        source_ci_id=lb.id,
        target_ci_id=server.id,
        relationship_type=RelationshipType.LOAD_BALANCES,
    )
    session.add(rel3)

    session.flush()
    return cis
