"""LLM response generation for RAG."""

from typing import Any, Optional
from dataclasses import dataclass

from src.config import get_settings


@dataclass
class GeneratedResponse:
    """Response from LLM generation."""

    content: str
    reasoning: Optional[str] = None
    confidence: Optional[float] = None
    sources_used: list[str] = None

    def __post_init__(self):
        if self.sources_used is None:
            self.sources_used = []


class ResponseGenerator:
    """Generate responses using LLM with retrieved context."""

    def __init__(self):
        self.settings = get_settings()
        self._client = None

    @property
    def client(self):
        """Lazy load LLM client."""
        if self._client is None:
            if self.settings.use_local_llm:
                # For local LLM, we'd use something like Ollama
                # This is a placeholder for the interface
                from langchain_community.llms import Ollama
                self._client = Ollama(
                    base_url=self.settings.local_llm_url,
                    model=self.settings.local_llm_model,
                )
            else:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.settings.openai_api_key)
        return self._client

    def _format_context(self, context: dict[str, Any]) -> str:
        """Format retrieved context for the prompt."""
        sections = []

        # Format similar incidents
        if context.get("similar_incidents"):
            incidents_text = "## Similar Past Incidents\n"
            for inc in context["similar_incidents"]:
                incidents_text += f"- **{inc.metadata.get('incident_number')}**: {inc.metadata.get('title')}\n"
                incidents_text += f"  Severity: {inc.metadata.get('severity')}, Status: {inc.metadata.get('status')}\n"
                if inc.metadata.get('root_cause_summary'):
                    incidents_text += f"  Root Cause: {inc.metadata.get('root_cause_summary')}\n"
                incidents_text += f"  (Similarity: {inc.similarity:.2f})\n\n"
            sections.append(incidents_text)

        # Format relevant resolutions
        if context.get("relevant_resolutions"):
            res_text = "## Relevant Resolutions\n"
            for res in context["relevant_resolutions"]:
                res_text += f"- **From {res.metadata.get('incident_number')}**: {res.metadata.get('resolution_summary')}\n"
                if res.metadata.get('resolution_steps'):
                    res_text += f"  Steps: {res.metadata.get('resolution_steps')[:200]}...\n"
                res_text += f"  (Similarity: {res.similarity:.2f})\n\n"
            sections.append(res_text)

        # Format root cause candidates
        if context.get("root_cause_candidates"):
            rca_text = "## Potential Root Cause Candidates (from dependency graph)\n"
            for candidate in context["root_cause_candidates"]:
                rca_text += f"- **{candidate.get('ci_name')}** ({candidate.get('ci_type')})\n"
                rca_text += f"  Confidence: {candidate.get('confidence', 0):.2f}, Reasoning: {candidate.get('reasoning')}\n\n"
            sections.append(rca_text)

        # Format blast radius
        if context.get("blast_radius"):
            blast_text = "## Blast Radius Analysis\n"
            for blast in context["blast_radius"]:
                blast_text += f"- **{blast.get('source_ci')}**: {blast.get('affected_count')} affected CIs "
                blast_text += f"({blast.get('critical_count')} critical)\n"
                if blast.get('affected_services'):
                    blast_text += f"  Affected services: {', '.join(blast.get('affected_services', []))}\n"
            sections.append(blast_text)

        # Format risk scores
        if context.get("risk_scores"):
            risk_text = "## Risk Assessment\n"
            for risk in context["risk_scores"]:
                if risk:
                    risk_text += f"- **{risk.get('ci_name')}**: Risk Level: {risk.get('risk_level')}, "
                    risk_text += f"Score: {risk.get('risk_score', 0):.1f}/100\n"
            sections.append(risk_text)

        return "\n".join(sections) if sections else "No relevant context found."

    def generate_incident_analysis(
        self,
        incident_description: str,
        context: dict[str, Any],
    ) -> GeneratedResponse:
        """Generate incident root cause analysis."""
        formatted_context = self._format_context(context)

        system_prompt = """You are an expert IT infrastructure analyst specializing in incident management and root cause analysis.
Your task is to analyze the current incident using the provided context from historical data and dependency graphs.

Provide your analysis in the following structure:
1. **Likely Root Cause**: Based on the evidence, what is the most probable root cause?
2. **Supporting Evidence**: What data supports this conclusion?
3. **Recommended Actions**: What immediate steps should be taken?
4. **Risk Assessment**: What is the potential impact if not addressed?
5. **Prevention**: How can similar incidents be prevented?

Be specific and reference the provided context where relevant."""

        user_prompt = f"""## Current Incident
{incident_description}

## Retrieved Context
{formatted_context}

Please provide your incident analysis."""

        if self.settings.use_local_llm:
            # Use LangChain interface for local LLM
            response = self.client.invoke(f"{system_prompt}\n\n{user_prompt}")
            return GeneratedResponse(
                content=response,
                sources_used=[
                    inc.metadata.get("incident_number")
                    for inc in context.get("similar_incidents", [])
                ],
            )
        else:
            # Use OpenAI
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=2000,
            )
            return GeneratedResponse(
                content=response.choices[0].message.content,
                sources_used=[
                    inc.metadata.get("incident_number")
                    for inc in context.get("similar_incidents", [])
                ],
            )

    def generate_change_risk_assessment(
        self,
        change_description: str,
        context: dict[str, Any],
    ) -> GeneratedResponse:
        """Generate change risk assessment."""
        formatted_context = self._format_context(context)

        system_prompt = """You are an expert IT change management advisor specializing in risk assessment for infrastructure changes.
Your task is to assess the risk of the proposed change using the provided context.

Provide your assessment in the following structure:
1. **Overall Risk Level**: LOW / MEDIUM / HIGH / CRITICAL
2. **Risk Factors**: What specific factors contribute to the risk?
3. **Impact Analysis**: What could be affected if the change fails?
4. **Mitigation Recommendations**: How can the risk be reduced?
5. **Go/No-Go Recommendation**: Should this change proceed? Under what conditions?

Be specific and reference the blast radius and historical incident data where relevant."""

        user_prompt = f"""## Proposed Change
{change_description}

## Retrieved Context
{formatted_context}

Please provide your risk assessment."""

        if self.settings.use_local_llm:
            response = self.client.invoke(f"{system_prompt}\n\n{user_prompt}")
            return GeneratedResponse(content=response)
        else:
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=1500,
            )
            return GeneratedResponse(content=response.choices[0].message.content)

    def generate_resolution_recommendation(
        self,
        incident_description: str,
        context: dict[str, Any],
    ) -> GeneratedResponse:
        """Generate recommended resolution steps."""
        formatted_context = self._format_context(context)

        system_prompt = """You are an expert IT support engineer providing resolution guidance for infrastructure incidents.
Based on the incident description and similar past resolutions, provide actionable resolution steps.

Structure your response as:
1. **Immediate Actions**: Steps to take right now to mitigate impact
2. **Investigation Steps**: How to confirm the root cause
3. **Resolution Procedure**: Step-by-step fix instructions
4. **Verification**: How to confirm the issue is resolved
5. **Post-Incident**: Follow-up actions after resolution

Reference the similar resolutions where applicable and adapt them to the current situation."""

        user_prompt = f"""## Current Incident
{incident_description}

## Similar Past Resolutions
{formatted_context}

Please provide your recommended resolution steps."""

        if self.settings.use_local_llm:
            response = self.client.invoke(f"{system_prompt}\n\n{user_prompt}")
            return GeneratedResponse(content=response)
        else:
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=2000,
            )
            return GeneratedResponse(content=response.choices[0].message.content)

    def generate_capacity_analysis(
        self,
        metric_info: str,
        context: dict[str, Any],
    ) -> GeneratedResponse:
        """Generate capacity and saturation analysis."""
        formatted_context = self._format_context(context)

        system_prompt = """You are an expert capacity planning engineer analyzing infrastructure resource utilization.
Based on the metric information and context, provide capacity analysis and recommendations.

Structure your response as:
1. **Current Status**: Assessment of the current resource state
2. **Trend Analysis**: Is utilization increasing, stable, or decreasing?
3. **Risk Assessment**: What is the risk of saturation?
4. **Recommended Actions**: What should be done to address capacity concerns?
5. **Timeline**: When should action be taken?

Be specific about thresholds and provide actionable recommendations."""

        user_prompt = f"""## Metric Information
{metric_info}

## Context
{formatted_context}

Please provide your capacity analysis."""

        if self.settings.use_local_llm:
            response = self.client.invoke(f"{system_prompt}\n\n{user_prompt}")
            return GeneratedResponse(content=response)
        else:
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=1500,
            )
            return GeneratedResponse(content=response.choices[0].message.content)
