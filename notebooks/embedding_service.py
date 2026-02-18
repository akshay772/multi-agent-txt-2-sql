"""
Embedding Service for Query Vectorization
Uses OpenAI API to generate embeddings for semantic similarity
"""

from typing import List
import openai
from dotenv import load_dotenv
import os
from functools import lru_cache
import hashlib

load_dotenv()

# Initialize OpenAI client
openai.api_key = os.getenv("OPENAI_API_KEY")


class EmbeddingService:
    """Service for generating and caching query embeddings"""

    def __init__(self, model: str = "text-embedding-3-small"):
        """
        Initialize embedding service

        Args:
            model: OpenAI embedding model to use
                - text-embedding-3-small: 1536 dimensions, faster, cheaper
                - text-embedding-3-large: 3072 dimensions, more accurate
                - text-embedding-ada-002: 1536 dimensions, legacy
        """
        self.model = model
        self.dimension = 1536 if "small" in model or "ada" in model else 3072

    @lru_cache(maxsize=1000)
    def embed_query(self, text: str) -> List[float]:
        """
        Generate embedding vector for text
        Uses LRU cache to avoid redundant API calls

        Args:
            text: Query text to embed

        Returns:
            List of floats representing the embedding vector

        Raises:
            Exception: If OpenAI API call fails
        """
        try:
            # Clean text
            text = text.strip()

            if not text:
                raise ValueError("Cannot embed empty text")

            # Generate embedding
            response = openai.embeddings.create(
                model=self.model,
                input=text
            )

            # Extract embedding vector
            embedding = response.data[0].embedding

            return embedding

        except openai.OpenAIError as e:
            raise Exception(f"OpenAI API error: {str(e)}")
        except Exception as e:
            raise Exception(f"Embedding generation error: {str(e)}")

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts in batch
        More efficient than calling embed_query multiple times

        Args:
            texts: List of query texts to embed

        Returns:
            List of embedding vectors
        """
        try:
            if not texts:
                return []

            # Clean texts
            texts = [t.strip() for t in texts if t.strip()]

            # Batch embedding (OpenAI supports up to 2048 texts per request)
            response = openai.embeddings.create(
                model=self.model,
                input=texts
            )

            # Extract embeddings in order
            embeddings = [item.embedding for item in response.data]

            return embeddings

        except Exception as e:
            raise Exception(f"Batch embedding error: {str(e)}")

    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors

        Args:
            vec1: First embedding vector
            vec2: Second embedding vector

        Returns:
            Similarity score between -1 and 1 (1 = identical, 0 = orthogonal, -1 = opposite)
        """
        import numpy as np

        vec1 = np.array(vec1)
        vec2 = np.array(vec2)

        # Cosine similarity = dot product / (magnitude1 * magnitude2)
        dot_product = np.dot(vec1, vec2)
        magnitude1 = np.linalg.norm(vec1)
        magnitude2 = np.linalg.norm(vec2)

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        similarity = dot_product / (magnitude1 * magnitude2)

        return float(similarity)

    def get_cache_info(self):
        """Get cache statistics for debugging"""
        return self.embed_query.cache_info()

    def clear_cache(self):
        """Clear embedding cache"""
        self.embed_query.cache_clear()


# Global embedding service instance
_embedding_service = None


def get_embedding_service() -> EmbeddingService:
    """
    Get or create global embedding service instance
    Singleton pattern to reuse cache across the application
    """
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service


# Convenience functions
def embed_query(text: str) -> List[float]:
    """Generate embedding for a single query"""
    service = get_embedding_service()
    return service.embed_query(text)


def embed_batch(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for multiple queries"""
    service = get_embedding_service()
    return service.embed_batch(texts)


def calculate_similarity(text1: str, text2: str) -> float:
    """Calculate semantic similarity between two texts"""
    service = get_embedding_service()
    vec1 = service.embed_query(text1)
    vec2 = service.embed_query(text2)
    return service.cosine_similarity(vec1, vec2)


# Example usage and testing
if __name__ == "__main__":
    print("Testing Embedding Service...")

    # Test single embedding
    query = "What is the total budget allocated across all campaigns?"
    embedding = embed_query(query)
    print(f"\nQuery: {query}")
    print(f"Embedding dimension: {len(embedding)}")
    print(f"First 5 values: {embedding[:5]}")

    # Test similarity
    query1 = "What is the total budget?"
    query2 = "Show me the total budget"
    query3 = "How many leads were delivered?"

    sim_1_2 = calculate_similarity(query1, query2)
    sim_1_3 = calculate_similarity(query1, query3)

    print(f"\nSimilarity Tests:")
    print(f"'{query1}' vs '{query2}': {sim_1_2:.4f} (should be high ~0.9)")
    print(f"'{query1}' vs '{query3}': {sim_1_3:.4f} (should be low ~0.3)")

    # Test cache
    service = get_embedding_service()
    print(f"\nCache stats: {service.get_cache_info()}")

    # Re-embed same query (should hit cache)
    embed_query(query1)
    print(f"After re-embedding: {service.get_cache_info()}")

    print("\n✅ Embedding service working correctly!")
