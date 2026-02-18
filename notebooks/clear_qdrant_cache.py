"""
Clear Qdrant Cache
Deletes all cached queries from Qdrant collection to start fresh
"""

from qdrant_client_service import get_qdrant_service

def clear_cache():
    """Delete all points from the Qdrant collection"""
    try:
        service = get_qdrant_service()

        # Get collection info
        stats = service.get_collection_stats()
        total_queries = stats.get('total_queries', 0)

        print(f"📊 Current cache contains {total_queries} queries")

        if total_queries == 0:
            print("✅ Cache is already empty")
            return

        # Confirm deletion
        print("\n⚠️  This will DELETE ALL cached queries from Qdrant!")
        confirm = input("Type 'yes' to confirm: ")

        if confirm.lower() != 'yes':
            print("❌ Cancelled")
            return

        # Delete collection and recreate
        from qdrant_client import QdrantClient
        import os
        from dotenv import load_dotenv

        load_dotenv()
        QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
        QDRANT_URL = os.getenv("QDRANT_API_URL")
        COLLECTION_NAME = "successful_queries"

        client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)

        # Delete collection
        client.delete_collection(collection_name=COLLECTION_NAME)
        print(f"🗑️  Deleted collection '{COLLECTION_NAME}'")

        # Recreate collection
        service._ensure_collection_exists()
        print(f"✅ Created fresh collection '{COLLECTION_NAME}'")

        # Verify
        new_stats = service.get_collection_stats()
        print(f"📊 Cache now contains {new_stats.get('total_queries', 0)} queries")

    except Exception as e:
        print(f"❌ Error clearing cache: {str(e)}")

if __name__ == "__main__":
    print("="*80)
    print("Qdrant Cache Cleaner")
    print("="*80)
    print()
    clear_cache()
    print()
    print("="*80)
