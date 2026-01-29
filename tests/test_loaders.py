"""Tests for data loaders."""

import json
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from src.ingestion.loaders import (
    parse_datetime,
    load_configuration_items,
    load_ci_relationships,
    load_incidents,
    load_changes,
    load_resolutions,
    load_metrics,
)


class TestParseDatetime:
    """Tests for datetime parsing utility."""

    def test_parse_datetime_with_z(self):
        """Test parsing ISO datetime with Z suffix."""
        result = parse_datetime("2024-01-15T14:30:00Z")

        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15
        assert result.hour == 14
        assert result.minute == 30

    def test_parse_datetime_with_timezone(self):
        """Test parsing ISO datetime with timezone offset."""
        result = parse_datetime("2024-01-15T14:30:00+00:00")

        assert result is not None
        assert result.year == 2024

    def test_parse_datetime_none(self):
        """Test parsing None returns None."""
        result = parse_datetime(None)

        assert result is None

    def test_parse_datetime_empty_string(self):
        """Test parsing empty string returns None."""
        result = parse_datetime("")

        assert result is None


class TestSampleDataFiles:
    """Tests for sample data file structure and content."""

    def test_configuration_items_file_exists(self, sample_data_path):
        """Test configuration_items.json exists."""
        file_path = sample_data_path / "configuration_items.json"
        assert file_path.exists(), f"File not found: {file_path}"

    def test_configuration_items_valid_json(self, sample_data_path):
        """Test configuration_items.json is valid JSON."""
        file_path = sample_data_path / "configuration_items.json"
        with open(file_path) as f:
            data = json.load(f)

        assert "configuration_items" in data
        assert len(data["configuration_items"]) > 0

    def test_configuration_items_required_fields(self, sample_data_path):
        """Test configuration items have required fields."""
        file_path = sample_data_path / "configuration_items.json"
        with open(file_path) as f:
            data = json.load(f)

        required_fields = ["id", "name", "ci_type", "status", "criticality"]

        for item in data["configuration_items"]:
            for field in required_fields:
                assert field in item, f"Missing field '{field}' in CI: {item.get('id', 'unknown')}"

    def test_incidents_file_exists(self, sample_data_path):
        """Test incidents.json exists."""
        file_path = sample_data_path / "incidents.json"
        assert file_path.exists(), f"File not found: {file_path}"

    def test_incidents_valid_json(self, sample_data_path):
        """Test incidents.json is valid JSON."""
        file_path = sample_data_path / "incidents.json"
        with open(file_path) as f:
            data = json.load(f)

        assert "incidents" in data
        assert len(data["incidents"]) > 0

    def test_incidents_required_fields(self, sample_data_path):
        """Test incidents have required fields."""
        file_path = sample_data_path / "incidents.json"
        with open(file_path) as f:
            data = json.load(f)

        required_fields = ["id", "incident_number", "title", "severity", "status", "reported_at"]

        for item in data["incidents"]:
            for field in required_fields:
                assert field in item, f"Missing field '{field}' in incident: {item.get('id', 'unknown')}"

    def test_changes_file_exists(self, sample_data_path):
        """Test changes.json exists."""
        file_path = sample_data_path / "changes.json"
        assert file_path.exists(), f"File not found: {file_path}"

    def test_changes_valid_json(self, sample_data_path):
        """Test changes.json is valid JSON."""
        file_path = sample_data_path / "changes.json"
        with open(file_path) as f:
            data = json.load(f)

        assert "changes" in data
        assert len(data["changes"]) > 0

    def test_ci_relationships_file_exists(self, sample_data_path):
        """Test ci_relationships.json exists."""
        file_path = sample_data_path / "ci_relationships.json"
        assert file_path.exists(), f"File not found: {file_path}"

    def test_ci_relationships_valid_json(self, sample_data_path):
        """Test ci_relationships.json is valid JSON."""
        file_path = sample_data_path / "ci_relationships.json"
        with open(file_path) as f:
            data = json.load(f)

        assert "relationships" in data
        assert len(data["relationships"]) > 0

    def test_ci_relationships_required_fields(self, sample_data_path):
        """Test relationships have required fields."""
        file_path = sample_data_path / "ci_relationships.json"
        with open(file_path) as f:
            data = json.load(f)

        required_fields = ["source_ci_id", "target_ci_id", "relationship_type"]

        for item in data["relationships"]:
            for field in required_fields:
                assert field in item, f"Missing field '{field}' in relationship"

    def test_resolutions_file_exists(self, sample_data_path):
        """Test resolutions.json exists."""
        file_path = sample_data_path / "resolutions.json"
        assert file_path.exists(), f"File not found: {file_path}"

    def test_resolutions_valid_json(self, sample_data_path):
        """Test resolutions.json is valid JSON."""
        file_path = sample_data_path / "resolutions.json"
        with open(file_path) as f:
            data = json.load(f)

        assert "resolutions" in data
        assert len(data["resolutions"]) > 0

    def test_metrics_file_exists(self, sample_data_path):
        """Test metrics.json exists."""
        file_path = sample_data_path / "metrics.json"
        assert file_path.exists(), f"File not found: {file_path}"

    def test_metrics_valid_json(self, sample_data_path):
        """Test metrics.json is valid JSON."""
        file_path = sample_data_path / "metrics.json"
        with open(file_path) as f:
            data = json.load(f)

        assert "metrics" in data
        assert len(data["metrics"]) > 0


class TestSampleDataIntegrity:
    """Tests for sample data integrity and consistency."""

    def test_incident_ci_references_valid(self, sample_data_path):
        """Test that incident CI references point to valid CIs."""
        # Load CIs
        ci_path = sample_data_path / "configuration_items.json"
        with open(ci_path) as f:
            ci_data = json.load(f)
        ci_ids = {item["id"] for item in ci_data["configuration_items"]}

        # Load incidents
        inc_path = sample_data_path / "incidents.json"
        with open(inc_path) as f:
            inc_data = json.load(f)

        # Check each incident's CI references
        for incident in inc_data["incidents"]:
            for ci_id in incident.get("affected_cis", []):
                assert ci_id in ci_ids, f"Invalid CI reference '{ci_id}' in incident {incident['id']}"

            if incident.get("caused_by_ci"):
                assert incident["caused_by_ci"] in ci_ids, \
                    f"Invalid caused_by_ci '{incident['caused_by_ci']}' in incident {incident['id']}"

    def test_relationship_ci_references_valid(self, sample_data_path):
        """Test that relationship CI references point to valid CIs."""
        # Load CIs
        ci_path = sample_data_path / "configuration_items.json"
        with open(ci_path) as f:
            ci_data = json.load(f)
        ci_ids = {item["id"] for item in ci_data["configuration_items"]}

        # Load relationships
        rel_path = sample_data_path / "ci_relationships.json"
        with open(rel_path) as f:
            rel_data = json.load(f)

        for rel in rel_data["relationships"]:
            assert rel["source_ci_id"] in ci_ids, \
                f"Invalid source_ci_id '{rel['source_ci_id']}' in relationship"
            assert rel["target_ci_id"] in ci_ids, \
                f"Invalid target_ci_id '{rel['target_ci_id']}' in relationship"

    def test_resolution_incident_references_valid(self, sample_data_path):
        """Test that resolution incident references point to valid incidents."""
        # Load incidents
        inc_path = sample_data_path / "incidents.json"
        with open(inc_path) as f:
            inc_data = json.load(f)
        incident_ids = {item["id"] for item in inc_data["incidents"]}

        # Load resolutions
        res_path = sample_data_path / "resolutions.json"
        with open(res_path) as f:
            res_data = json.load(f)

        for resolution in res_data["resolutions"]:
            assert resolution["incident_id"] in incident_ids, \
                f"Invalid incident_id '{resolution['incident_id']}' in resolution {resolution['id']}"

    def test_metrics_ci_references_valid(self, sample_data_path):
        """Test that metric CI references point to valid CIs."""
        # Load CIs
        ci_path = sample_data_path / "configuration_items.json"
        with open(ci_path) as f:
            ci_data = json.load(f)
        ci_ids = {item["id"] for item in ci_data["configuration_items"]}

        # Load metrics
        metrics_path = sample_data_path / "metrics.json"
        with open(metrics_path) as f:
            metrics_data = json.load(f)

        for metric_group in metrics_data["metrics"]:
            assert metric_group["ci_id"] in ci_ids, \
                f"Invalid ci_id '{metric_group['ci_id']}' in metrics"

    def test_change_ci_references_valid(self, sample_data_path):
        """Test that change CI references point to valid CIs."""
        # Load CIs
        ci_path = sample_data_path / "configuration_items.json"
        with open(ci_path) as f:
            ci_data = json.load(f)
        ci_ids = {item["id"] for item in ci_data["configuration_items"]}

        # Load changes
        change_path = sample_data_path / "changes.json"
        with open(change_path) as f:
            change_data = json.load(f)

        for change in change_data["changes"]:
            for ci_id in change.get("affected_cis", []):
                assert ci_id in ci_ids, \
                    f"Invalid CI reference '{ci_id}' in change {change['id']}"


class TestEnumValues:
    """Tests to ensure sample data uses valid enum values."""

    def test_ci_types_valid(self, sample_data_path):
        """Test that all CI types are valid enum values."""
        from src.models.enums import CIType

        valid_types = {e.value for e in CIType}

        ci_path = sample_data_path / "configuration_items.json"
        with open(ci_path) as f:
            data = json.load(f)

        for item in data["configuration_items"]:
            assert item["ci_type"] in valid_types, \
                f"Invalid ci_type '{item['ci_type']}' in CI {item['id']}"

    def test_ci_statuses_valid(self, sample_data_path):
        """Test that all CI statuses are valid enum values."""
        from src.models.enums import CIStatus

        valid_statuses = {e.value for e in CIStatus}

        ci_path = sample_data_path / "configuration_items.json"
        with open(ci_path) as f:
            data = json.load(f)

        for item in data["configuration_items"]:
            assert item["status"] in valid_statuses, \
                f"Invalid status '{item['status']}' in CI {item['id']}"

    def test_ci_criticalities_valid(self, sample_data_path):
        """Test that all CI criticalities are valid enum values."""
        from src.models.enums import CICriticality

        valid_criticalities = {e.value for e in CICriticality}

        ci_path = sample_data_path / "configuration_items.json"
        with open(ci_path) as f:
            data = json.load(f)

        for item in data["configuration_items"]:
            assert item["criticality"] in valid_criticalities, \
                f"Invalid criticality '{item['criticality']}' in CI {item['id']}"

    def test_incident_severities_valid(self, sample_data_path):
        """Test that all incident severities are valid enum values."""
        from src.models.enums import IncidentSeverity

        valid_severities = {e.value for e in IncidentSeverity}

        inc_path = sample_data_path / "incidents.json"
        with open(inc_path) as f:
            data = json.load(f)

        for item in data["incidents"]:
            assert item["severity"] in valid_severities, \
                f"Invalid severity '{item['severity']}' in incident {item['id']}"

    def test_incident_statuses_valid(self, sample_data_path):
        """Test that all incident statuses are valid enum values."""
        from src.models.enums import IncidentStatus

        valid_statuses = {e.value for e in IncidentStatus}

        inc_path = sample_data_path / "incidents.json"
        with open(inc_path) as f:
            data = json.load(f)

        for item in data["incidents"]:
            assert item["status"] in valid_statuses, \
                f"Invalid status '{item['status']}' in incident {item['id']}"

    def test_relationship_types_valid(self, sample_data_path):
        """Test that all relationship types are valid enum values."""
        from src.models.enums import RelationshipType

        valid_types = {e.value for e in RelationshipType}

        rel_path = sample_data_path / "ci_relationships.json"
        with open(rel_path) as f:
            data = json.load(f)

        for item in data["relationships"]:
            assert item["relationship_type"] in valid_types, \
                f"Invalid relationship_type '{item['relationship_type']}'"

    def test_change_types_valid(self, sample_data_path):
        """Test that all change types are valid enum values."""
        from src.models.enums import ChangeType

        valid_types = {e.value for e in ChangeType}

        change_path = sample_data_path / "changes.json"
        with open(change_path) as f:
            data = json.load(f)

        for item in data["changes"]:
            assert item["change_type"] in valid_types, \
                f"Invalid change_type '{item['change_type']}' in change {item['id']}"

    def test_change_statuses_valid(self, sample_data_path):
        """Test that all change statuses are valid enum values."""
        from src.models.enums import ChangeStatus

        valid_statuses = {e.value for e in ChangeStatus}

        change_path = sample_data_path / "changes.json"
        with open(change_path) as f:
            data = json.load(f)

        for item in data["changes"]:
            assert item["status"] in valid_statuses, \
                f"Invalid status '{item['status']}' in change {item['id']}"

    def test_risk_levels_valid(self, sample_data_path):
        """Test that all risk levels are valid enum values."""
        from src.models.enums import RiskLevel

        valid_levels = {e.value for e in RiskLevel}

        change_path = sample_data_path / "changes.json"
        with open(change_path) as f:
            data = json.load(f)

        for item in data["changes"]:
            assert item["risk_level"] in valid_levels, \
                f"Invalid risk_level '{item['risk_level']}' in change {item['id']}"
