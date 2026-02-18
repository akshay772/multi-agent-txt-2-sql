"""
Graph Wrapper for Streamlit Integration
Provides a simplified interface to the text-to-SQL graph
"""

import pickle
import re
import time
import traceback
import uuid

from datetime import datetime
from typing import Annotated, Any, Dict, List, Literal, Tuple, TypedDict

import numpy as np
import pandas as pd

from ambiguity_resolver import check_and_resolve_ambiguity
from campaign_agent import graph_final
from campaign_helper import (
    chain_filter_extractor,
    chain_query_extractor,
    chain_query_validator,
)
from dotenv import load_dotenv
from embedding_service import get_embedding_service
from fuzzy_wuzzy import call_match

# Import LangChain message types and tools
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.types import Command

# Import Qdrant services
from qdrant_client_service import get_qdrant_service
from router_agent import agent_2
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from ui_formatter import format_ambiguity_for_ui, parse_ui_response
from util import d_store


load_dotenv()


# Helper function to convert numpy types to Python types for msgpack serialization
def convert_numpy_types(obj):
    """Recursively convert numpy types to Python types for msgpack serialization"""
    if isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, dict):
        return {key: convert_numpy_types(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_types(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(convert_numpy_types(item) for item in obj)
    return obj


def format_kpi_context_for_prompts(matched_kpis: List[Any]) -> str:
    """
    Format matched KPI metadata for inclusion in prompts

    Args:
        matched_kpis: List of (kpi_key, kpi_data, similarity_score) tuples

    Returns:
        Formatted string with KPI context or empty string if no KPIs
    """
    if not matched_kpis or len(matched_kpis) == 0:
        return "No specific KPI context available."

    kpi_context = []
    for kpi_key, kpi_data, score in matched_kpis:
        kpi_context.append(f"\nKPI: {kpi_data.get('name', 'Unknown')}")
        kpi_context.append(
            f"  Definition: {kpi_data.get('definition', 'N/A')}"
        )

        formula = kpi_data.get("formula", "")
        if formula:
            kpi_context.append(f"  Formula: {formula}")

        tables = kpi_data.get("tables", {})
        if tables:
            kpi_context.append(f"  Relevant Tables:")
            for table_name, columns in tables.items():
                kpi_context.append(
                    f"    - {table_name}: {', '.join(columns[:5])}"
                )  # Limit to 5 columns

        example_questions = kpi_data.get("example_questions", [])
        if example_questions:
            kpi_context.append(f"  Example Questions:")
            for eq in example_questions[:2]:  # Limit to 2 examples
                kpi_context.append(f"    - {eq}")

        kpi_context.append(f"  Similarity Score: {score:.2f}")

    return "\n".join(kpi_context)


# Database engine
engine = create_engine("postgresql://postgres:postgres@localhost/dzone_qa_db")


class FinalState(TypedDict):
    # NEW: Message history for conversation tracking
    messages: Annotated[List[BaseMessage], add_messages]
    # Existing fields
    user_query: str
    original_query: str
    router_out: list[str]
    campaign_out: str
    line_item_out: str
    lead_out: str
    filtered_col: str
    filter_extractor: list[str]
    fuzz_match: list[str]
    sql_query: str
    final_query: str
    execution_error: str
    execution_result: Any
    retry_count: int
    is_ambiguous: bool
    ambiguity_result: Dict[str, Any]
    ambiguity_retry_count: int
    user_clarification: str
    ui_response: Dict[str, Any]
    waiting_for_user_input: bool
    user_input_mode: str
    skip_ambiguity_check: bool  # Flag to bypass ambiguity resolution when processing clarification
    # New fields for Qdrant integration
    similar_query_found: bool
    similar_query_score: float
    cached_result: Dict[str, Any]
    cached_sql: str
    from_cache: bool
    query_id: str
    stored_to_qdrant: bool
    feedback: str
    feedback_timestamp: str
    execution_time_ms: float
    # Smart cache routing tracking
    cache_route_taken: (
        str  # "case1_executor" | "case2_generator" | "case3_router"
    )
    # KPI metadata from ambiguity resolver
    matched_kpis: List[Any]


def remove_duplicates(f):
    s = set()
    final = []
    for k, v in f.items():
        if k in ("campaign_out", "line_item_out", "lead_out"):
            for item in v["column_extract"]:
                key = tuple(item)
                if key not in s:
                    final.append(item)
                    s.add(key)
    return final


# ============================================================================
# Helper Functions for Smart Cache Handling
# ============================================================================


def build_enhanced_context(
    similar_queries: List[Tuple], user_query: str
) -> str:
    """
    Build enhanced query context from multiple similar cached queries.
    Concatenates: user_query + {columns_used} + {filters} + {sql_query} for each match

    Args:
        similar_queries: List of (payload_dict, similarity_score) tuples
        user_query: Original user query

    Returns:
        Enhanced context string for LLM prompt
    """
    context_parts = [f"User Query: {user_query}\n"]

    # Limit to top 3 to avoid token limits
    for i, (payload, score) in enumerate(similar_queries[:3], 1):
        context_parts.append(f"\nREFERENCE {i} (Similarity: {score:.2%}):")
        context_parts.append(
            f"- Original Query: {payload.get('user_query', 'N/A')}"
        )
        context_parts.append(
            f"- Tables Used: {', '.join(payload.get('router_out', []))}"
        )

        # Format columns
        columns = payload.get("columns_used", [])
        if columns:
            col_str = ", ".join([str(c) for c in columns[:5]])  # Limit columns
            context_parts.append(f"- Columns: {col_str}")

        # Format filters
        filters = payload.get("filters", [])
        if filters:
            filter_str = ", ".join(
                [str(f) for f in filters[:3]]
            )  # Limit filters
            context_parts.append(f"- Filters: {filter_str}")

        # Truncate SQL to 200 chars
        sql = payload.get("sql_query", "")
        sql_truncated = sql[:200] + "..." if len(sql) > 200 else sql
        context_parts.append(f"- SQL: {sql_truncated}")

    context_parts.append(
        "\nGenerate appropriate SQL for the current query using these references as context."
    )
    return "\n".join(context_parts)


def extract_columns_from_cache(similar_queries: List[Tuple]) -> str:
    """
    Extract and merge columns_used from similar cached queries.

    Args:
        similar_queries: List of (payload_dict, similarity_score) tuples

    Returns:
        String representation of merged unique columns
    """
    all_columns = []
    for payload, _ in similar_queries:
        columns = payload.get("columns_used", [])
        if columns:
            all_columns.extend(columns)

    # Remove duplicates while preserving order
    unique_columns = []
    seen = set()
    for col in all_columns:
        # Create hashable key from column dict/list
        try:
            if isinstance(col, dict):
                # Recursively convert nested structures to tuples
                key = tuple(
                    sorted((k, _make_hashable(v)) for k, v in col.items())
                )
            elif isinstance(col, list):
                key = tuple(_make_hashable(item) for item in col)
            else:
                key = col

            if key not in seen:
                unique_columns.append(col)
                seen.add(key)
        except TypeError:
            # If still unhashable, convert to string as fallback
            key = str(col)
            if key not in seen:
                unique_columns.append(col)
                seen.add(key)

    return str(unique_columns)


def _make_hashable(obj):
    """Recursively convert nested structures to hashable tuples"""
    if isinstance(obj, dict):
        return tuple(sorted((k, _make_hashable(v)) for k, v in obj.items()))
    elif isinstance(obj, list):
        return tuple(_make_hashable(item) for item in obj)
    elif isinstance(obj, set):
        return tuple(sorted(_make_hashable(item) for item in obj))
    else:
        return obj


def extract_filters_from_cache(similar_queries: List[Tuple]) -> List[Dict]:
    """
    Extract and merge filters from similar cached queries.

    Args:
        similar_queries: List of (payload_dict, similarity_score) tuples

    Returns:
        List of unique filter dictionaries
    """
    all_filters = []
    for payload, _ in similar_queries:
        filters = payload.get("filters", [])
        if filters:
            all_filters.extend(filters)

    # Remove duplicate filters
    unique_filters = []
    seen = set()
    for filt in all_filters:
        # Create hashable key from filter dict/list
        try:
            if isinstance(filt, dict):
                key = tuple(
                    sorted((k, _make_hashable(v)) for k, v in filt.items())
                )
            elif isinstance(filt, list):
                key = tuple(_make_hashable(item) for item in filt)
            else:
                key = filt

            if key not in seen:
                unique_filters.append(filt)
                seen.add(key)
        except TypeError:
            # If still unhashable, convert to string as fallback
            key = str(filt)
            if key not in seen:
                unique_filters.append(filt)
                seen.add(key)

    return unique_filters


# ============================================================================
# TOOLS - LangChain Tool Definitions
# ============================================================================


@tool
def fuzzy_match_values_tool(
    filter_extractor: List[List[str]],
) -> List[List[str]]:
    """
    Match filter values using fuzzy string matching against database.

    Takes a list of filters extracted from the query and performs fuzzy matching
    against actual database values to find the closest matches. This handles
    typos, variations in naming, and case sensitivity issues.

    Args:
        filter_extractor: List of filters in format:
            [['table_name', 'column_name', 'value1, value2'], ...]

    Returns:
        List of matched filters in format:
            [['table name:campaigns', 'column_name:status', 'filter_value:Active'], ...]

    Example:
        Input: [['dz_cs_campaigns', 'status', 'activ, complted']]
        Output: [['table name:dz_cs_campaigns', 'column_name:status', 'filter_value:Active'],
                 ['table name:dz_cs_campaigns', 'column_name:status', 'filter_value:Completed']]
    """
    try:
        lst = call_match(filter_extractor)
        # Convert numpy types for msgpack serialization
        lst = convert_numpy_types(lst)
        return lst
    except Exception as e:
        print(f"⚠️  Error in fuzzy_match_values_tool: {str(e)}")
        return []


@tool
def validate_sql_tool(
    sql_query: str, columns: str, user_query: str, filters: List[str] = None
) -> str:
    """
    Validate and correct SQL query for syntax and logical errors.

    Uses GPT-5-mini with high reasoning effort to:
    - Check SQL syntax correctness
    - Validate column names and table references
    - Ensure GROUP BY clauses are appropriate
    - Fix common SQL errors (reserved keywords, missing aliases, etc.)
    - Verify query logic matches the user's intent

    Args:
        sql_query: The generated SQL query to validate
        columns: Available columns for the query
        user_query: Original natural language query
        filters: Optional filter constraints

    Returns:
        Corrected and validated SQL query string

    Example:
        Input: "SELECT count FROM campaigns WHERE status='Active'"
        Output: "SELECT COUNT(*) as count FROM dz_cs_campaigns WHERE status='Active'"
    """
    try:
        # Use the existing chain_query_validator which will be upgraded to GPT-5-mini
        validated_sql = chain_query_validator.invoke(
            {
                "columns": columns,
                "query": user_query,
                "filters": filters or [],
                "sql_query": sql_query,
            }
        )
        return validated_sql
    except Exception as e:
        print(f"⚠️  Error in validate_sql_tool: {str(e)}")
        # Return original query if validation fails
        return sql_query


@tool
def store_query_cache_tool(
    query_id: str,
    user_query: str,
    router_out: List[str],
    sql_query: str,
    execution_result: List[Dict],
    execution_time_ms: float,
    columns_used: List = None,
    filters: List = None,
    retry_count: int = 0,
) -> Dict[str, Any]:
    """
    Store successful query results to Qdrant vector database for caching.

    Stores query metadata, SQL, and results for future semantic similarity search.
    This enables the 3-way cache routing system to find similar queries and
    reuse SQL or provide context for query generation.

    Args:
        query_id: Unique identifier for the query
        user_query: Original natural language query
        router_out: List of entities (campaigns, line_items, leads)
        sql_query: Generated and executed SQL
        execution_result: Query results from database
        execution_time_ms: Execution time in milliseconds
        columns_used: Optional list of columns used
        filters: Optional list of filter constraints
        retry_count: Number of retries if any

    Returns:
        Dict with success status and message

    Example:
        {
            "success": True,
            "message": "Query stored successfully",
            "query_id": "abc-123"
        }
    """
    try:
        print(f"\n💾 Storing successful query to Qdrant via tool...")
        print(f"   Query ID: {query_id}")
        print(f"   Entities: {router_out}")

        qdrant_service = get_qdrant_service()
        success = qdrant_service.store_query(
            query_id=query_id,
            user_query=user_query,
            clarified_query=user_query,
            router_out=router_out,
            columns_used=columns_used or [],
            filters=filters or [],
            sql_query=sql_query,
            execution_result=execution_result,
            execution_time_ms=execution_time_ms,
            retry_count=retry_count,
        )

        if success:
            print(f"✅ Stored query {query_id} in Qdrant successfully")
            return {
                "success": True,
                "message": "Query stored successfully",
                "query_id": query_id,
            }
        else:
            return {
                "success": False,
                "message": "Failed to store query",
                "query_id": query_id,
            }

    except Exception as e:
        print(f"⚠️  Error in store_query_cache_tool: {str(e)}")
        return {
            "success": False,
            "message": f"Error: {str(e)}",
            "query_id": query_id,
        }


# ============================================================================
# Node functions
# ============================================================================
def ambiguity_resolver(state: FinalState):
    """Check if query is ambiguous and needs clarification"""
    query = state.get("user_query", "")
    user_input_mode = state.get("user_input_mode", "production")
    skip_ambiguity = state.get("skip_ambiguity_check", False)

    if not state.get("original_query"):
        original_query = query
    else:
        original_query = state["original_query"]

    # Skip ambiguity check if processing a clarification response
    if skip_ambiguity:
        return {
            "is_ambiguous": False,
            "ambiguity_result": {},
            "original_query": original_query,
            "waiting_for_user_input": False,
        }

    # Check ambiguity using RAG
    ambiguity_result = check_and_resolve_ambiguity(query)

    # Convert any numpy types to Python types for msgpack serialization
    ambiguity_result = convert_numpy_types(ambiguity_result)

    if ambiguity_result["is_ambiguous"]:
        ambiguity_retry_count = state.get("ambiguity_retry_count", 0) + 1
        ui_response = format_ambiguity_for_ui(
            ambiguity_result, user_name="User"
        )

        # Convert ui_response as well
        ui_response = convert_numpy_types(ui_response)

        return {
            "is_ambiguous": True,
            "ambiguity_result": ambiguity_result,
            "ambiguity_retry_count": ambiguity_retry_count,
            "original_query": original_query,
            "ui_response": ui_response,
            "waiting_for_user_input": True,
            "matched_kpis": ambiguity_result.get("matched_kpis", []),
            "messages": [
                HumanMessage(content=query)
            ],  # Track user query in message history
        }
    else:
        return {
            "is_ambiguous": False,
            "ambiguity_result": ambiguity_result,
            "original_query": original_query,
            "waiting_for_user_input": False,
            "matched_kpis": ambiguity_result.get("matched_kpis", []),
        }


def ambiguity_check(state: FinalState):
    """Check if we need to loop back for clarification"""
    MAX_AMBIGUITY_RETRIES = 2

    is_ambiguous = state.get("is_ambiguous", False)
    ambiguity_retry_count = state.get("ambiguity_retry_count", 0)

    if not is_ambiguous:
        return "clear"
    elif ambiguity_retry_count < MAX_AMBIGUITY_RETRIES:
        return "needs_clarification"
    else:
        return "proceed_anyway"


def router(state: FinalState):
    q = state["user_query"]
    o = agent_2(q)
    return {"router_out": eval(o)}


def route_request(state: FinalState):
    routes = state["router_out"]
    # Normalize entity names: convert spaces to underscores to match node names
    normalized_routes = [route.replace(" ", "_") for route in routes]
    return normalized_routes


def filter_condition(state: FinalState):
    if len(state["filter_extractor"]) == 1:
        return "no"
    else:
        return "yes"


def campaign(state: FinalState):
    q = state["user_query"]
    matched_kpis = state.get("matched_kpis", [])
    sub = graph_final.invoke(
        {
            "user_query": q,
            "table_lst": d_store["campaigns"],
            "matched_kpis": matched_kpis,
        }
    )
    # Convert numpy types for msgpack serialization
    sub = convert_numpy_types(sub)
    return {"campaign_out": sub}


def line_item(state: FinalState):
    q = state["user_query"]
    matched_kpis = state.get("matched_kpis", [])
    sub = graph_final.invoke(
        {
            "user_query": q,
            "table_lst": d_store["line items"],
            "matched_kpis": matched_kpis,
        }
    )
    # Convert numpy types for msgpack serialization
    sub = convert_numpy_types(sub)
    return {"line_item_out": sub}


def lead(state: FinalState):
    q = state["user_query"]
    matched_kpis = state.get("matched_kpis", [])
    sub = graph_final.invoke(
        {
            "user_query": q,
            "table_lst": d_store["leads"],
            "matched_kpis": matched_kpis,
        }
    )
    # Convert numpy types for msgpack serialization
    sub = convert_numpy_types(sub)
    return {"lead_out": sub}


def filter_check(state: FinalState):
    q = state["user_query"]
    f = {}
    col_f = []
    for key in ["line_item_out", "campaign_out", "lead_out"]:
        if key in state:
            f[key] = state.get(key)
            col_f.append(state[key])
    col_details = remove_duplicates(f)
    matched_kpis = state.get("matched_kpis", [])
    kpi_context = format_kpi_context_for_prompts(matched_kpis)
    response = chain_filter_extractor.invoke(
        {"columns": str(col_details), "query": q, "kpi_context": kpi_context}
    ).replace("```", "")
    # Convert numpy types for msgpack serialization
    filter_extractor = convert_numpy_types(eval(response))
    return {
        "filter_extractor": filter_extractor,
        "filtered_col": str(col_details),
    }


def fuzz_match(state: FinalState):
    val = state["filter_extractor"]
    lst = call_match(val)
    # Convert numpy types for msgpack serialization
    lst = convert_numpy_types(lst)
    return {"fuzz_match": lst}


def query_generation(state: FinalState):
    """
    Generate SQL query with optional tool usage for validation.

    This node can optionally call validate_sql_tool if the generated SQL
    needs validation/correction before execution.
    """
    q = state["user_query"]
    tab_cols = state["filtered_col"]
    if state.get("fuzz_match"):
        filters = state.get("fuzz_match")
    else:
        filters = ""

    matched_kpis = state.get("matched_kpis", [])
    kpi_context = format_kpi_context_for_prompts(matched_kpis)

    error_context = ""
    if state.get("execution_error"):
        error_context = f"\n\nPREVIOUS QUERY EXECUTION ERROR:\n{state['execution_error']}\n\nPlease fix the query to resolve this error."

    # Generate SQL using the chain
    generated_sql = chain_query_extractor.invoke(
        {
            "columns": tab_cols,
            "query": q + error_context,
            "filters": filters,
            "kpi_context": kpi_context,
        }
    )
    retry_count = (
        state.get("retry_count", 0) + 1 if state.get("execution_error") else 0
    )

    # Get messages for tool-aware LLM
    messages = state.get("messages", [])

    # Add system message about SQL generation if starting fresh
    if not messages or not any(isinstance(m, SystemMessage) for m in messages):
        system_msg = SystemMessage(
            content="""You are a PostgreSQL query generator for a text-to-SQL system.

Your task is to generate syntactically correct and logically sound PostgreSQL queries.

AVAILABLE TOOLS:
- validate_sql_tool: Use this ONLY if you suspect the generated SQL might have syntax errors,
  logical issues, or uses reserved keywords incorrectly. This tool will validate and correct the SQL.

WHEN TO USE validate_sql_tool:
✅ Use it if:
  - Complex queries with multiple JOINs and subqueries
  - GROUP BY with aggregations that might conflict
  - Queries that previously failed (retry scenario)
  - Using calculated fields that might have naming conflicts

❌ Do NOT use it if:
  - Simple SELECT queries with WHERE clauses
  - Basic aggregations (COUNT, SUM, AVG)
  - Straightforward single-table queries

The SQL you generate should be returned directly unless validation is needed."""
        )
        messages = [system_msg] + messages

    # Add AI message with generated SQL
    sql_message = AIMessage(
        content=f"Generated SQL:\n```sql\n{generated_sql}\n```"
    )

    return {
        "sql_query": generated_sql,
        "retry_count": retry_count,
        "messages": messages + [sql_message],
    }


def query_validation(state: FinalState):
    """
    Validate and correct the generated SQL query.
    Uses GPT-5-mini with high reasoning for validation.
    """
    matched_kpis = state.get("matched_kpis", [])
    kpi_context = format_kpi_context_for_prompts(matched_kpis)

    validated_sql = chain_query_validator.invoke(
        {
            "columns": state["filtered_col"],
            "query": state["user_query"],
            "filters": state.get("fuzz_match"),
            "sql_query": state["sql_query"],
            "kpi_context": kpi_context,
        }
    )

    # Add validation message to history
    messages = state.get("messages", [])
    validation_msg = AIMessage(
        content=f"Validated SQL:\n```sql\n{validated_sql}\n```"
    )

    return {
        "final_query": validated_sql,
        "messages": messages + [validation_msg],
    }


def query_executor(state: FinalState):
    """Execute the generated SQL query and handle errors"""
    final_query = state["final_query"]

    # Extract SQL from markdown
    sql_match = re.search(
        r"```sql\s*(.*?)\s*```", final_query, re.DOTALL | re.IGNORECASE
    )
    if sql_match:
        sql_to_execute = sql_match.group(1).strip()
    else:
        sql_to_execute = final_query.strip()

    # Remove explanation text
    for marker in ["###", "Explanation:", "Note:", "//"]:
        if marker in sql_to_execute:
            sql_to_execute = sql_to_execute.split(marker)[0].strip()

    try:
        # Track execution time
        start_time = time.time()

        with engine.connect() as connection:
            result = connection.execute(text(sql_to_execute))
            rows = result.fetchall()
            columns = result.keys()
            result_data = [dict(zip(columns, row)) for row in rows]

        # Calculate execution time in milliseconds
        execution_time_ms = (time.time() - start_time) * 1000.0

        # Convert numpy types to Python types for msgpack serialization
        result_data = convert_numpy_types(result_data)

        # Add execution result as ToolMessage
        messages = state.get("messages", [])
        execution_msg = ToolMessage(
            content=f"Query executed successfully. Returned {len(result_data)} rows in {execution_time_ms:.2f}ms",
            tool_call_id=str(uuid.uuid4()),
        )

        return {
            "execution_result": result_data,
            "execution_error": "",
            "execution_time_ms": execution_time_ms,
            "final_query": sql_to_execute,  # Store the cleaned SQL that was actually executed ̰
            "messages": messages + [execution_msg],
        }

    except SQLAlchemyError as e:
        error_msg = str(e.orig) if hasattr(e, "orig") else str(e)

        # Add error message to history
        messages = state.get("messages", [])
        error_ai_msg = AIMessage(content=f"SQL execution error: {error_msg}")

        return {
            "execution_error": error_msg,
            "execution_result": None,
            "execution_time_ms": 0.0,
            "messages": messages + [error_ai_msg],
        }
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"

        # Add error message to history
        messages = state.get("messages", [])
        error_ai_msg = AIMessage(content=f"Unexpected error: {error_msg}")

        return {
            "execution_error": error_msg,
            "execution_result": None,
            "execution_time_ms": 0.0,
            "messages": messages + [error_ai_msg],
        }


def execution_check(state: FinalState):
    """Check if query execution succeeded or needs retry"""
    MAX_RETRIES = 3

    if state.get("execution_error") and state["execution_error"].strip():
        retry_count = state.get("retry_count", 0)

        if retry_count < MAX_RETRIES:
            return "retry"
        else:
            return "failed"
    else:
        return "success"


# ============================================================================
# NEW NODES: Qdrant Integration and Caching
# ============================================================================


def similarity_checker(
    state: FinalState,
) -> Command[Literal["query_executor", "query_generator", "router"]]:
    """
    Smart cache handler with 3-way routing using LangGraph Command:

    Case 1: Single perfect match (score > 0.95) → Jump to query_executor (re-execute with cached SQL)
    Case 2: Multiple matches OR good match (0.80-0.95) → Jump to query_generator (enhance with context)
    Case 3: No match (< 0.80) → Continue to router (normal flow)
    """
    try:
        query = state.get("user_query", "")
        router_out = state.get("router_out", [])

        # Initialize query_id for tracking
        query_id = str(uuid.uuid4())
        print(f"\n🔍 Similarity Checker Invoked for Query: {query}")
        print(f"\n🔍 Smart Cache Check (3-way routing)...")

        # Search for similar queries
        qdrant_service = get_qdrant_service()
        similar_queries = qdrant_service.search_similar(
            query_text=query,
            router_out=None,  # Broader search initially
            top_k=3,
            score_threshold=0.80,
        )

        if not similar_queries:
            # Case 3: No match - normal flow
            print("❌ No similar queries found (< 0.80 similarity)")
            print("   → Routing to: router (normal workflow)")
            return Command(
                update={
                    "original_query": query,  # Preserve original query for Qdrant storage
                    "similar_query_found": False,
                    "similar_query_score": 0.0,
                    "from_cache": False,
                    "query_id": query_id,
                    "cache_route_taken": "case3_router",
                    "messages": [
                        HumanMessage(content=query)
                    ],  # Track user query in message history
                },
                goto="router",
            )

        # Get best match
        best_match, best_score = similar_queries[0]
        num_matches = len(similar_queries)

        print(
            f"📊 Found {num_matches} similar {'query' if num_matches == 1 else 'queries'}"
        )
        print(
            f"   Best match: {best_match.get('user_query', '')[:100]}... (score: {best_score:.4f})"
        )

        # Case 1: Perfect match (score > 0.95) - re-execute with cached SQL
        # Check best_score FIRST, regardless of number of matches
        if best_score > 0.95:
            cached_sql = best_match.get("sql_query", "")
            print(f"✅ CASE 1: Perfect match (score > 0.95)")
            print(
                f"   → Routing to: query_executor (re-execute cached SQL for fresh data)"
            )
            print(f"   SQL: {cached_sql[:80]}...")

            return Command(
                update={
                    "original_query": query,  # Preserve original query for Qdrant storage
                    "user_query": query,  # Set user_query as well
                    "final_query": cached_sql,
                    "router_out": best_match.get(
                        "router_out", []
                    ),  # Get entities from cache
                    "from_cache": False,  # Re-executing, not using cached result
                    "similar_query_found": True,
                    "similar_query_score": float(best_score),
                    "query_id": query_id,
                    "cached_sql": cached_sql,
                    "cache_route_taken": "case1_executor",
                    "messages": [
                        HumanMessage(content=query)
                    ],  # Track user query in message history
                },
                goto="query_executor",
            )

        # Case 2: Multiple matches OR good match (0.80-0.95) - enhance with context
        elif num_matches >= 1 and best_score >= 0.80:
            print(
                f"✅ CASE 2: {'Multiple matches' if num_matches > 1 else 'Good match'} (0.80-0.95 similarity)"
            )
            print(
                f"   → Routing to: query_generator (enhance with cached context)"
            )

            # Build enhanced context from similar queries
            enhanced_query = build_enhanced_context(similar_queries, query)
            columns_str = extract_columns_from_cache(similar_queries)
            filters = extract_filters_from_cache(similar_queries)

            # Extract router_out from cached queries (for bypassing router)
            router_entities = best_match.get("router_out", [])

            print(
                f"   References: {num_matches} similar {'query' if num_matches == 1 else 'queries'}"
            )
            print(f"   Entities: {router_entities}")

            return Command(
                update={
                    "original_query": query,  # Preserve original query for Qdrant storage
                    "user_query": enhanced_query,  # Enhanced with references for LLM
                    "filtered_col": columns_str,
                    "fuzz_match": filters,
                    "router_out": router_entities,  # Bypass router with cached entities
                    "from_cache": False,
                    "similar_query_found": True,
                    "similar_query_score": float(best_score),
                    "query_id": query_id,
                    "cache_route_taken": "case2_generator",
                    "messages": [
                        HumanMessage(content=query)
                    ],  # Track user query in message history
                },
                goto="query_generator",
            )

    except Exception as e:
        print(f"⚠️  Error in similarity checker: {str(e)}")
        import traceback

        traceback.print_exc()
        # Fallback to normal flow
        return Command(
            update={
                "similar_query_found": False,
                "similar_query_score": 0.0,
                "from_cache": False,
                "query_id": str(uuid.uuid4()),
                "cache_route_taken": "case3_router",  # Error fallback
            },
            goto="router",
        )


# OLD CACHE LOGIC REMOVED - Now using Command-based 3-way routing in similarity_checker


def store_to_qdrant(state: FinalState):
    """
    Store successful query and results to Qdrant
    Only called when query execution is successful
    """
    try:
        # Don't store if result came from cache
        if state.get("from_cache", False):
            print("⏭️  Skipping Qdrant storage (result from cache)")
            return {"stored_to_qdrant": False}

        # Don't store if this is a perfect match (score = 1.0) - already exists in Qdrant
        similar_query_score = state.get("similar_query_score", 0.0)
        if (
            similar_query_score >= 0.99
        ):  # Using 0.99 to account for floating point precision
            print(
                f"⏭️  Skipping Qdrant storage (perfect match already exists, score: {similar_query_score:.4f})"
            )
            return {"stored_to_qdrant": False}

        query_id = state.get("query_id", str(uuid.uuid4()))
        # Use original_query if available (Case 2 cache routing), otherwise user_query
        user_query = state.get("original_query") or state.get("user_query", "")
        router_out = state.get("router_out", [])
        sql_query = state.get("final_query", "")
        # NOTE: execution_result removed - we never use cached results, always re-execute SQL
        execution_time_ms = float(
            state.get("execution_time_ms", 0.0)
        )  # Ensure it's Python float
        retry_count = int(
            state.get("retry_count", 0)
        )  # Ensure it's Python int

        # Extract columns and filters from state
        columns_used = []
        if state.get("campaign_out"):
            campaign_data = state["campaign_out"]
            if (
                isinstance(campaign_data, dict)
                and "column_extract" in campaign_data
            ):
                columns_used.extend(campaign_data["column_extract"])

        if state.get("line_item_out"):
            line_item_data = state["line_item_out"]
            if (
                isinstance(line_item_data, dict)
                and "column_extract" in line_item_data
            ):
                columns_used.extend(line_item_data["column_extract"])

        if state.get("lead_out"):
            lead_data = state["lead_out"]
            if isinstance(lead_data, dict) and "column_extract" in lead_data:
                columns_used.extend(lead_data["column_extract"])

        filters = state.get("fuzz_match", [])

        print(f"\n💾 Storing successful query to Qdrant...")
        print(f"   Query ID: {query_id}")
        print(f"   Entities: {router_out}")
        print(f"   SQL (first 100 chars): {sql_query[:100]}...")

        # Store to Qdrant (NOTE: execution_result removed - we always re-execute SQL, never return cached results)
        qdrant_service = get_qdrant_service()
        success = qdrant_service.store_query(
            query_id=query_id,
            user_query=user_query,
            clarified_query=user_query,  # Use user_query (already reformulated after clarification)
            router_out=router_out,
            columns_used=columns_used,
            filters=filters,
            sql_query=sql_query,
            execution_result=[],  # Empty list - we never use cached results
            execution_time_ms=execution_time_ms,
            retry_count=retry_count,
        )

        if success:
            print("✅ Query stored to Qdrant successfully")
        else:
            print("⚠️  Failed to store query to Qdrant")

        return {"stored_to_qdrant": success, "query_id": query_id}

    except Exception as e:
        print(f"❌ Error storing to Qdrant: {str(e)}")
        return {
            "stored_to_qdrant": False,
            "query_id": state.get("query_id", str(uuid.uuid4())),
        }


# Build the graph
def build_graph():
    """Build and compile the graph with Qdrant caching and checkpointing"""
    builder_final = StateGraph(FinalState)

    # Add ambiguity resolution nodes
    builder_final.add_node("ambiguity_resolver", ambiguity_resolver)

    # Add Qdrant caching nodes
    builder_final.add_node("similarity_checker", similarity_checker)
    builder_final.add_node("store_to_qdrant", store_to_qdrant)

    # Add existing nodes
    builder_final.add_node("router", router)
    builder_final.add_node("campaigns", campaign)
    builder_final.add_node("line_items", line_item)
    builder_final.add_node("leads", lead)
    builder_final.add_node("filter_check", filter_check)
    builder_final.add_node("fuzz_filter", fuzz_match)
    builder_final.add_node("query_generator", query_generation)
    builder_final.add_node("query_validation", query_validation)
    builder_final.add_node("query_executor", query_executor)

    # NEW FLOW: START → ambiguity_resolver → similarity_checker
    builder_final.add_edge(START, "ambiguity_resolver")

    builder_final.add_conditional_edges(
        "ambiguity_resolver",
        ambiguity_check,
        {
            "clear": "similarity_checker",  # CHANGED: Go to similarity_checker instead of router
            "needs_clarification": END,  # Return for user input
            "proceed_anyway": "similarity_checker",  # CHANGED: Also check cache after retries
        },
    )

    # NEW: similarity_checker now uses Command for 3-way routing
    # No conditional edge needed - Command handles routing internally
    # Routes to: query_executor (perfect match) | query_generator (good match) | router (no match)

    # Existing flow continues from router
    builder_final.add_conditional_edges(
        "router", route_request, ["campaigns", "line_items", "leads"]
    )

    builder_final.add_edge("campaigns", "filter_check")
    builder_final.add_edge("line_items", "filter_check")
    builder_final.add_edge("leads", "filter_check")

    builder_final.add_conditional_edges(
        "filter_check",
        filter_condition,
        {"no": "query_generator", "yes": "fuzz_filter"},
    )

    builder_final.add_edge("fuzz_filter", "query_generator")
    builder_final.add_edge("query_generator", "query_validation")
    builder_final.add_edge("query_validation", "query_executor")

    # UPDATED: Query executor conditional edges
    builder_final.add_conditional_edges(
        "query_executor",
        execution_check,
        {
            "success": "store_to_qdrant",  # CHANGED: Store to Qdrant on success
            "retry": "query_generator",
            "failed": END,
        },
    )

    # NEW: Store to Qdrant then END
    builder_final.add_edge("store_to_qdrant", END)

    # Add checkpointing with MemorySaver
    memory = MemorySaver()

    return builder_final.compile(checkpointer=memory)


# Global graph instance
graph_main = build_graph()


# Simplified API for Streamlit
def process_query(query: str, mode: str = "production", thread_id: str = None):
    """
    Process a user query

    Args:
        query: User's natural language query
        mode: Execution mode ("production" or "debug")
        thread_id: Optional thread ID for conversation checkpointing

    Returns: dict with status, data, and type
    """
    try:
        # Prepare config with thread_id for checkpointing
        config = (
            {"configurable": {"thread_id": thread_id}} if thread_id else None
        )

        result = graph_main.invoke(
            {"user_query": query, "user_input_mode": mode}, config=config
        )

        # Convert all numpy types in result to Python types for serialization
        result = convert_numpy_types(result)

        # Check if ambiguity was detected
        if result.get("is_ambiguous") and result.get("waiting_for_user_input"):
            return {
                "status": "needs_clarification",
                "ambiguity_result": result["ambiguity_result"],
                "ui_response": result["ui_response"],
                "original_query": result["original_query"],
            }

        # Check execution result
        if result.get("execution_error"):
            return {"status": "error", "message": result["execution_error"]}

        if result.get("execution_result"):
            return {
                "status": "success",
                "data": result["execution_result"],
                "sql_query": result.get("final_query", ""),
                "query": result.get("user_query"),
                "query_id": result.get("query_id", ""),
                "from_cache": result.get("from_cache", False),
            }

        return {
            "status": "success",
            "data": [],
            "message": "Query executed but returned no results",
            "query_id": result.get("query_id", ""),
            "from_cache": result.get("from_cache", False),
        }

    except Exception as e:
        print(traceback.format_exc())
        return {
            "status": "error",
            "message": f"Error processing query: {str(e)}",
        }


# ============================================================================
# Production API Methods
# ============================================================================


def unified_query_api(
    query: str, thread_id: str = None, clarification_context: dict = None
) -> Dict[str, Any]:
    """
    UNIFIED Production API - Single endpoint for all query operations

    This is the ONLY method you need to call from your API. It handles:
    - New queries
    - Clarification responses
    - Query execution
    - Error handling
    - Caching

    The LangGraph workflow automatically routes between execution and clarification.

    Args:
        query (str): User's natural language query
        thread_id (str, optional): Session ID for conversation tracking.
                                   Auto-generated if not provided.
        clarification_context (dict, optional): If user is responding to clarification,
                                               pass the previous response here with
                                               'selected_option_id' added.

    Returns:
        dict: Unified response structure

        SUCCESS:
        {
            "status": "success",
            "query_id": str,
            "query": str,
            "sql": str,
            "data": List[Dict],
            "metadata": {
                "from_cache": bool,
                "cache_score": float,
                "execution_time_ms": float,
                "result_count": int,
                "entities": List[str],
                "thread_id": str
            }
        }

        CLARIFICATION NEEDED:
        {
            "status": "needs_clarification",
            "query_id": str,
            "query": str,
            "reason": str,
            "ambiguity_type": str,
            "clarification_options": [
                {
                    "option_id": int,
                    "kpi_name": str,
                    "reformulated_query": str,
                    "description": str,
                    "similarity_score": float
                }
            ],
            "metadata": {
                "thread_id": str
            }
        }

        ERROR:
        {
            "status": "error",
            "query_id": str,
            "query": str,
            "error": str,
            "error_type": str,
            "metadata": {
                "thread_id": str
            }
        }

    Example Usage (New Query):
        response = unified_query_api("What is the total budget?")

        if response["status"] == "success":
            data = response["data"]

        elif response["status"] == "needs_clarification":
            # Show options to user, get selection
            # Then call again with clarification
            pass

    Example Usage (Clarification Response):
        # User selects option 0 from previous clarification
        clarification_response = previous_response.copy()
        clarification_response['selected_option_id'] = 0

        response = unified_query_api(
            query="Show me performance",  # Original query
            thread_id=previous_response["metadata"]["thread_id"],
            clarification_context=clarification_response
        )
    """
    try:
        # Generate thread_id if not provided
        if not thread_id:
            thread_id = str(uuid.uuid4())

        # Check if this is a clarification response
        if (
            clarification_context
            and "selected_option_id" in clarification_context
        ):
            # User is responding to clarification
            selected_option_id = clarification_context["selected_option_id"]
            clarification_options = clarification_context.get(
                "clarification_options", []
            )

            if selected_option_id < len(clarification_options):
                # User selected a clarification option
                selected = clarification_options[selected_option_id]
                query = selected["reformulated_query"]
            elif selected_option_id == len(clarification_options):
                # User chose to continue with original query
                query = clarification_context.get("query", query)
            else:
                # Invalid option
                return {
                    "status": "error",
                    "query_id": str(uuid.uuid4()),
                    "query": query,
                    "error": f"Invalid option_id: {selected_option_id}",
                    "error_type": "validation",
                    "metadata": {"thread_id": thread_id},
                }

        # Execute query through LangGraph workflow
        query_id = str(uuid.uuid4())
        config = {"configurable": {"thread_id": thread_id}}

        # Build initial state
        initial_state = {
            "user_query": query,
            "original_query": query,  # Always preserve original query for Qdrant storage
            "user_input_mode": "production",
            # NOTE: messages field intentionally omitted - similarity_checker node adds HumanMessage
        }

        # If processing clarification, skip ambiguity check
        if (
            clarification_context
            and "selected_option_id" in clarification_context
        ):
            initial_state["skip_ambiguity_check"] = True

        result = graph_main.invoke(initial_state, config=config)

        # Convert numpy types for JSON serialization
        result = convert_numpy_types(result)
        query_id = result.get("query_id", query_id)

        # Route response based on workflow output
        # Case 1: Needs clarification
        if result.get("is_ambiguous") and result.get("waiting_for_user_input"):
            ambiguity_result = result.get("ambiguity_result", {})
            clarification_options = ambiguity_result.get(
                "clarification_options", []
            )

            formatted_options = []
            for idx, option in enumerate(clarification_options):
                formatted_options.append(
                    {
                        "option_id": idx,
                        "kpi_name": option.get("kpi_name", ""),
                        "reformulated_query": option.get(
                            "reformulated_query", ""
                        ),
                        "description": option.get("description", ""),
                        "similarity_score": option.get(
                            "similarity_score", 0.0
                        ),
                    }
                )

            return {
                "status": "needs_clarification",
                "query_id": query_id,
                "query": query,
                "reason": ambiguity_result.get("reason", "Query is ambiguous"),
                "ambiguity_type": ambiguity_result.get(
                    "ambiguity_type", "vague"
                ),
                "clarification_options": formatted_options,
                "metadata": {"thread_id": thread_id},
            }

        # Case 2: Execution error
        if result.get("execution_error"):
            return {
                "status": "error",
                "query_id": query_id,
                "query": query,
                "error": result["execution_error"],
                "error_type": "execution",
                "metadata": {"thread_id": thread_id},
            }

        # Case 3: Success
        if result.get("execution_result") is not None:
            execution_result = result.get("execution_result", [])

            return {
                "status": "success",
                "query_id": query_id,
                "query": query,
                "sql": result.get("final_query", ""),
                "data": execution_result,
                "metadata": {
                    "from_cache": result.get("from_cache", False),
                    "cache_score": result.get("similar_query_score", 0.0),
                    "execution_time_ms": result.get("execution_time_ms", 0.0),
                    "result_count": len(execution_result),
                    "entities": result.get("router_out", []),
                    "thread_id": thread_id,
                },
            }

        # Case 4: Unexpected state
        return {
            "status": "error",
            "query_id": query_id,
            "query": query,
            "error": "Query processing completed but produced no output",
            "error_type": "system",
            "metadata": {"thread_id": thread_id},
        }

    except Exception as e:
        import traceback

        return {
            "status": "error",
            "query_id": (
                query_id if "query_id" in locals() else str(uuid.uuid4())
            ),
            "query": query,
            "error": str(e),
            "error_type": "system",
            "error_trace": traceback.format_exc(),
            "metadata": {"thread_id": thread_id if thread_id else "unknown"},
        }


def submit_feedback_api(query_id: str, feedback: str) -> Dict[str, Any]:
    """
    Submit user feedback for a query result

    Args:
        query_id (str): The query_id from the query response
        feedback (str): Either "thumbs_up" or "thumbs_down"

    Returns:
        dict: Feedback submission result
    """
    try:
        if feedback not in ["thumbs_up", "thumbs_down"]:
            return {
                "status": "error",
                "message": f"Invalid feedback value: {feedback}",
                "query_id": query_id,
                "feedback": feedback,
            }

        qdrant_service = get_qdrant_service()
        success = qdrant_service.update_feedback(query_id, feedback)

        if success:
            return {
                "status": "success",
                "message": "Feedback recorded successfully",
                "query_id": query_id,
                "feedback": feedback,
            }
        else:
            return {
                "status": "error",
                "message": "Failed to record feedback",
                "query_id": query_id,
                "feedback": feedback,
            }

    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "query_id": query_id,
            "feedback": feedback,
        }


# ============================================================================
# DEPRECATED: Legacy API Methods (Use unified_query_api instead)
# ============================================================================


def execute_query_api(
    query: str, thread_id: str = None, mode: str = "production"
) -> Dict[str, Any]:
    """
    Production-ready method for API integration

    This method provides a clean interface for REST APIs (FastAPI, Flask, etc.)
    with comprehensive response metadata and error handling.

    Args:
        query (str): Natural language query from the user
        thread_id (str, optional): Session/conversation ID for checkpointing.
                                   If None, a new session is created.
        mode (str): Execution mode - "production" (default) or "debug"

    Returns:
        dict: Response with the following structure:

        SUCCESS RESPONSE:
        {
            "status": "success",
            "query_id": str,                    # Unique query identifier
            "query": str,                       # Original user query
            "sql": str,                         # Generated SQL (cleaned)
            "data": List[Dict],                 # Query results
            "metadata": {
                "from_cache": bool,             # Whether result came from cache
                "cache_score": float,           # Similarity score if cached (0.0 if not)
                "execution_time_ms": float,     # Execution time in milliseconds
                "result_count": int,            # Number of rows returned
                "entities": List[str],          # Entities used (campaigns/leads/line_items)
                "thread_id": str               # Session ID for conversation tracking
            }
        }

        CLARIFICATION NEEDED RESPONSE:
        {
            "status": "needs_clarification",
            "query_id": str,
            "query": str,
            "reason": str,                      # Why clarification is needed
            "ambiguity_type": str,              # Type: vague, multiple_metrics, unclear_intent
            "clarification_options": [          # List of clarification options
                {
                    "option_id": int,           # Index to use when submitting clarification
                    "kpi_name": str,
                    "reformulated_query": str,
                    "description": str,
                    "similarity_score": float
                }
            ],
            "metadata": {
                "thread_id": str
            }
        }

        ERROR RESPONSE:
        {
            "status": "error",
            "query_id": str,
            "query": str,
            "error": str,                       # Error message
            "error_type": str,                  # Type: validation, execution, system
            "metadata": {
                "thread_id": str
            }
        }

    Example Usage:
        # Simple query
        response = execute_query_api("What is the total budget?")

        # With session tracking
        response = execute_query_api("Show me campaigns", thread_id="user-session-123")

        # Access results
        if response["status"] == "success":
            data = response["data"]
            sql = response["sql"]
            cached = response["metadata"]["from_cache"]
    """
    try:
        # Generate thread_id if not provided
        if not thread_id:
            thread_id = str(uuid.uuid4())

        # Generate query_id for tracking
        query_id = str(uuid.uuid4())

        # Prepare config with thread_id for checkpointing
        config = {"configurable": {"thread_id": thread_id}}

        # Invoke the graph workflow
        result = graph_main.invoke(
            {"user_query": query, "user_input_mode": mode}, config=config
        )

        # Convert all numpy types to Python types for JSON serialization
        result = convert_numpy_types(result)

        # Extract query_id from result (generated during workflow)
        query_id = result.get("query_id", query_id)

        # Handle ambiguity - needs clarification
        if result.get("is_ambiguous") and result.get("waiting_for_user_input"):
            ambiguity_result = result.get("ambiguity_result", {})
            clarification_options = ambiguity_result.get(
                "clarification_options", []
            )

            # Format clarification options for API
            formatted_options = []
            for idx, option in enumerate(clarification_options):
                formatted_options.append(
                    {
                        "option_id": idx,
                        "kpi_name": option.get("kpi_name", ""),
                        "reformulated_query": option.get(
                            "reformulated_query", ""
                        ),
                        "description": option.get("description", ""),
                        "similarity_score": option.get(
                            "similarity_score", 0.0
                        ),
                    }
                )

            return {
                "status": "needs_clarification",
                "query_id": query_id,
                "query": query,
                "reason": ambiguity_result.get("reason", "Query is ambiguous"),
                "ambiguity_type": ambiguity_result.get(
                    "ambiguity_type", "vague"
                ),
                "clarification_options": formatted_options,
                "metadata": {"thread_id": thread_id},
            }

        # Handle execution error
        if result.get("execution_error"):
            return {
                "status": "error",
                "query_id": query_id,
                "query": query,
                "error": result["execution_error"],
                "error_type": "execution",
                "metadata": {"thread_id": thread_id},
            }

        # Handle successful execution
        if result.get("execution_result") is not None:
            execution_result = result.get("execution_result", [])

            return {
                "status": "success",
                "query_id": query_id,
                "query": query,
                "sql": result.get("final_query", ""),
                "data": execution_result,
                "metadata": {
                    "from_cache": result.get("from_cache", False),
                    "cache_score": result.get("similar_query_score", 0.0),
                    "execution_time_ms": result.get("execution_time_ms", 0.0),
                    "result_count": len(execution_result),
                    "entities": result.get("router_out", []),
                    "thread_id": thread_id,
                },
            }

        # Unexpected case - no error but no results
        return {
            "status": "error",
            "query_id": query_id,
            "query": query,
            "error": "Query processing completed but produced no output",
            "error_type": "system",
            "metadata": {"thread_id": thread_id},
        }

    except Exception as e:
        # System error - unexpected exception
        import traceback

        error_trace = traceback.format_exc()

        return {
            "status": "error",
            "query_id": (
                query_id if "query_id" in locals() else str(uuid.uuid4())
            ),
            "query": query,
            "error": str(e),
            "error_type": "system",
            "error_trace": error_trace if mode == "debug" else None,
            "metadata": {"thread_id": thread_id if thread_id else "unknown"},
        }


def submit_clarification_api(
    original_query: str,
    ambiguity_result: dict,
    selected_option_id: int,
    thread_id: str,
) -> Dict[str, Any]:
    """
    Submit user's clarification selection (for API use)

    Use this method after receiving a "needs_clarification" response
    from execute_query_api().

    Args:
        original_query (str): The original user query
        ambiguity_result (dict): The ambiguity_result from the clarification response
        selected_option_id (int): The option_id the user selected (from clarification_options)
        thread_id (str): The thread_id from the clarification response

    Returns:
        dict: Same response structure as execute_query_api()

    Example Usage:
        # Step 1: Initial query returns clarification needed
        response = execute_query_api("Show me performance")

        # Step 2: User selects option 0 (first clarification option)
        clarified_response = submit_clarification_api(
            original_query=response["query"],
            ambiguity_result=response,  # Pass the entire response
            selected_option_id=0,
            thread_id=response["metadata"]["thread_id"]
        )
    """
    try:
        # Extract clarification options from the API response format
        if "clarification_options" in ambiguity_result:
            # API format - convert back to internal format
            clarification_options = [
                {
                    "reformulated_query": opt["reformulated_query"],
                    "kpi_name": opt["kpi_name"],
                    "description": opt["description"],
                    "similarity_score": opt["similarity_score"],
                }
                for opt in ambiguity_result["clarification_options"]
            ]

            internal_ambiguity_result = {
                "clarification_options": clarification_options,
                "reason": ambiguity_result.get("reason", ""),
                "ambiguity_type": ambiguity_result.get(
                    "ambiguity_type", "vague"
                ),
            }
        else:
            # Already in internal format
            internal_ambiguity_result = ambiguity_result

        # Process the clarification using the internal method
        clarification_options = internal_ambiguity_result.get(
            "clarification_options", []
        )

        if selected_option_id < len(clarification_options):
            # User selected a clarification
            selected = clarification_options[selected_option_id]
            new_query = selected["reformulated_query"]

            # Process the clarified query
            return execute_query_api(new_query, thread_id=thread_id)

        elif selected_option_id == len(clarification_options):
            # Continue with original query
            return execute_query_api(original_query, thread_id=thread_id)

        else:
            # Invalid option_id
            return {
                "status": "error",
                "query_id": str(uuid.uuid4()),
                "query": original_query,
                "error": f"Invalid option_id: {selected_option_id}. Must be 0-{len(clarification_options)}",
                "error_type": "validation",
                "metadata": {"thread_id": thread_id},
            }

    except Exception as e:
        return {
            "status": "error",
            "query_id": str(uuid.uuid4()),
            "query": original_query,
            "error": str(e),
            "error_type": "system",
            "metadata": {"thread_id": thread_id},
        }


def submit_feedback_api(query_id: str, feedback: str) -> Dict[str, Any]:
    """
    Submit user feedback for a query result (for API use)

    Args:
        query_id (str): The query_id from the query response
        feedback (str): Either "thumbs_up" or "thumbs_down"

    Returns:
        dict: Feedback submission result
        {
            "status": "success" | "error",
            "message": str,
            "query_id": str,
            "feedback": str
        }

    Example Usage:
        # After receiving successful query response
        feedback_response = submit_feedback_api(
            query_id=response["query_id"],
            feedback="thumbs_up"
        )
    """
    try:
        # Validate feedback value
        if feedback not in ["thumbs_up", "thumbs_down"]:
            return {
                "status": "error",
                "message": f"Invalid feedback value: {feedback}. Must be 'thumbs_up' or 'thumbs_down'",
                "query_id": query_id,
                "feedback": feedback,
            }

        # Update feedback in Qdrant
        qdrant_service = get_qdrant_service()
        success = qdrant_service.update_feedback(query_id, feedback)

        if success:
            return {
                "status": "success",
                "message": "Feedback recorded successfully",
                "query_id": query_id,
                "feedback": feedback,
            }
        else:
            return {
                "status": "error",
                "message": "Failed to record feedback. Query may not exist in cache.",
                "query_id": query_id,
                "feedback": feedback,
            }

    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "query_id": query_id,
            "feedback": feedback,
        }


# ============================================================================
# Streamlit Compatibility Methods (Keep for backward compatibility)
# ============================================================================


def process_clarification(
    original_query: str,
    ambiguity_result: dict,
    selected_option_idx: int,
    thread_id: str = None,
):
    """
    Process user's clarification selection

    Args:
        original_query: The original user query
        ambiguity_result: Ambiguity detection result
        selected_option_idx: Index of user's selection
        thread_id: Optional thread ID for conversation checkpointing
    """
    clarification_options = ambiguity_result.get("clarification_options", [])

    if selected_option_idx < len(clarification_options):
        # User selected a clarification
        selected = clarification_options[selected_option_idx]
        new_query = selected["reformulated_query"]

        # Process the clarified query
        return process_query(new_query, thread_id=thread_id)

    elif selected_option_idx == len(clarification_options):
        # Continue with original
        return process_query(original_query, thread_id=thread_id)

    elif selected_option_idx == len(clarification_options) + 1:
        # User wants to enter new query
        return {
            "status": "new_query_needed",
            "message": "Please enter a new query",
        }
