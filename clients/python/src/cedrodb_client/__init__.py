"""Optional RAG integration layer; CedroDB remains the storage engine."""

from .client import Citation, EmbeddingFunction, RagClient, RagContext, split_text

from .knowledge import KnowledgeBase

__version__ = "0.2.0"
__all__ = ["Citation", "EmbeddingFunction", "KnowledgeBase", "RagClient", "RagContext", "split_text"]
