"""
Qdrant Client Service for Query Caching and Feedback Storage
Manages vector database operations for successful SQL queries
"""

import os
import traceback
import uuid

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from embedding_service import get_embedding_service
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    SearchParams,
    VectorParams,
)


load_dotenv()

# Qdrant configuration
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")  # Fixed from QUADRANT_API_KEY
QDRANT_URL = os.getenv("QDRANT_API_URL")  # Fixed from QUADRANT_API_URL
COLLECTION_NAME = "successful_queries"


class QdrantService:
    """Service for managing query caching in Qdrant vector database"""

    def __init__(self):
        """Initialize Qdrant client and embedding service"""
        if not QDRANT_API_KEY or not QDRANT_URL:
            raise ValueError(
                "QDRANT_API_KEY and QDRANT_API_URL must be set in .env file. "
                "Note: Check for typos (QDRANT not QUADRANT)"
            )

        # Initialize Qdrant client
        self.client = QdrantClient(
            url=QDRANT_URL, api_key=QDRANT_API_KEY, timeout=30
        )

        # Initialize embedding service
        self.embedding_service = get_embedding_service()

        # Ensure collection exists
        self._ensure_collection_exists()

    def _ensure_collection_exists(self):
        """Create collection if it doesn't exist"""
        try:
            # Check if collection exists
            collections = self.client.get_collections().collections
            collection_names = [c.name for c in collections]

            if COLLECTION_NAME not in collection_names:
                print(f"Creating Qdrant collection: {COLLECTION_NAME}")

                # Create collection with OpenAI embedding dimensions
                self.client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(
                        size=self.embedding_service.dimension,  # 1536 for text-embedding-3-small
                        distance=Distance.COSINE,  # Cosine similarity
                    ),
                )

                print(
                    f"✅ Collection '{COLLECTION_NAME}' created successfully"
                )
            else:
                print(f"✅ Collection '{COLLECTION_NAME}' already exists")

        except Exception as e:
            raise Exception(f"Error ensuring collection exists: {str(e)}")

    def store_query(
        self,
        query_id: str,
        user_query: str,
        clarified_query: str,
        router_out: List[str],
        columns_used: List[Dict],
        filters: List[Dict],
        sql_query: str,
        execution_result: List[Dict],
        execution_time_ms: float,
        retry_count: int = 0,
    ) -> bool:
        """
        Store a successful query and its results in Qdrant

        Args:
            query_id: Unique identifier for the query
            user_query: Original user query
            clarified_query: Query after ambiguity resolution
            router_out: List of entities used (campaigns, line_items, leads)
            columns_used: Columns selected for the query
            filters: Filter conditions applied
            sql_query: Final validated SQL query
            execution_result: Query results (list of dicts)
            execution_time_ms: Query execution time
            retry_count: Number of retries needed

        Returns:
            True if stored successfully, False otherwise
        """
        try:
            # Embed the clarified query
            embedding = self.embedding_service.embed_query(clarified_query)

            # Prepare payload
            payload = {
                "query_id": query_id,
                "user_query": user_query,
                "clarified_query": clarified_query,
                "timestamp": datetime.now().isoformat(),
                # Query parameters
                "router_out": router_out,
                "columns_used": columns_used,
                "filters": filters,
                # SQL and results
                "sql_query": sql_query,
                "execution_result": execution_result,
                "result_count": (
                    len(execution_result) if execution_result else 0
                ),
                # Metadata
                "execution_time_ms": execution_time_ms,
                "retry_count": retry_count,
                # Feedback (initially null)
                "feedback": None,
                "feedback_timestamp": None,
            }

            # Store point in Qdrant
            self.client.upsert(
                collection_name=COLLECTION_NAME,
                points=[
                    PointStruct(id=query_id, vector=embedding, payload=payload)
                ],
            )

            print(f"✅ Stored query {query_id} in Qdrant")
            return True

        except Exception as e:
            print(f"❌ Error storing query to Qdrant: {str(e)}")
            return False

    def search_similar(
        self,
        query_text: str,
        router_out: Optional[List[str]] = None,
        top_k: int = 3,
        score_threshold: float = 0.85,
    ) -> List[Tuple[Dict[str, Any], float]]:
        """
        Search for similar queries in Qdrant using hybrid approach

        Args:
            query_text: Query to search for
            router_out: Optional filter by router_out for compatibility check
            top_k: Number of results to return
            score_threshold: Minimum similarity score (0-1)

        Returns:
            List of (payload, score) tuples for matching queries
        """
        try:
            # Embed the query
            query_vector = self.embedding_service.embed_query(query_text)

            # Build filter if router_out is specified
            query_filter = None
            if router_out:
                query_filter = Filter(
                    must=[
                        FieldCondition(
                            key="router_out", match=MatchValue(value=entity)
                        )
                        for entity in router_out
                    ]
                )

            # Search in Qdrant using query_points (v1.7.0+ API)
            search_result = self.client.query_points(
                collection_name=COLLECTION_NAME,
                query=query_vector,
                query_filter=query_filter,
                limit=top_k,
                score_threshold=score_threshold,
            )

            # Extract results from QueryResponse
            results = [(hit.payload, hit.score) for hit in search_result.points]

            if results:
                print(
                    f"🔍 Found {len(results)} similar queries (score ≥ {score_threshold})"
                )
                for payload, score in results:
                    print(
                        f"  - Score: {score:.4f} | Query: {payload['clarified_query'][:60]}..."
                    )

            return results

        except Exception as e:
            print(f"❌ Error searching Qdrant: {str(e)}")
            print(traceback.format_exc())
            return []

    def update_feedback(
        self,
        query_id: str,
        feedback: str,
        feedback_timestamp: Optional[datetime] = None,
    ) -> bool:
        """
        Update feedback for a stored query

        Args:
            query_id: UUID of the query to update
            feedback: "thumbs_up" or "thumbs_down"
            feedback_timestamp: When feedback was given (defaults to now)

        Returns:
            True if updated successfully, False otherwise
        """
        try:
            if feedback not in ["thumbs_up", "thumbs_down"]:
                raise ValueError(
                    f"Invalid feedback: {feedback}. Must be 'thumbs_up' or 'thumbs_down'"
                )

            if feedback_timestamp is None:
                feedback_timestamp = datetime.now()

            # Update payload
            self.client.set_payload(
                collection_name=COLLECTION_NAME,
                payload={
                    "feedback": feedback,
                    "feedback_timestamp": feedback_timestamp.isoformat(),
                },
                points=[query_id],
            )

            print(f"✅ Updated feedback for query {query_id}: {feedback}")
            return True

        except Exception as e:
            print(f"❌ Error updating feedback: {str(e)}")
            return False

    def get_query_by_id(self, query_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a query by its ID

        Args:
            query_id: UUID of the query

        Returns:
            Query payload if found, None otherwise
        """
        try:
            result = self.client.retrieve(
                collection_name=COLLECTION_NAME, ids=[query_id]
            )

            if result:
                return result[0].payload
            return None

        except Exception as e:
            print(f"❌ Error retrieving query: {str(e)}")
            return None

    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the collection"""
        try:
            collection_info = self.client.get_collection(
                collection_name=COLLECTION_NAME
            )

            return {
                "total_queries": collection_info.points_count,
                "status": collection_info.status,
            }

        except Exception as e:
            print(f"❌ Error getting collection stats: {str(e)}")
            return {}

    def get_feedback_stats(self) -> Dict[str, int]:
        """Get feedback statistics"""
        try:
            # Scroll through all points to count feedback
            thumbs_up = 0
            thumbs_down = 0
            no_feedback = 0

            offset = None
            while True:
                result, offset = self.client.scroll(
                    collection_name=COLLECTION_NAME,
                    limit=100,
                    offset=offset,
                    with_payload=True,
                )

                for point in result:
                    feedback = point.payload.get("feedback")
                    if feedback == "thumbs_up":
                        thumbs_up += 1
                    elif feedback == "thumbs_down":
                        thumbs_down += 1
                    else:
                        no_feedback += 1

                if offset is None:
                    break

            return {
                "thumbs_up": thumbs_up,
                "thumbs_down": thumbs_down,
                "no_feedback": no_feedback,
                "total": thumbs_up + thumbs_down + no_feedback,
            }

        except Exception as e:
            print(f"❌ Error getting feedback stats: {str(e)}")
            return {}


# Global Qdrant service instance
_qdrant_service = None


def get_qdrant_service() -> QdrantService:
    """
    Get or create global Qdrant service instance
    Singleton pattern to reuse connection across the application
    """
    global _qdrant_service
    if _qdrant_service is None:
        _qdrant_service = QdrantService()
    return _qdrant_service


# Convenience functions
def store_query(
    query_id: str,
    user_query: str,
    clarified_query: str,
    router_out: List[str],
    columns_used: List[Dict],
    filters: List[Dict],
    sql_query: str,
    execution_result: List[Dict],
    execution_time_ms: float,
    retry_count: int = 0,
) -> bool:
    """Store a successful query"""
    service = get_qdrant_service()
    return service.store_query(
        query_id,
        user_query,
        clarified_query,
        router_out,
        columns_used,
        filters,
        sql_query,
        execution_result,
        execution_time_ms,
        retry_count,
    )


def search_similar(
    query_text: str,
    router_out: Optional[List[str]] = None,
    top_k: int = 3,
    score_threshold: float = 0.85,
) -> List[Tuple[Dict[str, Any], float]]:
    """Search for similar queries"""
    service = get_qdrant_service()
    return service.search_similar(
        query_text, router_out, top_k, score_threshold
    )


def update_feedback(query_id: str, feedback: str) -> bool:
    """Update feedback for a query"""
    service = get_qdrant_service()
    return service.update_feedback(query_id, feedback)


# Example usage and testing
if __name__ == "__main__":
    print("Testing Qdrant Service...")

    try:
        # Initialize service
        service = get_qdrant_service()

        # Test storing a query
        test_query_id = str(uuid.uuid4())
        success = service.store_query(
            query_id=test_query_id,
            user_query="What is the total budget?",
            clarified_query="What is the total budget allocated across all campaigns?",
            router_out=["campaigns"],
            columns_used=[
                {"table": "dz_cs_campaigns", "column": "total_budget"}
            ],
            filters=[],
            sql_query="SELECT SUM(total_budget) FROM dz_cs_campaigns",
            execution_result=[{"sum": 1000000}],
            execution_time_ms=123.45,
            retry_count=0,
        )

        if success:
            print(f"\n✅ Test query stored: {test_query_id}")

            # Test searching for similar queries
            similar = service.search_similar(
                query_text="Show me the total budget",
                router_out=["campaigns"],
                top_k=1,
                score_threshold=0.7,
            )

            if similar:
                print(
                    f"\n✅ Found similar query with score: {similar[0][1]:.4f}"
                )

            # Test updating feedback
            feedback_success = service.update_feedback(
                test_query_id, "thumbs_up"
            )
            if feedback_success:
                print(f"\n✅ Feedback updated successfully")

            # Get collection stats
            stats = service.get_collection_stats()
            print(f"\n📊 Collection stats: {stats}")

            # Get feedback stats
            feedback_stats = service.get_feedback_stats()
            print(f"📊 Feedback stats: {feedback_stats}")

    except Exception as e:
        print(f"\n❌ Test failed: {str(e)}")
        print("\nMake sure:")
        print("1. QDRANT_API_KEY is set in .env (not QUADRANT_API_KEY)")
        print("2. QDRANT_API_URL is set in .env (not QUADRANT_API_URL)")
        print("3. Qdrant cloud instance is accessible")
