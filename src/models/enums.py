"""Enumeration types for ITSM data models."""

from enum import Enum


class CIType(str, Enum):
    """Configuration Item types."""

    SERVER = "server"
    VIRTUAL_MACHINE = "virtual_machine"
    CONTAINER = "container"
    DATABASE = "database"
    APPLICATION = "application"
    SERVICE = "service"
    NETWORK_DEVICE = "network_device"
    LOAD_BALANCER = "load_balancer"
    STORAGE = "storage"
    KUBERNETES_CLUSTER = "kubernetes_cluster"
    CLOUD_RESOURCE = "cloud_resource"


class CIStatus(str, Enum):
    """Configuration Item status."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"
    DECOMMISSIONED = "decommissioned"
    PLANNED = "planned"


class CICriticality(str, Enum):
    """Configuration Item criticality level."""

    CRITICAL = "critical"  # Business-critical, no downtime tolerance
    HIGH = "high"  # Important, minimal downtime tolerance
    MEDIUM = "medium"  # Standard business operations
    LOW = "low"  # Non-essential, can tolerate extended downtime


class IncidentSeverity(str, Enum):
    """Incident severity levels."""

    SEV1 = "sev1"  # Critical - Major business impact
    SEV2 = "sev2"  # High - Significant impact
    SEV3 = "sev3"  # Medium - Moderate impact
    SEV4 = "sev4"  # Low - Minor impact


class IncidentStatus(str, Enum):
    """Incident lifecycle status."""

    OPEN = "open"
    INVESTIGATING = "investigating"
    IDENTIFIED = "identified"
    MONITORING = "monitoring"
    RESOLVED = "resolved"
    CLOSED = "closed"


class ChangeType(str, Enum):
    """Change request types."""

    STANDARD = "standard"  # Pre-approved, low risk
    NORMAL = "normal"  # Requires CAB approval
    EMERGENCY = "emergency"  # Urgent, expedited approval


class ChangeStatus(str, Enum):
    """Change request status."""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class RiskLevel(str, Enum):
    """Risk assessment levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RelationshipType(str, Enum):
    """CI relationship types for graph modeling."""

    DEPENDS_ON = "depends_on"  # A depends on B (A fails if B fails)
    HOSTS = "hosts"  # Server hosts application
    PROVIDES = "provides"  # Application provides service
    CONNECTS_TO = "connects_to"  # Network connectivity
    STORES_DATA_IN = "stores_data_in"  # App stores data in DB
    LOAD_BALANCES = "load_balances"  # LB distributes to servers
    MEMBER_OF = "member_of"  # Part of a cluster/group
    BACKED_BY = "backed_by"  # Storage backing


class ProblemStatus(str, Enum):
    """Problem record status."""

    OPEN = "open"
    ROOT_CAUSE_IDENTIFIED = "root_cause_identified"
    KNOWN_ERROR = "known_error"
    RESOLVED = "resolved"
    CLOSED = "closed"
