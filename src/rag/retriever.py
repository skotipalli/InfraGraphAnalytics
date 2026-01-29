"""Vector and hybrid retrieval for RAG."""

from dataclasses import dataclass
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config import get_settings
from src.database import get_session
from src.ingestion.embedding_generator import EmbeddingGenerator


@dataclass
class RetrievalResult:
    """Result from vector retrieval."""

    id: str
    content: str
    similarity: float
    metadata: dict[str, Any]
    source_type: str  # incident, resolution, ci, knowledge


class VectorRetriever:
    """Retriever using pgvector for semantic search."""

    def __init__(self):
        self.settings = get_settings()
        self.embedding_generator = EmbeddingGenerator()

    def search_incidents(
        self,
        query: str,
        top_k: int = 5,
        min_similarity: float = 0.7,
        session: Optional[Session] = None,
    ) -> list[RetrievalResult]:
        """Search for similar incidents."""
        query_embedding = self.embedding_generator.generate_embedding(query)

        sql = text("""
            SELECT
                ie.incident_id::text as id,
                ie.content,
                1 - (ie.embedding <=> :embedding::vector) as similarity,
                i.incident_number,
                i.title,
                i.severity,
                i.status,
                i.root_cause_summary
            FROM incident_embeddings ie
            JOIN incidents i ON ie.incident_id = i.id
            WHERE 1 - (ie.embedding <=> :embedding::vector) >= :min_similarity
            ORDER BY ie.embedding <=> :embedding::vector
            LIMIT :top_k
        """)

        def execute_query(sess: Session) -> list[RetrievalResult]:
            result = sess.execute(sql, {
                "embedding": query_embedding,
                "min_similarity": min_similarity,
                "top_k": top_k,
            })
            rows = result.fetchall()

            return [
                RetrievalResult(
                    id=row.id,
                    content=row.content,
                    similarity=float(row.similarity),
                    metadata={
                        "incident_number": row.incident_number,
                        "title": row.title,
                        "severity": row.severity,
                        "status": row.status,
                        "root_cause_summary": row.root_cause_summary,
                    },
                    source_type="incident",
                )
                for row in rows
            ]

        if session:
            return execute_query(session)
        else:
            with get_session() as sess:
                return execute_query(sess)

    def search_resolutions(
        self,
        query: str,
        top_k: int = 5,
        min_similarity: float = 0.7,
        session: Optional[Session] = None,
    ) -> list[RetrievalResult]:
        """Search for similar resolutions."""
        query_embedding = self.embedding_generator.generate_embedding(query)

        sql = text("""
            SELECT
                re.resolution_id::text as id,
                re.content,
                1 - (re.embedding <=> :embedding::vector) as similarity,
                r.resolution_summary,
                r.resolution_steps,
                r.root_cause_category,
                r.preventive_actions,
                i.incident_number,
                i.title as incident_title
            FROM resolution_embeddings re
            JOIN resolutions r ON re.resolution_id = r.id
            JOIN incidents i ON r.incident_id = i.id
            WHERE 1 - (re.embedding <=> :embedding::vector) >= :min_similarity
            ORDER BY re.embedding <=> :embedding::vector
            LIMIT :top_k
        """)

        def execute_query(sess: Session) -> list[RetrievalResult]:
            result = sess.execute(sql, {
                "embedding": query_embedding,
                "min_similarity": min_similarity,
                "top_k": top_k,
            })
            rows = result.fetchall()

            return [
                RetrievalResult(
                    id=row.id,
                    content=row.content,
                    similarity=float(row.similarity),
                    metadata={
                        "resolution_summary": row.resolution_summary,
                        "resolution_steps": row.resolution_steps,
                        "root_cause_category": row.root_cause_category,
                        "preventive_actions": row.preventive_actions,
                        "incident_number": row.incident_number,
                        "incident_title": row.incident_title,
                    },
                    source_type="resolution",
                )
                for row in rows
            ]

        if session:
            return execute_query(session)
        else:
            with get_session() as sess:
                return execute_query(sess)

    def search_cis(
        self,
        query: str,
        top_k: int = 5,
        min_similarity: float = 0.7,
        session: Optional[Session] = None,
    ) -> list[RetrievalResult]:
        """Search for similar configuration items."""
        query_embedding = self.embedding_generator.generate_embedding(query)

        sql = text("""
            SELECT
                ce.ci_id::text as id,
                ce.content,
                1 - (ce.embedding <=> :embedding::vector) as similarity,
                ci.name,
                ci.ci_type,
                ci.criticality,
                ci.description,
                ci.team,
                ci.environment
            FROM ci_embeddings ce
            JOIN configuration_items ci ON ce.ci_id = ci.id
            WHERE 1 - (ce.embedding <=> :embedding::vector) >= :min_similarity
            ORDER BY ce.embedding <=> :embedding::vector
            LIMIT :top_k
        """)

        def execute_query(sess: Session) -> list[RetrievalResult]:
            result = sess.execute(sql, {
                "embedding": query_embedding,
                "min_similarity": min_similarity,
                "top_k": top_k,
            })
            rows = result.fetchall()

            return [
                RetrievalResult(
                    id=row.id,
                    content=row.content,
                    similarity=float(row.similarity),
                    metadata={
                        "name": row.name,
                        "ci_type": row.ci_type,
                        "criticality": row.criticality,
                        "description": row.description,
                        "team": row.team,
                        "environment": row.environment,
                    },
                    source_type="ci",
                )
                for row in rows
            ]

        if session:
            return execute_query(session)
        else:
            with get_session() as sess:
                return execute_query(sess)


class HybridRetriever:
    """
    Hybrid retriever combining vector search with graph queries.
    Provides enriched context for LLM generation.
    """

    def __init__(self):
        self.vector_retriever = VectorRetriever()
        # Import here to avoid circular dependency
        from src.graph import GraphAnalytics
        self.graph_analytics = GraphAnalytics()

    def retrieve_for_incident_analysis(
        self,
        incident_description: str,
        affected_ci_id: Optional[str] = None,
        top_k: int = 5,
    ) -> dict[str, Any]:
        """
        Retrieve context for incident root cause analysis.
        Combines:
        - Similar past incidents
        - Relevant resolutions
        - CI information
        - Graph-based dependencies (if CI ID provided)
        """
        context = {
            "similar_incidents": [],
            "relevant_resolutions": [],
            "affected_ci_info": None,
            "dependencies": [],
            "root_cause_candidates": [],
        }

        # Vector search for similar incidents
        context["similar_incidents"] = self.vector_retriever.search_incidents(
            incident_description, top_k=top_k
        )

        # Vector search for relevant resolutions
        context["relevant_resolutions"] = self.vector_retriever.search_resolutions(
            incident_description, top_k=top_k
        )

        # If CI ID provided, get graph context
        if affected_ci_id:
            # Get CI info via vector search
            ci_results = self.vector_retriever.search_cis(
                affected_ci_id, top_k=1, min_similarity=0.0
            )
            if ci_results:
                context["affected_ci_info"] = ci_results[0]

            # Get root cause candidates from graph
            candidates = self.graph_analytics.find_root_cause_candidates(
                affected_ci_id, max_depth=5
            )
            context["root_cause_candidates"] = [
                {
                    "ci_name": c.ci.get("name"),
                    "ci_type": c.ci.get("type"),
                    "confidence": c.confidence_score,
                    "reasoning": c.reasoning,
                }
                for c in candidates[:5]
            ]

        return context

    def retrieve_for_change_risk(
        self,
        change_description: str,
        affected_ci_ids: list[str],
    ) -> dict[str, Any]:
        """
        Retrieve context for change risk assessment.
        Combines:
        - Similar past incidents on affected CIs
        - Blast radius analysis
        - CI criticality information
        """
        context = {
            "related_incidents": [],
            "blast_radius": [],
            "risk_scores": [],
            "ci_info": [],
        }

        # Search for incidents related to change description
        context["related_incidents"] = self.vector_retriever.search_incidents(
            change_description, top_k=5
        )

        # Analyze each affected CI
        for ci_id in affected_ci_ids:
            # Get blast radius
            blast = self.graph_analytics.calculate_blast_radius(ci_id)
            context["blast_radius"].append({
                "ci_id": ci_id,
                "source_ci": blast.source_ci.get("name") if blast.source_ci else None,
                "affected_count": blast.total_impact_count,
                "critical_count": blast.critical_impact_count,
                "affected_services": [s.get("name") for s in blast.affected_services],
            })

            # Get risk score
            risk = self.graph_analytics.calculate_change_risk_score(ci_id)
            context["risk_scores"].append(risk)

        return context

    def retrieve_for_capacity_analysis(
        self,
        ci_id: str,
        metric_description: str,
    ) -> dict[str, Any]:
        """
        Retrieve context for capacity and saturation analysis.
        """
        context = {
            "similar_capacity_incidents": [],
            "ci_info": None,
            "dependent_services": [],
        }

        # Search for capacity-related incidents
        search_query = f"capacity saturation resource exhaustion {metric_description}"
        context["similar_capacity_incidents"] = self.vector_retriever.search_incidents(
            search_query, top_k=5
        )

        # Get service dependency tree
        tree = self.graph_analytics.get_service_dependency_tree(ci_id)
        if tree:
            context["ci_info"] = tree.get("service")
            context["dependent_services"] = tree.get("dependencies", [])

        return context
