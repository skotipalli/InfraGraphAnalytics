"""Data loaders for ingesting sample data into PostgreSQL."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID
import uuid

from sqlalchemy.orm import Session

from src.models import (
    ConfigurationItem,
    CIRelationship,
    Incident,
    IncidentCILink,
    Change,
    ChangeCILink,
    Resolution,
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
from src.database import get_session


def parse_datetime(dt_str: str | None) -> datetime | None:
    """Parse ISO datetime string."""
    if not dt_str:
        return None
    return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))


def load_configuration_items(
    session: Session,
    data_path: Path | str = "data/samples/configuration_items.json",
) -> list[ConfigurationItem]:
    """Load configuration items from JSON file into database."""
    data_path = Path(data_path)
    with open(data_path) as f:
        data = json.load(f)

    cis = []
    for item in data["configuration_items"]:
        ci = ConfigurationItem(
            id=uuid.UUID(item["id"].replace("ci-", "00000000-0000-0000-0000-")),
            name=item["name"],
            ci_type=CIType(item["ci_type"]),
            status=CIStatus(item.get("status", "active")),
            criticality=CICriticality(item.get("criticality", "medium")),
            description=item.get("description"),
            owner=item.get("owner"),
            team=item.get("team"),
            environment=item.get("environment"),
            location=item.get("location"),
            metadata_=item.get("metadata", {}),
        )
        session.merge(ci)
        cis.append(ci)

    session.flush()
    return cis


def load_ci_relationships(
    session: Session,
    data_path: Path | str = "data/samples/ci_relationships.json",
) -> list[CIRelationship]:
    """Load CI relationships from JSON file into database."""
    data_path = Path(data_path)
    with open(data_path) as f:
        data = json.load(f)

    relationships = []
    for item in data["relationships"]:
        rel = CIRelationship(
            id=uuid.uuid4(),
            source_ci_id=uuid.UUID(item["source_ci_id"].replace("ci-", "00000000-0000-0000-0000-")),
            target_ci_id=uuid.UUID(item["target_ci_id"].replace("ci-", "00000000-0000-0000-0000-")),
            relationship_type=RelationshipType(item["relationship_type"]),
            metadata_=item.get("metadata", {}),
        )
        session.add(rel)
        relationships.append(rel)

    session.flush()
    return relationships


def load_incidents(
    session: Session,
    data_path: Path | str = "data/samples/incidents.json",
) -> list[Incident]:
    """Load incidents from JSON file into database."""
    data_path = Path(data_path)
    with open(data_path) as f:
        data = json.load(f)

    incidents = []
    for item in data["incidents"]:
        incident = Incident(
            id=uuid.UUID(item["id"].replace("inc-", "00000000-0000-0000-0000-")),
            incident_number=item["incident_number"],
            title=item["title"],
            description=item.get("description"),
            severity=IncidentSeverity(item["severity"]),
            status=IncidentStatus(item.get("status", "open")),
            priority=item.get("priority", 3),
            assigned_to=item.get("assigned_to"),
            assigned_team=item.get("assigned_team"),
            reported_at=parse_datetime(item["reported_at"]),
            acknowledged_at=parse_datetime(item.get("acknowledged_at")),
            resolved_at=parse_datetime(item.get("resolved_at")),
            closed_at=parse_datetime(item.get("closed_at")),
            time_to_acknowledge_minutes=item.get("time_to_acknowledge_minutes"),
            time_to_resolve_minutes=item.get("time_to_resolve_minutes"),
            root_cause_summary=item.get("root_cause_summary"),
        )
        session.merge(incident)
        incidents.append(incident)

        # Create CI links
        for ci_id in item.get("affected_cis", []):
            link = IncidentCILink(
                id=uuid.uuid4(),
                incident_id=incident.id,
                ci_id=uuid.UUID(ci_id.replace("ci-", "00000000-0000-0000-0000-")),
                impact_type="affected",
            )
            session.merge(link)

        # Create caused_by link if present
        if item.get("caused_by_ci"):
            caused_link = IncidentCILink(
                id=uuid.uuid4(),
                incident_id=incident.id,
                ci_id=uuid.UUID(item["caused_by_ci"].replace("ci-", "00000000-0000-0000-0000-")),
                impact_type="caused_by",
            )
            session.merge(caused_link)

    session.flush()
    return incidents


def load_changes(
    session: Session,
    data_path: Path | str = "data/samples/changes.json",
) -> list[Change]:
    """Load changes from JSON file into database."""
    data_path = Path(data_path)
    with open(data_path) as f:
        data = json.load(f)

    changes = []
    for item in data["changes"]:
        change = Change(
            id=uuid.UUID(item["id"].replace("chg-", "00000000-0000-0000-0000-")),
            change_number=item["change_number"],
            title=item["title"],
            description=item.get("description"),
            change_type=ChangeType(item["change_type"]),
            status=ChangeStatus(item.get("status", "draft")),
            risk_level=RiskLevel(item.get("risk_level", "medium")),
            risk_score=item.get("risk_score"),
            impact_analysis=item.get("impact_analysis"),
            rollback_plan=item.get("rollback_plan"),
            requested_by=item["requested_by"],
            assigned_to=item.get("assigned_to"),
            approved_by=item.get("approved_by"),
            scheduled_start=parse_datetime(item.get("scheduled_start")),
            scheduled_end=parse_datetime(item.get("scheduled_end")),
            actual_start=parse_datetime(item.get("actual_start")),
            actual_end=parse_datetime(item.get("actual_end")),
            success=item.get("success"),
            post_implementation_review=item.get("post_implementation_review"),
        )
        session.merge(change)
        changes.append(change)

        # Create CI links
        for ci_id in item.get("affected_cis", []):
            link = ChangeCILink(
                id=uuid.uuid4(),
                change_id=change.id,
                ci_id=uuid.UUID(ci_id.replace("ci-", "00000000-0000-0000-0000-")),
                change_action="modify",
            )
            session.merge(link)

    session.flush()
    return changes


def load_resolutions(
    session: Session,
    data_path: Path | str = "data/samples/resolutions.json",
) -> list[Resolution]:
    """Load resolutions from JSON file into database."""
    data_path = Path(data_path)
    with open(data_path) as f:
        data = json.load(f)

    resolutions = []
    for item in data["resolutions"]:
        resolution = Resolution(
            id=uuid.UUID(item["id"].replace("res-", "00000000-0000-0000-0000-")),
            incident_id=uuid.UUID(item["incident_id"].replace("inc-", "00000000-0000-0000-0000-")),
            resolution_summary=item["resolution_summary"],
            resolution_steps=item.get("resolution_steps"),
            root_cause_category=item.get("root_cause_category"),
            preventive_actions=item.get("preventive_actions"),
            resolved_by=item.get("resolved_by"),
        )
        session.merge(resolution)
        resolutions.append(resolution)

    session.flush()
    return resolutions


def load_metrics(
    session: Session,
    data_path: Path | str = "data/samples/metrics.json",
) -> list[Metric]:
    """Load metrics from JSON file into database."""
    data_path = Path(data_path)
    with open(data_path) as f:
        data = json.load(f)

    metrics = []
    for metric_group in data["metrics"]:
        ci_id = uuid.UUID(metric_group["ci_id"].replace("ci-", "00000000-0000-0000-0000-"))
        metric_name = metric_group["metric_name"]

        for sample in metric_group["samples"]:
            metric = Metric(
                id=uuid.uuid4(),
                ci_id=ci_id,
                metric_name=metric_name,
                metric_value=sample["value"],
                unit=sample.get("unit"),
                timestamp=parse_datetime(sample["timestamp"]),
            )
            session.add(metric)
            metrics.append(metric)

    session.flush()
    return metrics


def load_all_sample_data(base_path: Path | str = "data/samples") -> dict[str, int]:
    """Load all sample data into the database."""
    base_path = Path(base_path)
    counts = {}

    with get_session() as session:
        # Load in dependency order
        cis = load_configuration_items(session, base_path / "configuration_items.json")
        counts["configuration_items"] = len(cis)

        rels = load_ci_relationships(session, base_path / "ci_relationships.json")
        counts["ci_relationships"] = len(rels)

        incidents = load_incidents(session, base_path / "incidents.json")
        counts["incidents"] = len(incidents)

        changes = load_changes(session, base_path / "changes.json")
        counts["changes"] = len(changes)

        resolutions = load_resolutions(session, base_path / "resolutions.json")
        counts["resolutions"] = len(resolutions)

        metrics = load_metrics(session, base_path / "metrics.json")
        counts["metrics"] = len(metrics)

    return counts
