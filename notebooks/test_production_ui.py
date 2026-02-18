"""
Test script for Production UI Integration
Demonstrates how the ambiguity resolution UI format works
"""

import json
from ambiguity_resolver import check_and_resolve_ambiguity
from ui_formatter import format_ambiguity_for_ui, parse_ui_response

def test_ambiguity_detection():
    """Test ambiguity detection and UI formatting"""
    print("="*80)
    print("TEST 1: AMBIGUITY DETECTION & UI FORMATTING")
    print("="*80)

    test_queries = [
        "Show me performance",
        "What's the rate?",
        "How are we doing?",
        "How many leads have been delivered?"  # Clear query
    ]

    for i, query in enumerate(test_queries, 1):
        print(f"\nQuery {i}: \"{query}\"")
        print("-"*80)

        # Check ambiguity
        result = check_and_resolve_ambiguity(query)

        if result['is_ambiguous']:
            print(f"✗ AMBIGUOUS: {result['reason']}")
            print(f"   Type: {result['ambiguity_type']}")

            # Format for UI
            ui_response = format_ambiguity_for_ui(result, user_name="Aayush")

            print("\n   UI Response (to send to frontend):")
            print("   " + json.dumps(ui_response, indent=6)[:500] + "...")
            print(f"\n   Number of clarification options: {len(result['clarification_options'])}")

        else:
            print("✓ CLEAR - Proceed with normal flow")

        print("-"*80)


def test_ui_response_parsing():
    """Test parsing of UI responses from frontend"""
    print("\n" + "="*80)
    print("TEST 2: UI RESPONSE PARSING")
    print("="*80)

    # Create a mock ambiguity result
    query = "What's the rate?"
    ambiguity_result = check_and_resolve_ambiguity(query)

    if not ambiguity_result['is_ambiguous']:
        print("Query is not ambiguous, skipping test")
        return

    # Test different user responses
    test_cases = [
        {
            "name": "User selects first clarification option",
            "ui_response": [{
                "type": "actions",
                "name": "ambiguity_clarification",
                "label": "",
                "value": {
                    "value": "clarification_1",
                    "label": "Return Rate"
                }
            }]
        },
        {
            "name": "User selects 'Continue with original'",
            "ui_response": [{
                "type": "actions",
                "name": "ambiguity_clarification",
                "label": "",
                "value": {
                    "value": "continue_original",
                    "label": "Continue with my original query"
                }
            }]
        },
        {
            "name": "User selects 'Enter new query'",
            "ui_response": [{
                "type": "actions",
                "name": "ambiguity_clarification",
                "label": "",
                "value": {
                    "value": "enter_new",
                    "label": "Let me rephrase my question"
                }
            }]
        }
    ]

    for test_case in test_cases:
        print(f"\n{test_case['name']}:")
        print("-"*80)
        print("Frontend sends:")
        print(json.dumps(test_case['ui_response'], indent=2))

        # Parse the response
        parsed = parse_ui_response(test_case['ui_response'], ambiguity_result)

        print("\nParsed result:")
        print(json.dumps(parsed, indent=2))
        print("-"*80)


def test_full_production_flow():
    """Simulate complete production flow"""
    print("\n" + "="*80)
    print("TEST 3: COMPLETE PRODUCTION FLOW SIMULATION")
    print("="*80)

    # Step 1: User sends query
    user_query = "What's the rate?"
    print(f"\n1️⃣  USER SENDS QUERY: \"{user_query}\"")

    # Step 2: Backend detects ambiguity
    print("\n2️⃣  BACKEND: Checking for ambiguity...")
    ambiguity_result = check_and_resolve_ambiguity(user_query)

    if ambiguity_result['is_ambiguous']:
        print(f"   ✗ AMBIGUOUS: {ambiguity_result['reason']}")

        # Step 3: Format and send to frontend
        print("\n3️⃣  BACKEND: Formatting UI response...")
        ui_response = format_ambiguity_for_ui(ambiguity_result, user_name="Aayush")

        print("\n4️⃣  BACKEND → FRONTEND: Send clarification options")
        print("="*80)
        print("HTTP Response Body:")
        print(json.dumps({
            "status": "needs_clarification",
            "session_id": "mock-session-123",
            "data": ui_response
        }, indent=2))
        print("="*80)

        # Step 5: User clicks option
        print("\n5️⃣  USER: Clicks 'Return Rate' option")

        # Step 6: Frontend sends selection
        user_selection = [{
            "type": "actions",
            "name": "ambiguity_clarification",
            "label": "",
            "value": {
                "value": "clarification_1",
                "label": "Return Rate"
            }
        }]

        print("\n6️⃣  FRONTEND → BACKEND: Send user selection")
        print("="*80)
        print("HTTP Request Body:")
        print(json.dumps({
            "session_id": "mock-session-123",
            "clarification_response": user_selection
        }, indent=2))
        print("="*80)

        # Step 7: Backend parses response
        print("\n7️⃣  BACKEND: Parsing user selection...")
        parsed = parse_ui_response(user_selection, ambiguity_result)

        print(f"   Action: {parsed['action']}")
        print(f"   New Query: \"{parsed['new_query']}\"")
        print(f"   KPI Selected: {parsed.get('kpi_name')}")

        # Step 8: Continue with clarified query
        print(f"\n8️⃣  BACKEND: Continue processing with clarified query: \"{parsed['new_query']}\"")
        print("   → Proceed to text-to-SQL pipeline...")

    else:
        print("   ✓ CLEAR - Proceed directly to text-to-SQL pipeline")

    print("\n" + "="*80)
    print("✅ PRODUCTION FLOW COMPLETE")
    print("="*80)


def test_edge_cases():
    """Test edge cases and error handling"""
    print("\n" + "="*80)
    print("TEST 4: EDGE CASES")
    print("="*80)

    # Test with invalid/empty responses
    test_cases = [
        {
            "name": "Empty UI response",
            "ui_response": [],
            "ambiguity_result": check_and_resolve_ambiguity("What's the rate?")
        },
        {
            "name": "Invalid option value",
            "ui_response": [{
                "type": "actions",
                "name": "ambiguity_clarification",
                "value": {
                    "value": "invalid_option",
                    "label": "Invalid"
                }
            }],
            "ambiguity_result": check_and_resolve_ambiguity("What's the rate?")
        }
    ]

    for test_case in test_cases:
        print(f"\n{test_case['name']}:")
        print("-"*80)

        try:
            parsed = parse_ui_response(
                test_case['ui_response'],
                test_case['ambiguity_result']
            )
            print("✓ Handled gracefully:")
            print(json.dumps(parsed, indent=2))
        except Exception as e:
            print(f"✗ Error: {str(e)}")

        print("-"*80)


if __name__ == "__main__":
    print("\n" + "🚀 "*20)
    print("PRODUCTION UI INTEGRATION TEST SUITE")
    print("🚀 "*20 + "\n")

    # Run all tests
    test_ambiguity_detection()
    test_ui_response_parsing()
    test_full_production_flow()
    test_edge_cases()

    print("\n" + "="*80)
    print("✅ ALL TESTS COMPLETE")
    print("="*80)

    print("\n📝 NEXT STEPS FOR PRODUCTION:")
    print("   1. Implement the Flask API endpoints from PRODUCTION_INTEGRATION_GUIDE.md")
    print("   2. Replace in-memory cache with Redis")
    print("   3. Add session management and expiration")
    print("   4. Integrate with your frontend UI")
    print("   5. Add monitoring and analytics")
    print("   6. Test with real users")
    print("\n")
