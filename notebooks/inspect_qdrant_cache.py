"""
Inspect Qdrant Cache
View what queries are stored in the cache to debug mismatches
"""

from qdrant_client_service import get_qdrant_service
from qdrant_client import QdrantClient
import os
from dotenv import load_dotenv

load_dotenv()

def inspect_cache():
    """Inspect all cached queries"""
    try:
        service = get_qdrant_service()

        # Get collection stats
        stats = service.get_collection_stats()
        print(f"📊 Collection Stats:")
        print(f"   Total queries: {stats.get('total_queries', 0)}")
        print(f"   Vectors count: {stats.get('vectors_count', 0)}")
        print()

        # Scroll through all points
        QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
        QDRANT_URL = os.getenv("QDRANT_API_URL")
        COLLECTION_NAME = "successful_queries"

        client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)

        print("📋 Cached Queries:")
        print("="*80)

        offset = None
        query_count = 0

        while True:
            result, offset = client.scroll(
                collection_name=COLLECTION_NAME,
                limit=10,
                offset=offset,
                with_payload=True,
                with_vectors=False
            )

            for point in result:
                query_count += 1
                payload = point.payload

                print(f"\n#{query_count}")
                print(f"Query ID: {payload.get('query_id', 'N/A')}")
                print(f"User Query: {payload.get('user_query', 'N/A')}")
                print(f"Clarified Query: {payload.get('clarified_query', 'N/A')}")
                print(f"Entities: {payload.get('router_out', [])}")
                print(f"SQL (first 100 chars): {payload.get('sql_query', 'N/A')[:100]}...")
                print(f"Result Count: {payload.get('result_count', 0)}")
                print(f"Feedback: {payload.get('feedback', 'None')}")
                print(f"Timestamp: {payload.get('timestamp', 'N/A')}")
                print("-"*80)

            if offset is None:
                break

        print()
        print(f"Total queries inspected: {query_count}")
        print("="*80)

        # Get feedback stats
        feedback_stats = service.get_feedback_stats()
        print(f"\n📊 Feedback Stats:")
        print(f"   👍 Thumbs up: {feedback_stats.get('thumbs_up', 0)}")
        print(f"   👎 Thumbs down: {feedback_stats.get('thumbs_down', 0)}")
        print(f"   ⚪ No feedback: {feedback_stats.get('no_feedback', 0)}")

    except Exception as e:
        print(f"❌ Error inspecting cache: {str(e)}")

if __name__ == "__main__":
    print("="*80)
    print("Qdrant Cache Inspector")
    print("="*80)
    print()
    inspect_cache()
    print()
