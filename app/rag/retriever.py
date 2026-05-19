from __future__ import annotations

from pathlib import Path

from app.models.voc import EvidenceChunk, ExtractedClaim


class HybridRetriever:
    """Demo BM25-like retriever with a Chroma/FAISS-ready boundary."""

    def __init__(self, knowledge_base_path: Path) -> None:
        self.knowledge_base_path = knowledge_base_path

    async def retrieve(self, claim: ExtractedClaim, limit: int = 4) -> list[EvidenceChunk]:
        documents = self._load_documents()
        query_terms = set(claim.claim_keywords + claim.core_claim.lower().split())
        scored: list[EvidenceChunk] = []

        for source, title, content in documents:
            content_lower = content.lower()
            score = sum(1 for term in query_terms if term and term.lower() in content_lower)
            if claim.vehicle_model and claim.vehicle_model.lower() in content_lower:
                score += 2
            if score > 0:
                scored.append(EvidenceChunk(source=source, title=title, content=content, score=float(score)))

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:limit] or [
            EvidenceChunk(
                source="demo-fallback",
                title="No Direct Match",
                content="知识库未命中直接证据，建议人工复核并补充官方材料。",
                score=0.0,
            )
        ]

    def _load_documents(self) -> list[tuple[str, str, str]]:
        documents: list[tuple[str, str, str]] = []
        for path in sorted(self.knowledge_base_path.glob("*.md")):
            content = path.read_text(encoding="utf-8")
            title = content.splitlines()[0].lstrip("# ") if content.splitlines() else path.stem
            documents.append((str(path), title, content))
        return documents
