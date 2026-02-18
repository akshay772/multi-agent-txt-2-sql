"""
DZ One - AI Agent Streamlit App
Text-to-SQL Agent with Ambiguity Resolution
"""

import streamlit as st
import pandas as pd
import sys
import os
import uuid

# Add notebooks directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'notebooks'))

from ambiguity_resolver import check_and_resolve_ambiguity
from ui_formatter import format_ambiguity_for_ui, parse_ui_response
import pickle
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from dotenv import load_dotenv

load_dotenv()

# Page configuration
st.set_page_config(
    page_title="DZ One - AI Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS to match the image
st.markdown("""
<style>
    /* Main container */
    .main {
        background-color: #f5f7fa;
    }

    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background-color: #2563eb;
        color: white;
    }

    [data-testid="stSidebar"] .css-1d391kg {
        color: white;
    }

    /* Chat message containers */
    .chat-message {
        padding: 1.5rem;
        border-radius: 0.8rem;
        margin-bottom: 1rem;
        display: flex;
        flex-direction: column;
    }

    .user-message {
        background-color: #e8f4f8;
        margin-left: 20%;
    }

    .assistant-message {
        background-color: white;
        border: 1px solid #e5e7eb;
        margin-right: 20%;
    }

    .message-header {
        display: flex;
        align-items: center;
        margin-bottom: 0.5rem;
        font-weight: 600;
        color: #1f2937;
    }

    .message-content {
        color: #374151;
        line-height: 1.6;
    }

    /* Button styling for clarification options */
    .stButton > button {
        width: 100%;
        text-align: left;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 0.5rem;
        border: 2px solid #e5e7eb;
        background-color: white;
        transition: all 0.2s;
    }

    .stButton > button:hover {
        border-color: #2563eb;
        background-color: #eff6ff;
        transform: translateY(-2px);
    }

    /* Table styling */
    .dataframe {
        border-radius: 0.5rem;
        overflow: hidden;
    }

    /* Header styling */
    .main-header {
        background-color: white;
        padding: 1rem 2rem;
        border-bottom: 1px solid #e5e7eb;
        margin-bottom: 2rem;
    }

    /* Processing spinner */
    .stSpinner > div {
        border-color: #2563eb !important;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'messages' not in st.session_state:
    st.session_state.messages = []

if 'waiting_for_clarification' not in st.session_state:
    st.session_state.waiting_for_clarification = False

if 'current_ambiguity_result' not in st.session_state:
    st.session_state.current_ambiguity_result = None

if 'original_query' not in st.session_state:
    st.session_state.original_query = None

# Session-based thread_id for LangGraph checkpointing
if 'thread_id' not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

# Track feedback given for each query_id
if 'feedback_given' not in st.session_state:
    st.session_state.feedback_given = {}

# Note: Graph loading is handled by graph_wrapper module

def store_feedback(query_id: str, feedback_type: str):
    """Store user feedback in Qdrant"""
    try:
        from qdrant_client_service import update_feedback
        success = update_feedback(query_id, feedback_type)
        if success:
            st.session_state.feedback_given[query_id] = feedback_type
            st.toast(f"✅ Thank you for your feedback!", icon="✅")
        else:
            st.toast("❌ Error storing feedback", icon="❌")
    except Exception as e:
        st.toast(f"❌ Error storing feedback: {str(e)}", icon="❌")

def process_query_simple(query: str):
    """
    Process query using the graph wrapper
    """
    try:
        from graph_wrapper import process_query
        result = process_query(query, mode="production", thread_id=st.session_state.thread_id)

        # Adapt result format for Streamlit
        if result['status'] == 'success':
            return {
                'status': 'success',
                'execution_result': result.get('data', []),
                'sql_query': result.get('sql_query', ''),
                'query': result.get('query', query),
                'query_id': result.get('query_id', ''),
                'from_cache': result.get('from_cache', False)
            }
        else:
            return result

    except FileNotFoundError as e:
        return {
            'status': 'error',
            'message': f'Required file not found: {str(e)}. Please ensure you are running the app from the project root directory.'
        }
    except ImportError as e:
        return {
            'status': 'error',
            'message': f'Import error: {str(e)}. Please ensure all dependencies are installed: pip install -r requirements_streamlit.txt'
        }
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        # Print full error to terminal for debugging
        print("\n" + "="*80)
        print("ERROR IN STREAMLIT APP:")
        print("="*80)
        print(error_details)
        print("="*80 + "\n")
        return {
            'status': 'error',
            'message': f'Query processing error: {str(e)}\n\nFull traceback printed to terminal. Check the terminal window.'
        }

def handle_clarification_selection(selected_option_idx: int):
    """Handle user's clarification selection"""
    if st.session_state.current_ambiguity_result is None:
        return

    try:
        from graph_wrapper import process_clarification

        ambiguity_result = st.session_state.current_ambiguity_result
        original_query = st.session_state.original_query
        clarification_options = ambiguity_result.get('clarification_options', [])

        # Clear state
        st.session_state.waiting_for_clarification = False
        st.session_state.current_ambiguity_result = None

        # Add confirmation message
        if selected_option_idx < len(clarification_options):
            selected = clarification_options[selected_option_idx]
            st.session_state.messages.append({
                'role': 'assistant',
                'content': f"✓ Great! I'll help you with: **{selected['kpi_name']}**",
                'type': 'text'
            })
        elif selected_option_idx == len(clarification_options):
            st.session_state.messages.append({
                'role': 'assistant',
                'content': "Continuing with your original query...",
                'type': 'text'
            })
        elif selected_option_idx == len(clarification_options) + 1:
            st.session_state.messages.append({
                'role': 'assistant',
                'content': "Please enter your new query in the text box below.",
                'type': 'text'
            })
            return

        # Process the clarification
        result = process_clarification(original_query, ambiguity_result, selected_option_idx, thread_id=st.session_state.thread_id)

        # Handle result
        if result['status'] == 'success':
            if result.get('data'):
                st.session_state.messages.append({
                    'role': 'assistant',
                    'content': result['data'],
                    'type': 'table',
                    'sql_query': result.get('sql_query', ''),
                    'query_id': result.get('query_id', ''),
                    'from_cache': result.get('from_cache', False)
                })
            else:
                st.session_state.messages.append({
                    'role': 'assistant',
                    'content': result.get('message', 'Query executed successfully but returned no results.'),
                    'type': 'text'
                })
        elif result['status'] == 'error':
            st.session_state.messages.append({
                'role': 'assistant',
                'content': f"❌ Error: {result.get('message', 'Unknown error')}",
                'type': 'text'
            })

    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        # Print full error to terminal for debugging
        print("\n" + "="*80)
        print("ERROR IN CLARIFICATION HANDLER:")
        print("="*80)
        print(error_details)
        print("="*80 + "\n")
        st.session_state.messages.append({
            'role': 'assistant',
            'content': f"❌ Error processing clarification: {str(e)}\n\nFull traceback printed to terminal.",
            'type': 'text'
        })

# Sidebar
with st.sidebar:
    st.markdown("### 🤖 DZ One")
    st.markdown("AI Agent for your campaigns and line items")

    st.markdown("---")

    st.markdown("### 📊 Campaign Management")
    st.markdown("- Create, Modify or Clone campaign")
    st.markdown("- Target Audience Recommendation")
    st.markdown("- Campaign Reporting")

    st.markdown("---")

    if st.button("🗑️ Clear Chat History"):
        st.session_state.messages = []
        st.session_state.waiting_for_clarification = False
        st.session_state.current_ambiguity_result = None
        st.rerun()

    st.markdown("---")
    st.markdown("### ℹ️ About")
    st.markdown("This AI agent can help you with:")
    st.markdown("- Query campaign metrics")
    st.markdown("- Analyze line item performance")
    st.markdown("- Track lead statistics")
    st.markdown("- Generate custom reports")

# Main content area
st.markdown('<div class="main-header"><h1>DZ One - AI Agent</h1></div>', unsafe_allow_html=True)

# Welcome message if no messages
if len(st.session_state.messages) == 0:
    st.markdown("""
    <div class="assistant-message chat-message">
        <div class="message-header">
            🤖 DZ One
        </div>
        <div class="message-content">
            <p><strong>Hey Aayush! 👋</strong></p>
            <p>I'm DZ One — your agentic AI co-worker.</p>
            <p>No more wrestling with forms or spreadsheets. Just tell me what you want in plain English, and I'll do the heavy lifting.</p>
            <p>I'm learning new skills every day, but here's what I can already help you with:</p>
            <ul>
                <li>Create, Modify or Clone campaign</li>
                <li>Target Audience Recommendation</li>
                <li>Campaign Reporting</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)

# Display chat messages
for idx, message in enumerate(st.session_state.messages):
    if message['role'] == 'user':
        st.markdown(f"""
        <div class="user-message chat-message">
            <div class="message-header">
                👤 You
            </div>
            <div class="message-content">
                {message['content']}
            </div>
        </div>
        """, unsafe_allow_html=True)

    elif message['role'] == 'assistant':
        if message['type'] == 'text':
            st.markdown(f"""
            <div class="assistant-message chat-message">
                <div class="message-header">
                    🤖 DZ One
                </div>
                <div class="message-content">
                    {message['content']}
                </div>
            </div>
            """, unsafe_allow_html=True)

        elif message['type'] == 'clarification':
            # Show clarification options
            st.markdown("""
            <div class="assistant-message chat-message">
                <div class="message-header">
                    🤖 DZ One
                </div>
                <div class="message-content">
            """, unsafe_allow_html=True)

            # Parse HTML message
            ui_response = message['ui_response']
            field_data = ui_response['fields'][0]

            # Show message
            st.markdown(field_data['message'], unsafe_allow_html=True)

            st.markdown("</div></div>", unsafe_allow_html=True)

            # Show options as buttons
            options = field_data['field']['options']

            st.markdown("### Please select an option:")

            for i, option in enumerate(options):
                col1, col2 = st.columns([1, 5])

                with col1:
                    if st.button(f"Option {i+1}", key=f"option_{idx}_{i}"):
                        handle_clarification_selection(i)
                        st.rerun()

                with col2:
                    st.markdown(f"""
                    **{option['label']}**
                    {option.get('description', '')}
                    """)

        elif message['type'] == 'table':
            st.markdown("""
            <div class="assistant-message chat-message">
                <div class="message-header">
                    🤖 DZ One
                </div>
                <div class="message-content">
            """, unsafe_allow_html=True)

            st.markdown("Here are the results:")

            # Convert to DataFrame and display
            if isinstance(message['content'], list) and len(message['content']) > 0:
                df = pd.DataFrame(message['content'])
                st.dataframe(df, use_container_width=True)

                # Show SQL query in expander
                if message.get('sql_query'):
                    with st.expander("📝 View SQL Query"):
                        st.code(message['sql_query'], language='sql')

                # Show feedback buttons if query_id exists and feedback not given yet
                query_id = message.get('query_id', '')
                from_cache = message.get('from_cache', False)

                if query_id and query_id not in st.session_state.feedback_given:
                    st.markdown("---")
                    st.markdown("**Was this result helpful?**")

                    col1, col2, col3 = st.columns([1, 1, 8])

                    with col1:
                        if st.button("👍 Yes", key=f"thumbs_up_{idx}_{query_id}"):
                            store_feedback(query_id, "thumbs_up")
                            st.rerun()

                    with col2:
                        if st.button("👎 No", key=f"thumbs_down_{idx}_{query_id}"):
                            store_feedback(query_id, "thumbs_down")
                            st.rerun()

                    if from_cache:
                        with col3:
                            st.caption("⚡ Retrieved from cache")
                elif query_id and query_id in st.session_state.feedback_given:
                    feedback = st.session_state.feedback_given[query_id]
                    emoji = "👍" if feedback == "thumbs_up" else "👎"
                    st.markdown(f"---")
                    st.markdown(f"**Feedback recorded**: {emoji}")
            else:
                st.markdown("No results found.")

            st.markdown("</div></div>", unsafe_allow_html=True)

# Chat input at the bottom
user_input = st.chat_input("Enter your message here")

if user_input:
    # Add user message
    st.session_state.messages.append({
        'role': 'user',
        'content': user_input,
        'type': 'text'
    })

    # Process query
    with st.spinner('🤔 Thinking...'):
        result = process_query_simple(user_input)

    if result['status'] == 'needs_clarification':
        # Show clarification options
        st.session_state.waiting_for_clarification = True
        st.session_state.current_ambiguity_result = result['ambiguity_result']
        st.session_state.original_query = result['original_query']

        st.session_state.messages.append({
            'role': 'assistant',
            'content': '',
            'type': 'clarification',
            'ui_response': result['ui_response']
        })

    elif result['status'] == 'success':
        # Show results as table
        if result.get('execution_result'):
            st.session_state.messages.append({
                'role': 'assistant',
                'content': result['execution_result'],
                'type': 'table',
                'sql_query': result.get('sql_query', ''),
                'query_id': result.get('query_id', ''),
                'from_cache': result.get('from_cache', False)
            })
        else:
            st.session_state.messages.append({
                'role': 'assistant',
                'content': 'Query executed successfully but returned no results.',
                'type': 'text'
            })

    elif result['status'] == 'error':
        st.session_state.messages.append({
            'role': 'assistant',
            'content': f"❌ {result.get('message', 'An error occurred')}",
            'type': 'text'
        })

    st.rerun()

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #6b7280; padding: 1rem;'>
    <small>DZ One AI Agent • Built with Streamlit • Powered by GPT-4</small>
</div>
""", unsafe_allow_html=True)