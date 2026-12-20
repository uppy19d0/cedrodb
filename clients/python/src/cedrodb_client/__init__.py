"""Optional RAG integration layer; CedroDB remains the storage engine."""

from .client import Citation, EmbeddingFunction, RagClient, RagContext, split_text

__version__ = "0.1.0"
__all__ = ["Citation", "EmbeddingFunction", "RagClient", "RagContext", "split_text"]
