#!/usr/bin/env python3
"""Load sample data into InfraGraphAnalytics databases."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.ingestion.loaders import load_all_sample_data
from src.ingestion.graph_sync import GraphSyncPipeline


def main():
    """Load all sample data."""
    print("=" * 60)
    print("InfraGraphAnalytics Sample Data Loader")
    print("=" * 60)

    data_path = project_root / "data" / "samples"

    # Load data into PostgreSQL
    print("\n[1/2] Loading data into PostgreSQL...")
    try:
        counts = load_all_sample_data(data_path)
        print("  Loaded successfully:")
        for entity, count in counts.items():
            print(f"    - {entity}: {count} records")
    except Exception as e:
        print(f"  ERROR: Data loading failed: {e}")
        return 1

    # Sync to Neo4j
    print("\n[2/2] Syncing data to Neo4j...")
    try:
        pipeline = GraphSyncPipeline()
        sync_counts = pipeline.full_sync()
        print("  Synced successfully:")
        for entity, count in sync_counts.items():
            print(f"    - {entity}: {count} nodes/relationships")

        # Create initial snapshot for drift detection
        snapshot = pipeline.create_graph_snapshot("initial_baseline")
        print(f"  Created baseline snapshot: {snapshot.get('snapshot_name')}")
    except Exception as e:
        print(f"  WARNING: Neo4j sync failed: {e}")
        print("  (Neo4j is optional for basic functionality)")

    print("\n" + "=" * 60)
    print("Sample data loading complete!")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
