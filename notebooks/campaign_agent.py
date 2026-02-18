import os
import pickle
import re

from operator import add
from typing import Annotated, Any, Dict, List, TypedDict

from campaign_helper import *
from dotenv import load_dotenv
from groq import Groq
from IPython.display import Image
from langchain_anthropic import ChatAnthropic
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import (
    RunnableLambda,
    RunnableMap,
    RunnablePassthrough,
)
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph
from util import d_store


load_dotenv()

# Get the directory of this file
current_dir = os.path.dirname(os.path.abspath(__file__))
pickle_path = os.path.join(current_dir, "kb-trimmed-dzone-gpt-5.pkl")

with open(pickle_path, "rb") as f:
    loaded_dict = pickle.load(f)


def format_kpi_context(matched_kpis: List[Any]) -> str:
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


class overallstate(TypedDict):
    user_query: str
    table_lst: list[str]
    table_extract: Annotated[list[str], add]
    column_extract: Annotated[list[str], add]
    matched_kpis: List[Any]


def agent_subquestion(q, v, kpi_context=""):
    response = chain_subquestion.invoke(
        {"tables": v, "user_query": q, "kpi_context": kpi_context}
    ).replace("```", "")
    match = re.search(
        r"\[\s*\[.*?\]\s*(,\s*\[.*?\]\s*)*\]", response, re.DOTALL
    )
    if match:
        result = match.group(0)
    return result


def solve_subquestion(q, lst, kpi_context=""):
    final = []
    for tab in lst:
        desc = loaded_dict[tab][0]
        final.append([tab, desc])

    result_dict = {item[0]: item[1] for item in final}

    subquestion = agent_subquestion(q, str(result_dict), kpi_context)
    return subquestion


def agent_column_selection(mq, q, c, kpi_context=""):
    response = chain_column_extractor.invoke(
        {
            "columns": c,
            "query": q,
            "main_question": mq,
            "kpi_context": kpi_context,
        }
    ).replace("```", "")

    match = re.search(
        r"\[\s*\[.*?\]\s*(,\s*\[.*?\]\s*)*\]", response, re.DOTALL
    )
    if match:
        result = match.group(0)
    else:
        result = "[[]]"
    return result


def solve_column_selection(main_q, list_sub, kpi_context=""):
    final_col = []
    inter = []
    for tab in list_sub:
        if len(tab) == 0:
            continue
        table_name = tab[-1]
        questions = tab[:-1]
        columns = loaded_dict[table_name][1]
        out_column = agent_column_selection(
            main_q, questions, str(columns), kpi_context
        )
        trans_col = eval(out_column)

        for col_selec in trans_col:
            new_col = ["name of table:" + table_name] + col_selec
            inter.append(new_col)
        final_col.extend(inter)
    return final_col


def sq_node(state: overallstate):
    q = state["user_query"]
    lst = state["table_lst"]
    matched_kpis = state.get("matched_kpis", [])
    kpi_context = format_kpi_context(matched_kpis)

    o = solve_subquestion(q, lst, kpi_context)

    return {"table_extract": eval(o)}


def column_node(state: overallstate):
    subq = state["table_extract"]
    mq = state["user_query"]
    matched_kpis = state.get("matched_kpis", [])
    kpi_context = format_kpi_context(matched_kpis)

    o = solve_column_selection(mq, subq, kpi_context)
    return {"column_extract": o}


builder_final = StateGraph(overallstate)
builder_final.add_node("subquestion", sq_node)
builder_final.add_node("column_e", column_node)

builder_final.add_edge(START, "subquestion")
builder_final.add_edge("subquestion", "column_e")

builder_final.add_edge("column_e", END)
graph_final = builder_final.compile()
