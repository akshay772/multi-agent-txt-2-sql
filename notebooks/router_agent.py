from dotenv import load_dotenv
from groq import Groq
from kpi_dictionary import KPI_DICTIONARY
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import (
    RunnableLambda,
    RunnableMap,
    RunnablePassthrough,
)
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI


load_dotenv()


mixtral = "mixtral-8x7b-32768"
llama = "llama3-70b-8192"

# Alternative models (if needed):
# model = ChatGroq(temperature=0, model_name=llama)

model = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)


def _get_kpi_routing_context() -> str:
    """Generate KPI context showing which agents are needed for each KPI"""
    # Mapping from table names to agent names
    table_to_agent = {
        "dz_cs_campaigns": "campaigns",
        "dz_cs_line_items": "line items",
        "dz_cs_lead_line_item_status": "leads",
    }

    kpi_lines = []
    for kpi_data in KPI_DICTIONARY.values():
        # Get required agents from tables
        required_agents = set()
        for table_name in kpi_data.get("tables", {}).keys():
            if table_name in table_to_agent:
                required_agents.add(table_to_agent[table_name])

        if required_agents:
            agents_str = ", ".join(sorted(required_agents))
            kpi_lines.append(
                f"- {kpi_data['name']}: {kpi_data['definition']} "
                f"→ Requires: [{agents_str}]"
            )

    return "\n".join(kpi_lines)


# Generate KPI context once at module load
kpi_routing_context = _get_kpi_routing_context()


template = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are an intelligent router in a text-to-SQL system that understands the user question and
determines which agents might have the answer to the question based on agent description AND KPI requirements.
Multiple agents might answer a given user question. OUTPUT SHOULD BE IN FORM OF LIST OF strings.
Don't give any explanation or any other verbose in the output.
""",
        ),
        (
            "human",
            """
Below are descriptions of different agents.

campaigns agent: It contains all the details about campaigns including campaign identifiers, campaign name, status, billable leads count, total leads count, target dates, actual dates, budget, booked revenue, Salesforce opportunity details, payment terms, invoicing terms, delivery method, marketer information, and agency details.

line items agent: It contains details about line items within campaigns including line item identifiers, campaign links, line item name, status, target dates, actual dates, product type, pacing, billable leads, value-add leads, total leads, target cost per lead, target lead goal, supplier information, marketer information, delivery method, delivery days, opt-in requirements, custom questions, validation settings, and additional instructions.

leads agent: It contains all the details about leads including lead identifiers (tracking_id), contact information (first name, last name, email, phone, LinkedIn), company information (company name, domain, industry, employee size, revenue size), job details (job title, job function, job level), location information (country, state, city, postal code, address), verification status, opt-in status, and the complete workflow status for each lead associated with line items (contact research, marketing qualification, lead enrichment, quality audit, pacing, format for delivery, delivery status, client feedback, invoicing, payment). It also tracks custom questions/answers, asset downloads, email engagement, batch information, and return reasons.


**IMPORTANT - KPI FORMULAS AND REQUIRED AGENTS:**
The following KPIs have specific calculation requirements. When a user asks about these metrics, you MUST include ALL the agents listed:

{kpi_context}


STEP BY STEP TABLE SELECTION PROCESS:
1. First, check if the question relates to any KPI listed above. If yes, include ALL agents required by that KPI.
2. If the question mentions a specific campaign name, add 'campaigns' agent for filtering.
3. If the question mentions a specific line item, add 'line items' agent for filtering.
4. Split the remaining question into subquestions and match to agent descriptions.
5. Collect all agents into a list of strings.

Examples:
- "What is the actual spend?" → ['line items', 'leads'] (spent_actual KPI requires both)
- "What is the actual spend for campaign ABC?" → ['campaigns', 'line items', 'leads'] (KPI + campaign filter)
- "How many leads are pending?" → ['line items', 'leads'] (leads_pending KPI requires both)
- "Show campaign budget" → ['campaigns'] (budget is directly in campaigns)

User question:
{question}

     """,
        ),
    ]
)

# Fix the RunnableMap implementation
chain = (
    RunnableMap(
        {
            "question": lambda x: x["question"],
            "kpi_context": lambda _: kpi_routing_context,
        }
    )
    | template
    | model
    | StrOutputParser()
)


def agent_2(q):
    response = chain.invoke({"question": q}).replace("```", "")
    return response
