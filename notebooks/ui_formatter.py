"""
UI Formatter for Ambiguity Resolution
Formats ambiguity results into UI-compatible JSON structure
"""

def format_ambiguity_for_ui(ambiguity_result: dict, user_name: str = "User") -> dict:
    """
    Convert ambiguity result into UI-compatible format

    Args:
        ambiguity_result: Result from ambiguity resolver
        user_name: User's name for personalization

    Returns:
        UI-compatible dict with fields structure
    """
    if not ambiguity_result.get('is_ambiguous'):
        return None

    clarification_options = ambiguity_result.get('clarification_options', [])
    reason = ambiguity_result.get('reason', 'Your query needs clarification')

    # Build HTML message
    html_message = f"""
    <div style='color:#2c3e50; line-height:1.5; padding:10px;'>
        <strong style='font-size:15px; font-weight:600; margin-bottom:15px; font-family: Inter,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;'>
            Hey {user_name}! 👋
        </strong>
        <br><br>
        <p style='font-size:14px; font-weight:400; margin-bottom:15px; font-family: Inter,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;'>
            I noticed your query <strong>"{ambiguity_result.get('original_query', 'your question')}"</strong> is a bit ambiguous.
        </p>
        <p style='font-size:14px; font-weight:400; margin-bottom:15px; color:#e74c3c; font-family: Inter,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;'>
            ⚠️ <em>{reason}</em>
        </p>
        <p style='font-size:14px; font-weight:600; margin-bottom:10px; font-family: Inter,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;'>
            Did you mean one of these?
        </p>
    </div>
    """

    # Build options for actions
    options = []

    # Add clarification options
    for i, option in enumerate(clarification_options[:4], 1):  # Max 4 clarifications
        options.append({
            "value": f"clarification_{i}",
            "label": option['reformulated_query'],
            "description": option['description'],
            "query": option['reformulated_query']
        })

    # Add "Continue with original" option
    options.append({
        "value": "continue_original",
        "label": "Continue with my original query",
        "description": "Proceed without changes"
    })

    # Add "Enter new query" option
    options.append({
        "value": "enter_new",
        "label": "Let me rephrase my question",
        "description": "Enter a different query"
    })

    return {
        "fields": [
            {
                "message": html_message,
                "field": {
                    "name": "ambiguity_clarification",
                    "label": "Please select an option:",
                    "options": options,
                    "type": "actions"
                }
            }
        ]
    }


def parse_ui_response(ui_response: list, ambiguity_result: dict) -> dict:
    """
    Parse UI response and extract the user's choice

    Args:
        ui_response: Response from UI in format:
            [{"type": "actions", "name": "...", "value": {"value": "...", "label": "..."}}]
        ambiguity_result: Original ambiguity result with clarification options

    Returns:
        dict with parsed response: {
            "action": "clarification"|"continue"|"new_query",
            "new_query": str or None,
            "clarification_index": int or None
        }
    """
    if not ui_response or len(ui_response) == 0:
        return {"action": "continue", "new_query": None}

    response_value = ui_response[0].get("value", {})
    selected_value = response_value.get("value")

    # Parse the selection
    if selected_value.startswith("clarification_"):
        # User selected a clarification option
        index = int(selected_value.split("_")[1]) - 1
        clarification_options = ambiguity_result.get('clarification_options', [])

        if index < len(clarification_options):
            selected_option = clarification_options[index]
            return {
                "action": "clarification",
                "new_query": selected_option['reformulated_query'],
                "clarification_index": index,
                "kpi_name": selected_option['kpi_name']
            }

    elif selected_value == "continue_original":
        return {
            "action": "continue",
            "new_query": None
        }

    elif selected_value == "enter_new":
        return {
            "action": "new_query",
            "new_query": None  # Will be provided separately
        }

    # Default: continue with original
    return {"action": "continue", "new_query": None}


def format_clarification_for_notebook(ambiguity_result: dict) -> str:
    """
    Format clarification options for Jupyter notebook display
    Returns a formatted string with numbered options
    """
    if not ambiguity_result.get('is_ambiguous'):
        return "✓ Query is clear."

    clarification_options = ambiguity_result.get('clarification_options', [])
    reason = ambiguity_result.get('reason', 'Your query needs clarification')

    output = f"\n{'='*80}\n"
    output += f"⚠️  AMBIGUOUS QUERY DETECTED\n"
    output += f"{'='*80}\n\n"
    output += f"Reason: {reason}\n\n"
    output += f"Did you mean one of these?\n\n"

    for i, option in enumerate(clarification_options, 1):
        output += f"{i}. {option['kpi_name']}\n"
        output += f"   Query: \"{option['reformulated_query']}\"\n"
        output += f"   Description: {option['description']}\n\n"

    output += f"{len(clarification_options) + 1}. Continue with original query\n"
    output += f"{len(clarification_options) + 2}. Enter a new query\n"
    output += f"\n{'='*80}\n"

    return output


def get_notebook_user_input(ambiguity_result: dict) -> dict:
    """
    Get user input in Jupyter notebook environment
    Simulates UI response format
    """
    clarification_options = ambiguity_result.get('clarification_options', [])
    num_options = len(clarification_options)

    # Display options
    print(format_clarification_for_notebook(ambiguity_result))

    # Get user input
    try:
        choice = input(f"Enter your choice (1-{num_options + 2}): ").strip()
        choice_num = int(choice)

        if 1 <= choice_num <= num_options:
            # User selected a clarification
            selected_option = clarification_options[choice_num - 1]
            return {
                "action": "clarification",
                "new_query": selected_option['reformulated_query'],
                "clarification_index": choice_num - 1,
                "kpi_name": selected_option['kpi_name']
            }

        elif choice_num == num_options + 1:
            # Continue with original
            return {
                "action": "continue",
                "new_query": None
            }

        elif choice_num == num_options + 2:
            # Enter new query
            new_query = input("Enter your new query: ").strip()
            return {
                "action": "new_query",
                "new_query": new_query
            }

        else:
            print(f"Invalid choice. Continuing with original query.")
            return {"action": "continue", "new_query": None}

    except (ValueError, KeyError):
        print(f"Invalid input. Continuing with original query.")
        return {"action": "continue", "new_query": None}


# Example usage for testing
if __name__ == "__main__":
    # Mock ambiguity result
    mock_ambiguity_result = {
        "is_ambiguous": True,
        "reason": "Query could refer to multiple different metrics",
        "original_query": "What's the rate?",
        "clarification_options": [
            {
                "kpi_name": "Return Rate",
                "reformulated_query": "What is the return rate?",
                "description": "Percentage of leads returned compared to total delivered"
            },
            {
                "kpi_name": "Cost Per Lead",
                "reformulated_query": "What is the cost per lead?",
                "description": "Average cost per lead delivered"
            }
        ]
    }

    # Test UI format
    print("="*80)
    print("UI FORMAT OUTPUT:")
    print("="*80)
    import json
    ui_format = format_ambiguity_for_ui(mock_ambiguity_result, user_name="Aayush")
    print(json.dumps(ui_format, indent=2))

    # Test UI response parsing
    print("\n" + "="*80)
    print("PARSING UI RESPONSE:")
    print("="*80)
    mock_ui_response = [
        {
            "type": "actions",
            "name": "ambiguity_clarification",
            "label": "",
            "value": {
                "value": "clarification_1",
                "label": "Return Rate"
            }
        }
    ]
    parsed = parse_ui_response(mock_ui_response, mock_ambiguity_result)
    print(json.dumps(parsed, indent=2))