"""Main RAG engine orchestrating retrieval and generation."""

from typing import Any, Optional
from dataclasses import dataclass

from .retriever import HybridRetriever, VectorRetriever, RetrievalResult
from .generator import ResponseGenerator, GeneratedResponse


@dataclass
class RAGResponse:
    """Complete RAG response with context and generation."""

    query: str
    retrieved_context: dict[str, Any]
    generated_response: GeneratedResponse
    response_type: str  # incident_analysis, change_risk, resolution, capacity


class RAGEngine:
    """
    Main RAG engine for InfraGraphAnalytics.
    Orchestrates retrieval and generation for various use cases.
    """

    def __init__(self):
        self.hybrid_retriever = HybridRetriever()
        self.vector_retriever = VectorRetriever()
        self.generator = ResponseGenerator()

    def analyze_incident(
        self,
        incident_description: str,
        affected_ci_id: Optional[str] = None,
        top_k: int = 5,
    ) -> RAGResponse:
        """
        Analyze an incident using RAG.
        Retrieves similar incidents, resolutions, and graph context.
        Generates root cause analysis and recommendations.
        """
        # Retrieve context
        context = self.hybrid_retriever.retrieve_for_incident_analysis(
            incident_description=incident_description,
            affected_ci_id=affected_ci_id,
            top_k=top_k,
        )

        # Generate analysis
        response = self.generator.generate_incident_analysis(
            incident_description=incident_description,
            context=context,
        )

        return RAGResponse(
            query=incident_description,
            retrieved_context=context,
            generated_response=response,
            response_type="incident_analysis",
        )

    def assess_change_risk(
        self,
        change_description: str,
        affected_ci_ids: list[str],
    ) -> RAGResponse:
        """
        Assess risk for a proposed change using RAG.
        Retrieves related incidents, blast radius, and risk factors.
        Generates risk assessment and recommendations.
        """
        # Retrieve context
        context = self.hybrid_retriever.retrieve_for_change_risk(
            change_description=change_description,
            affected_ci_ids=affected_ci_ids,
        )

        # Generate risk assessment
        response = self.generator.generate_change_risk_assessment(
            change_description=change_description,
            context=context,
        )

        return RAGResponse(
            query=change_description,
            retrieved_context=context,
            generated_response=response,
            response_type="change_risk",
        )

    def recommend_resolution(
        self,
        incident_description: str,
        top_k: int = 5,
    ) -> RAGResponse:
        """
        Recommend resolution steps for an incident.
        Retrieves similar resolutions and generates adapted steps.
        """
        # Retrieve context focused on resolutions
        context = {
            "relevant_resolutions": self.vector_retriever.search_resolutions(
                incident_description, top_k=top_k
            ),
            "similar_incidents": self.vector_retriever.search_incidents(
                incident_description, top_k=top_k
            ),
        }

        # Generate resolution recommendation
        response = self.generator.generate_resolution_recommendation(
            incident_description=incident_description,
            context=context,
        )

        return RAGResponse(
            query=incident_description,
            retrieved_context=context,
            generated_response=response,
            response_type="resolution",
        )

    def analyze_capacity(
        self,
        ci_id: str,
        metric_info: str,
    ) -> RAGResponse:
        """
        Analyze capacity and saturation for a CI.
        Retrieves related capacity incidents and dependency information.
        """
        # Retrieve context
        context = self.hybrid_retriever.retrieve_for_capacity_analysis(
            ci_id=ci_id,
            metric_description=metric_info,
        )

        # Generate capacity analysis
        response = self.generator.generate_capacity_analysis(
            metric_info=metric_info,
            context=context,
        )

        return RAGResponse(
            query=metric_info,
            retrieved_context=context,
            generated_response=response,
            response_type="capacity",
        )

    def search_knowledge(
        self,
        query: str,
        search_type: str = "all",
        top_k: int = 10,
    ) -> dict[str, list[RetrievalResult]]:
        """
        Search knowledge base without generation.
        Useful for browsing and exploration.
        """
        results = {}

        if search_type in ("all", "incidents"):
            results["incidents"] = self.vector_retriever.search_incidents(
                query, top_k=top_k
            )

        if search_type in ("all", "resolutions"):
            results["resolutions"] = self.vector_retriever.search_resolutions(
                query, top_k=top_k
            )

        if search_type in ("all", "cis"):
            results["configuration_items"] = self.vector_retriever.search_cis(
                query, top_k=top_k
            )

        return results

    def conversational_query(
        self,
        user_query: str,
    ) -> RAGResponse:
        """
        Handle a general conversational query about infrastructure.
        Automatically determines the best retrieval strategy.
        """
        # Determine query type based on keywords
        query_lower = user_query.lower()

        if any(word in query_lower for word in ["incident", "outage", "failure", "down"]):
            return self.analyze_incident(user_query)
        elif any(word in query_lower for word in ["change", "deploy", "upgrade", "update"]):
            # For conversational queries about changes, we need to extract CI IDs
            # For now, return a search-based response
            context = {
                "related_incidents": self.vector_retriever.search_incidents(
                    user_query, top_k=5
                ),
            }
            response = GeneratedResponse(
                content="Please provide the specific CIs affected by the change for a complete risk assessment.",
            )
            return RAGResponse(
                query=user_query,
                retrieved_context=context,
                generated_response=response,
                response_type="change_risk",
            )
        elif any(word in query_lower for word in ["capacity", "memory", "cpu", "disk", "full"]):
            # Extract CI if mentioned, otherwise provide general guidance
            context = {
                "similar_capacity_incidents": self.vector_retriever.search_incidents(
                    f"capacity {user_query}", top_k=5
                ),
            }
            response = GeneratedResponse(
                content="Please specify the CI ID for detailed capacity analysis.",
            )
            return RAGResponse(
                query=user_query,
                retrieved_context=context,
                generated_response=response,
                response_type="capacity",
            )
        else:
            # General search
            context = {
                "incidents": self.vector_retriever.search_incidents(user_query, top_k=3),
                "resolutions": self.vector_retriever.search_resolutions(user_query, top_k=3),
                "cis": self.vector_retriever.search_cis(user_query, top_k=3),
            }
            response = self.generator.generate_incident_analysis(user_query, context)
            return RAGResponse(
                query=user_query,
                retrieved_context=context,
                generated_response=response,
                response_type="general",
            )
