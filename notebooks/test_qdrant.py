"""
Unit Tests for Qdrant Integration
Tests embedding service, Qdrant client, and similarity checking
"""

import unittest
import uuid
from datetime import datetime
from typing import List, Dict
import sys
import os

# Add notebooks directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from embedding_service import get_embedding_service, calculate_similarity
from qdrant_client_service import get_qdrant_service


class TestEmbeddingService(unittest.TestCase):
    """Test cases for embedding service"""

    def setUp(self):
        """Set up test fixtures"""
        self.service = get_embedding_service()

    def test_embed_single_query(self):
        """Test embedding a single query"""
        query = "What is the total budget for all campaigns?"
        embedding = self.service.embed_query(query)

        # Check embedding dimensions
        self.assertEqual(len(embedding), 1536, "Embedding should have 1536 dimensions")
        self.assertIsInstance(embedding, list, "Embedding should be a list")
        self.assertIsInstance(embedding[0], float, "Embedding values should be floats")

    def test_embed_empty_query(self):
        """Test that empty query raises error"""
        with self.assertRaises(Exception):
            self.service.embed_query("")

    def test_cosine_similarity(self):
        """Test cosine similarity calculation"""
        query1 = "What is the total budget?"
        query2 = "Show me the total budget"
        query3 = "How many leads were delivered?"

        vec1 = self.service.embed_query(query1)
        vec2 = self.service.embed_query(query2)
        vec3 = self.service.embed_query(query3)

        # Similar queries should have high similarity
        sim_1_2 = self.service.cosine_similarity(vec1, vec2)
        self.assertGreater(sim_1_2, 0.85, f"Similar queries should have similarity > 0.85, got {sim_1_2}")

        # Different queries should have lower similarity
        sim_1_3 = self.service.cosine_similarity(vec1, vec3)
        self.assertLess(sim_1_3, 0.7, f"Different queries should have similarity < 0.7, got {sim_1_3}")

    def test_embedding_cache(self):
        """Test that embedding cache works"""
        query = "Test query for caching"

        # Clear cache first
        self.service.clear_cache()

        # First call should miss cache
        cache_info_before = self.service.get_cache_info()
        self.service.embed_query(query)
        cache_info_after_first = self.service.get_cache_info()

        self.assertEqual(cache_info_after_first.misses, cache_info_before.misses + 1)

        # Second call should hit cache
        self.service.embed_query(query)
        cache_info_after_second = self.service.get_cache_info()

        self.assertEqual(cache_info_after_second.hits, cache_info_after_first.hits + 1)

    def test_batch_embedding(self):
        """Test batch embedding functionality"""
        queries = [
            "What is the total budget?",
            "How many campaigns are active?",
            "Show me lead statistics"
        ]

        embeddings = self.service.embed_batch(queries)

        self.assertEqual(len(embeddings), 3, "Should return 3 embeddings")
        for embedding in embeddings:
            self.assertEqual(len(embedding), 1536, "Each embedding should have 1536 dimensions")


class TestQdrantService(unittest.TestCase):
    """Test cases for Qdrant service"""

    def setUp(self):
        """Set up test fixtures"""
        self.service = get_qdrant_service()
        self.test_query_ids = []

    def tearDown(self):
        """Clean up test data"""
        # Note: In production, you may want to delete test points
        pass

    def test_store_query(self):
        """Test storing a query to Qdrant"""
        query_id = str(uuid.uuid4())
        self.test_query_ids.append(query_id)

        success = self.service.store_query(
            query_id=query_id,
            user_query="What is the total budget?",
            clarified_query="What is the total budget allocated across all campaigns?",
            router_out=["campaigns"],
            columns_used=[{"table": "dz_cs_campaigns", "column": "total_budget"}],
            filters=[],
            sql_query="SELECT SUM(total_budget) FROM dz_cs_campaigns",
            execution_result=[{"sum": 1000000}],
            execution_time_ms=123.45,
            retry_count=0
        )

        self.assertTrue(success, "Query should be stored successfully")

    def test_search_similar(self):
        """Test searching for similar queries"""
        # First, store a test query
        query_id = str(uuid.uuid4())
        self.test_query_ids.append(query_id)

        self.service.store_query(
            query_id=query_id,
            user_query="What is the total budget?",
            clarified_query="What is the total budget allocated across all campaigns?",
            router_out=["campaigns"],
            columns_used=[{"table": "dz_cs_campaigns", "column": "total_budget"}],
            filters=[],
            sql_query="SELECT SUM(total_budget) FROM dz_cs_campaigns",
            execution_result=[{"sum": 1000000}],
            execution_time_ms=123.45,
            retry_count=0
        )

        # Search for similar query
        results = self.service.search_similar(
            query_text="Show me the total budget",
            router_out=None,
            top_k=3,
            score_threshold=0.70
        )

        # Should find at least one similar query
        self.assertGreater(len(results), 0, "Should find at least one similar query")

        # Check result structure
        payload, score = results[0]
        self.assertIn('query_id', payload)
        self.assertIn('sql_query', payload)
        self.assertGreater(score, 0.70, f"Score should be > 0.70, got {score}")

    def test_search_with_entity_filter(self):
        """Test searching with entity compatibility"""
        # Store queries with different entities
        campaign_query_id = str(uuid.uuid4())
        self.test_query_ids.append(campaign_query_id)

        self.service.store_query(
            query_id=campaign_query_id,
            user_query="Campaign budget query",
            clarified_query="What is the total campaign budget?",
            router_out=["campaigns"],
            columns_used=[{"table": "dz_cs_campaigns", "column": "total_budget"}],
            filters=[],
            sql_query="SELECT SUM(total_budget) FROM dz_cs_campaigns",
            execution_result=[{"sum": 1000000}],
            execution_time_ms=100.0,
            retry_count=0
        )

        # Search with matching entity filter
        results_matching = self.service.search_similar(
            query_text="What is the total budget?",
            router_out=["campaigns"],
            top_k=3,
            score_threshold=0.70
        )

        # Should find the query
        self.assertGreater(len(results_matching), 0, "Should find query with matching entity")

    def test_update_feedback(self):
        """Test updating feedback for a stored query"""
        query_id = str(uuid.uuid4())
        self.test_query_ids.append(query_id)

        # Store query first
        self.service.store_query(
            query_id=query_id,
            user_query="Test query",
            clarified_query="Test clarified query",
            router_out=["campaigns"],
            columns_used=[],
            filters=[],
            sql_query="SELECT * FROM test",
            execution_result=[],
            execution_time_ms=100.0,
            retry_count=0
        )

        # Update feedback
        success = self.service.update_feedback(query_id, "thumbs_up")
        self.assertTrue(success, "Feedback should be updated successfully")

        # Verify feedback was stored
        retrieved = self.service.get_query_by_id(query_id)
        self.assertIsNotNone(retrieved, "Should retrieve stored query")
        self.assertEqual(retrieved['feedback'], "thumbs_up", "Feedback should be thumbs_up")

    def test_invalid_feedback(self):
        """Test that invalid feedback raises error"""
        query_id = str(uuid.uuid4())

        with self.assertRaises(ValueError):
            self.service.update_feedback(query_id, "invalid_feedback")

    def test_get_collection_stats(self):
        """Test getting collection statistics"""
        stats = self.service.get_collection_stats()

        self.assertIn('total_queries', stats)
        self.assertIsInstance(stats['total_queries'], int)

    def test_get_feedback_stats(self):
        """Test getting feedback statistics"""
        stats = self.service.get_feedback_stats()

        self.assertIn('thumbs_up', stats)
        self.assertIn('thumbs_down', stats)
        self.assertIn('no_feedback', stats)
        self.assertIn('total', stats)


class TestIntegration(unittest.TestCase):
    """Integration tests for the complete caching flow"""

    def setUp(self):
        """Set up test fixtures"""
        self.embedding_service = get_embedding_service()
        self.qdrant_service = get_qdrant_service()
        self.test_query_ids = []

    def test_end_to_end_caching(self):
        """Test complete caching workflow"""
        # 1. Store a successful query
        query_id = str(uuid.uuid4())
        self.test_query_ids.append(query_id)

        original_query = "What is the total budget for all campaigns?"

        success = self.qdrant_service.store_query(
            query_id=query_id,
            user_query=original_query,
            clarified_query=original_query,
            router_out=["campaigns"],
            columns_used=[{"table": "dz_cs_campaigns", "column": "total_budget"}],
            filters=[],
            sql_query="SELECT SUM(total_budget) FROM dz_cs_campaigns",
            execution_result=[{"sum": 5000000}],
            execution_time_ms=150.0,
            retry_count=0
        )

        self.assertTrue(success, "Query should be stored successfully")

        # 2. Search for similar query
        similar_query = "Show me the total budget across all campaigns"
        results = self.qdrant_service.search_similar(
            query_text=similar_query,
            router_out=["campaigns"],
            top_k=1,
            score_threshold=0.80
        )

        # Should find the cached query
        self.assertGreater(len(results), 0, "Should find cached query")

        payload, score = results[0]
        self.assertEqual(payload['query_id'], query_id, "Should return the correct query_id")
        self.assertEqual(payload['sql_query'], "SELECT SUM(total_budget) FROM dz_cs_campaigns")
        self.assertEqual(payload['execution_result'], [{"sum": 5000000}])
        self.assertGreater(score, 0.80, f"Similarity score should be > 0.80, got {score}")

        # 3. Update feedback
        feedback_success = self.qdrant_service.update_feedback(query_id, "thumbs_up")
        self.assertTrue(feedback_success, "Feedback should be updated")

        # 4. Verify feedback
        retrieved = self.qdrant_service.get_query_by_id(query_id)
        self.assertEqual(retrieved['feedback'], "thumbs_up")

    def test_hybrid_matching(self):
        """Test hybrid matching with entity compatibility"""
        # Store queries with different entities
        campaign_id = str(uuid.uuid4())
        lead_id = str(uuid.uuid4())

        self.qdrant_service.store_query(
            query_id=campaign_id,
            user_query="Total campaign budget",
            clarified_query="What is the total campaign budget?",
            router_out=["campaigns"],
            columns_used=[],
            filters=[],
            sql_query="SELECT SUM(total_budget) FROM dz_cs_campaigns",
            execution_result=[],
            execution_time_ms=100.0,
            retry_count=0
        )

        self.qdrant_service.store_query(
            query_id=lead_id,
            user_query="Total lead budget",
            clarified_query="What is the total lead budget?",
            router_out=["leads"],
            columns_used=[],
            filters=[],
            sql_query="SELECT SUM(budget) FROM dz_cs_lead_line_item_status",
            execution_result=[],
            execution_time_ms=100.0,
            retry_count=0
        )

        # Search with campaigns filter
        campaign_results = self.qdrant_service.search_similar(
            query_text="Show me the budget",
            router_out=["campaigns"],
            top_k=5,
            score_threshold=0.70
        )

        # Should find campaign query
        campaign_ids = [r[0]['query_id'] for r in campaign_results]
        self.assertIn(campaign_id, campaign_ids, "Should find campaign query with entity filter")


def run_tests():
    """Run all tests"""
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Add test cases
    suite.addTests(loader.loadTestsFromTestCase(TestEmbeddingService))
    suite.addTests(loader.loadTestsFromTestCase(TestQdrantService))
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))

    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == "__main__":
    print("=" * 80)
    print("Running Qdrant Integration Tests")
    print("=" * 80)
    print()

    success = run_tests()

    print()
    print("=" * 80)
    if success:
        print("✅ All tests passed!")
    else:
        print("❌ Some tests failed. Please review the output above.")
    print("=" * 80)