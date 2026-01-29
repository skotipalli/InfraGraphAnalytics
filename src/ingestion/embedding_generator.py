"""Generate embeddings for RAG using pgvector."""

from typing import Optional
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config import get_settings
from src.database import get_session
from src.models import (
    ConfigurationItem,
    Incident,
    Resolution,
)


class EmbeddingGenerator:
    """Generate and store embeddings for RAG search."""

    def __init__(self):
        self.settings = get_settings()
        self._embedding_client = None

    @property
    def embedding_client(self):
        """Lazy load embedding client."""
        if self._embedding_client is None:
            if self.settings.use_local_llm:
                from sentence_transformers import SentenceTransformer
                self._embedding_client = SentenceTransformer('all-MiniLM-L6-v2')
            else:
                from openai import OpenAI
                self._embedding_client = OpenAI(api_key=self.settings.openai_api_key)
        return self._embedding_client

    def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        if self.settings.use_local_llm:
            # Use sentence-transformers for local embedding
            embedding = self.embedding_client.encode(text)
            return embedding.tolist()
        else:
            # Use OpenAI embeddings
            response = self.embedding_client.embeddings.create(
                model=self.settings.embedding_model,
                input=text,
            )
            return response.data[0].embedding

    def generate_batch_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a batch of texts."""
        if self.settings.use_local_llm:
            embeddings = self.embedding_client.encode(texts)
            return [e.tolist() for e in embeddings]
        else:
            response = self.embedding_client.embeddings.create(
                model=self.settings.embedding_model,
                input=texts,
            )
            return [d.embedding for d in response.data]

    def create_incident_embedding_text(self, incident: Incident) -> str:
        """Create text representation of incident for embedding."""
        parts = [
            f"Incident: {incident.title}",
            f"Severity: {incident.severity}",
        ]
        if incident.description:
            parts.append(f"Description: {incident.description}")
        if incident.root_cause_summary:
            parts.append(f"Root Cause: {incident.root_cause_summary}")
        return "\n".join(parts)

    def create_resolution_embedding_text(self, resolution: Resolution) -> str:
        """Create text representation of resolution for embedding."""
        parts = [
            f"Resolution: {resolution.resolution_summary}",
        ]
        if resolution.resolution_steps:
            parts.append(f"Steps: {resolution.resolution_steps}")
        if resolution.root_cause_category:
            parts.append(f"Category: {resolution.root_cause_category}")
        if resolution.preventive_actions:
            parts.append(f"Prevention: {resolution.preventive_actions}")
        return "\n".join(parts)

    def create_ci_embedding_text(self, ci: ConfigurationItem) -> str:
        """Create text representation of CI for embedding."""
        parts = [
            f"Configuration Item: {ci.name}",
            f"Type: {ci.ci_type}",
            f"Criticality: {ci.criticality}",
        ]
        if ci.description:
            parts.append(f"Description: {ci.description}")
        if ci.team:
            parts.append(f"Team: {ci.team}")
        if ci.environment:
            parts.append(f"Environment: {ci.environment}")
        return "\n".join(parts)

    def embed_incidents(self, session: Session) -> int:
        """Generate and store embeddings for all incidents."""
        incidents = session.query(Incident).all()
        count = 0

        for incident in incidents:
            content = self.create_incident_embedding_text(incident)
            embedding = self.generate_embedding(content)

            # Insert or update embedding
            query = text("""
                INSERT INTO incident_embeddings (id, incident_id, content, embedding, created_at)
                VALUES (:id, :incident_id, :content, :embedding, NOW())
                ON CONFLICT (incident_id)
                DO UPDATE SET content = :content, embedding = :embedding, created_at = NOW()
            """)

            session.execute(query, {
                "id": str(uuid.uuid4()),
                "incident_id": str(incident.id),
                "content": content,
                "embedding": embedding,
            })
            count += 1

        session.commit()
        return count

    def embed_resolutions(self, session: Session) -> int:
        """Generate and store embeddings for all resolutions."""
        resolutions = session.query(Resolution).all()
        count = 0

        for resolution in resolutions:
            content = self.create_resolution_embedding_text(resolution)
            embedding = self.generate_embedding(content)

            query = text("""
                INSERT INTO resolution_embeddings (id, resolution_id, content, embedding, created_at)
                VALUES (:id, :resolution_id, :content, :embedding, NOW())
                ON CONFLICT (resolution_id)
                DO UPDATE SET content = :content, embedding = :embedding, created_at = NOW()
            """)

            session.execute(query, {
                "id": str(uuid.uuid4()),
                "resolution_id": str(resolution.id),
                "content": content,
                "embedding": embedding,
            })
            count += 1

        session.commit()
        return count

    def embed_configuration_items(self, session: Session) -> int:
        """Generate and store embeddings for all CIs."""
        cis = session.query(ConfigurationItem).all()
        count = 0

        for ci in cis:
            content = self.create_ci_embedding_text(ci)
            embedding = self.generate_embedding(content)

            query = text("""
                INSERT INTO ci_embeddings (id, ci_id, content, embedding, created_at)
                VALUES (:id, :ci_id, :content, :embedding, NOW())
                ON CONFLICT (ci_id)
                DO UPDATE SET content = :content, embedding = :embedding, created_at = NOW()
            """)

            session.execute(query, {
                "id": str(uuid.uuid4()),
                "ci_id": str(ci.id),
                "content": content,
                "embedding": embedding,
            })
            count += 1

        session.commit()
        return count

    def embed_all(self) -> dict[str, int]:
        """Generate embeddings for all embeddable content."""
        with get_session() as session:
            counts = {
                "incidents": self.embed_incidents(session),
                "resolutions": self.embed_resolutions(session),
                "configuration_items": self.embed_configuration_items(session),
            }
        return counts
