"""
Example Usage of Production API Methods
Shows how to integrate with FastAPI, Flask, or any REST framework
"""

import sys
sys.path.insert(0, '.')

from graph_wrapper import execute_query_api, submit_clarification_api, submit_feedback_api
import json


def print_response(title: str, response: dict):
    """Pretty print API response"""
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")
    print(json.dumps(response, indent=2))
    print()


# ============================================================================
# Example 1: Simple Query (Success)
# ============================================================================

def example_simple_query():
    """Example: Successful query execution"""
    print("\n" + "="*70)
    print("EXAMPLE 1: Simple Query")
    print("="*70)

    response = execute_query_api("What is the total budget?")

    if response["status"] == "success":
        print(f"✅ SUCCESS")
        print(f"   Query ID: {response['query_id']}")
        print(f"   SQL: {response['sql'][:100]}...")
        print(f"   Result Count: {response['metadata']['result_count']}")
        print(f"   From Cache: {response['metadata']['from_cache']}")
        print(f"   Execution Time: {response['metadata']['execution_time_ms']:.2f}ms")
        print(f"\n   First Row: {response['data'][0] if response['data'] else 'No data'}")
    else:
        print(f"❌ ERROR: {response['error']}")

    return response


# ============================================================================
# Example 2: Query with Session Tracking
# ============================================================================

def example_with_session():
    """Example: Query with session/conversation tracking"""
    print("\n" + "="*70)
    print("EXAMPLE 2: Query with Session Tracking")
    print("="*70)

    # Simulate user session
    user_session_id = "user-abc-123"

    # First query in conversation
    response1 = execute_query_api(
        query="Show me all campaigns",
        thread_id=user_session_id
    )

    print(f"Query 1 - Thread ID: {response1['metadata']['thread_id']}")

    # Second query in same conversation (uses same thread_id)
    response2 = execute_query_api(
        query="Filter by status Active",
        thread_id=user_session_id
    )

    print(f"Query 2 - Thread ID: {response2['metadata']['thread_id']}")
    print(f"Same session: {response1['metadata']['thread_id'] == response2['metadata']['thread_id']}")

    return response1, response2


# ============================================================================
# Example 3: Ambiguous Query (Needs Clarification)
# ============================================================================

def example_ambiguous_query():
    """Example: Handle ambiguous query that needs clarification"""
    print("\n" + "="*70)
    print("EXAMPLE 3: Ambiguous Query (Needs Clarification)")
    print("="*70)

    response = execute_query_api("Show me performance")

    if response["status"] == "needs_clarification":
        print(f"⚠️  CLARIFICATION NEEDED")
        print(f"   Reason: {response['reason']}")
        print(f"   Type: {response['ambiguity_type']}")
        print(f"\n   Clarification Options:")

        for option in response["clarification_options"]:
            print(f"      [{option['option_id']}] {option['kpi_name']}")
            print(f"          Query: {option['reformulated_query']}")
            print(f"          Score: {option['similarity_score']}")
            print()

        # Simulate user selecting option 0
        print(f"   User selects option 0...")

        clarified_response = submit_clarification_api(
            original_query=response["query"],
            ambiguity_result=response,
            selected_option_id=0,
            thread_id=response["metadata"]["thread_id"]
        )

        if clarified_response["status"] == "success":
            print(f"   ✅ Clarified query executed successfully")
            print(f"   SQL: {clarified_response['sql'][:100]}...")
        else:
            print(f"   ❌ Error: {clarified_response['error']}")

        return response, clarified_response

    else:
        print(f"Query was clear, no clarification needed")
        return response, None


# ============================================================================
# Example 4: Submit Feedback
# ============================================================================

def example_feedback():
    """Example: Submit user feedback"""
    print("\n" + "="*70)
    print("EXAMPLE 4: Submit Feedback")
    print("="*70)

    # Execute a query
    query_response = execute_query_api("How many leads were delivered?")

    if query_response["status"] == "success":
        query_id = query_response["query_id"]

        # User gives thumbs up
        feedback_response = submit_feedback_api(
            query_id=query_id,
            feedback="thumbs_up"
        )

        print(f"Query ID: {query_id}")
        print(f"Feedback Status: {feedback_response['status']}")
        print(f"Message: {feedback_response['message']}")

        return query_response, feedback_response

    return query_response, None


# ============================================================================
# Example 5: Error Handling
# ============================================================================

def example_error_handling():
    """Example: Handle various error scenarios"""
    print("\n" + "="*70)
    print("EXAMPLE 5: Error Handling")
    print("="*70)

    # Invalid SQL scenario (will be caught during execution)
    response = execute_query_api("Show me data from non_existent_table")

    if response["status"] == "error":
        print(f"❌ ERROR")
        print(f"   Type: {response['error_type']}")
        print(f"   Message: {response['error']}")
        print(f"   Query ID: {response['query_id']}")
    else:
        print(f"✅ Query succeeded (unexpected)")

    return response


# ============================================================================
# Example 6: Cache Hit
# ============================================================================

def example_cache_hit():
    """Example: Demonstrate cache hit on second query"""
    print("\n" + "="*70)
    print("EXAMPLE 6: Cache Hit")
    print("="*70)

    # First query - cache miss
    response1 = execute_query_api("What is the total budget?")
    print(f"Query 1:")
    print(f"   From Cache: {response1['metadata']['from_cache']}")
    print(f"   Execution Time: {response1['metadata']['execution_time_ms']:.2f}ms")

    # Similar query - should hit cache
    response2 = execute_query_api("Tell me the total budget?")
    print(f"\nQuery 2 (similar):")
    print(f"   From Cache: {response2['metadata']['from_cache']}")
    print(f"   Cache Score: {response2['metadata']['cache_score']:.4f}")
    print(f"   Execution Time: {response2['metadata']['execution_time_ms']:.2f}ms")

    return response1, response2


# ============================================================================
# Run All Examples
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*70)
    print("  Production API Methods - Usage Examples")
    print("="*70)

    # Run examples
    try:
        example_simple_query()
    except Exception as e:
        print(f"Example 1 failed: {e}")

    try:
        example_with_session()
    except Exception as e:
        print(f"Example 2 failed: {e}")

    try:
        example_ambiguous_query()
    except Exception as e:
        print(f"Example 3 failed: {e}")

    try:
        example_feedback()
    except Exception as e:
        print(f"Example 4 failed: {e}")

    try:
        example_error_handling()
    except Exception as e:
        print(f"Example 5 failed: {e}")

    try:
        example_cache_hit()
    except Exception as e:
        print(f"Example 6 failed: {e}")

    print("\n" + "="*70)
    print("  All examples completed")
    print("="*70)
