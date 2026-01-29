"""Neo4j connection management."""

from contextlib import contextmanager
from typing import Any, Generator, Optional

from neo4j import GraphDatabase, Driver, Session

from src.config import get_settings


class Neo4jConnection:
    """Neo4j database connection manager."""

    _instance: Optional["Neo4jConnection"] = None
    _driver: Optional[Driver] = None

    def __new__(cls) -> "Neo4jConnection":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._driver is None:
            settings = get_settings()
            self._driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
            )

    @property
    def driver(self) -> Driver:
        """Get Neo4j driver."""
        if self._driver is None:
            raise RuntimeError("Neo4j driver not initialized")
        return self._driver

    def close(self) -> None:
        """Close the connection."""
        if self._driver:
            self._driver.close()
            self._driver = None

    def verify_connectivity(self) -> bool:
        """Verify database connectivity."""
        try:
            self.driver.verify_connectivity()
            return True
        except Exception:
            return False

    @contextmanager
    def session(self, database: str = "neo4j") -> Generator[Session, None, None]:
        """Get a Neo4j session as context manager."""
        session = self.driver.session(database=database)
        try:
            yield session
        finally:
            session.close()

    def execute_query(
        self,
        query: str,
        parameters: Optional[dict[str, Any]] = None,
        database: str = "neo4j",
    ) -> list[dict[str, Any]]:
        """Execute a Cypher query and return results."""
        with self.session(database) as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def execute_write(
        self,
        query: str,
        parameters: Optional[dict[str, Any]] = None,
        database: str = "neo4j",
    ) -> dict[str, Any]:
        """Execute a write query and return summary."""
        with self.session(database) as session:
            result = session.run(query, parameters or {})
            summary = result.consume()
            return {
                "nodes_created": summary.counters.nodes_created,
                "nodes_deleted": summary.counters.nodes_deleted,
                "relationships_created": summary.counters.relationships_created,
                "relationships_deleted": summary.counters.relationships_deleted,
                "properties_set": summary.counters.properties_set,
            }


_neo4j_connection: Optional[Neo4jConnection] = None


def get_neo4j_connection() -> Neo4jConnection:
    """Get or create Neo4j connection singleton."""
    global _neo4j_connection
    if _neo4j_connection is None:
        _neo4j_connection = Neo4jConnection()
    return _neo4j_connection


def init_graph_schema() -> None:
    """Initialize graph schema with constraints and indexes."""
    conn = get_neo4j_connection()

    # Create constraints
    constraints = [
        "CREATE CONSTRAINT ci_id IF NOT EXISTS FOR (ci:ConfigurationItem) REQUIRE ci.id IS UNIQUE",
        "CREATE CONSTRAINT service_id IF NOT EXISTS FOR (s:Service) REQUIRE s.id IS UNIQUE",
        "CREATE CONSTRAINT application_id IF NOT EXISTS FOR (a:Application) REQUIRE a.id IS UNIQUE",
        "CREATE CONSTRAINT server_id IF NOT EXISTS FOR (s:Server) REQUIRE s.id IS UNIQUE",
        "CREATE CONSTRAINT database_id IF NOT EXISTS FOR (d:Database) REQUIRE d.id IS UNIQUE",
        "CREATE CONSTRAINT incident_id IF NOT EXISTS FOR (i:Incident) REQUIRE i.id IS UNIQUE",
        "CREATE CONSTRAINT change_id IF NOT EXISTS FOR (c:Change) REQUIRE c.id IS UNIQUE",
    ]

    # Create indexes
    indexes = [
        "CREATE INDEX ci_name IF NOT EXISTS FOR (ci:ConfigurationItem) ON (ci.name)",
        "CREATE INDEX ci_type IF NOT EXISTS FOR (ci:ConfigurationItem) ON (ci.type)",
        "CREATE INDEX ci_criticality IF NOT EXISTS FOR (ci:ConfigurationItem) ON (ci.criticality)",
        "CREATE INDEX incident_severity IF NOT EXISTS FOR (i:Incident) ON (i.severity)",
        "CREATE INDEX incident_status IF NOT EXISTS FOR (i:Incident) ON (i.status)",
    ]

    for constraint in constraints:
        try:
            conn.execute_write(constraint)
        except Exception:
            pass  # Constraint may already exist

    for index in indexes:
        try:
            conn.execute_write(index)
        except Exception:
            pass  # Index may already exist
