#!/usr/bin/env python3
"""Initialize databases for InfraGraphAnalytics."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.database.connection import init_database, get_engine
from src.graph.connection import init_graph_schema, get_neo4j_connection


def main():
    """Initialize all databases."""
    print("=" * 60)
    print("InfraGraphAnalytics Database Initialization")
    print("=" * 60)

    # Initialize PostgreSQL
    print("\n[1/2] Initializing PostgreSQL...")
    try:
        init_database()
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute("SELECT version();")
            version = result.fetchone()[0]
            print(f"  PostgreSQL connected: {version[:50]}...")
        print("  PostgreSQL tables created successfully.")
    except Exception as e:
        print(f"  ERROR: PostgreSQL initialization failed: {e}")
        return 1

    # Initialize Neo4j
    print("\n[2/2] Initializing Neo4j...")
    try:
        conn = get_neo4j_connection()
        if conn.verify_connectivity():
            print("  Neo4j connected successfully.")
            init_graph_schema()
            print("  Neo4j schema initialized.")
        else:
            print("  WARNING: Could not connect to Neo4j.")
    except Exception as e:
        print(f"  WARNING: Neo4j initialization failed: {e}")
        print("  (Neo4j is optional for basic functionality)")

    print("\n" + "=" * 60)
    print("Database initialization complete!")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
