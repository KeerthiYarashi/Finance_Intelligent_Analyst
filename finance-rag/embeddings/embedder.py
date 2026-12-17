import os
from typing import List
from fastembed import TextEmbedding

class Embedder:
    """
    Wrapper for text embeddings using fastembed.
    Chosen model: BAAI/bge-small-en-v1.5
    Dimension: 384
    """
    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5"):
        self.model_name = model_name
        self.embedding_model = TextEmbedding(self.model_name)
        self.dimension = 384  # explicitly known for bge-small-en-v1.5

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """
        Embeds a batch of texts.
        Returns a list of embedding vectors (list of floats).
        """
        if not texts:
            return []
            
        # fastembed returns an iterable of numpy arrays
        embeddings = self.embedding_model.embed(texts)
        return [emb.tolist() for emb in embeddings]
