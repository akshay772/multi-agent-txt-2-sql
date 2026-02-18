"""
KPI Dictionary for Digitalzone Lead Generation Business
Based on Marketer_KPI_Calculation_DZ_V01.pdf specification
"""

KPI_DICTIONARY = {
    # =============================================================================
    # LEAD METRICS
    # =============================================================================
    "lead_goal_total": {
        "name": "Lead Goal Total",
        "definition": "The aggregate target number of leads within date period",
        "formula": "SUM(target_lead_goal) FROM dz_cs_line_items WHERE line_item_target_start_date BETWEEN start_date AND end_date",
        "category": "Lead Metrics",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "line_item_target_start_date",
                "line_item_id",
                "campaign_id",
            ]
        },
        "related_terms": [
            "target leads",
            "lead target",
            "goal leads",
            "lead objective",
            "expected leads",
            "total goal",
            "lead goal",
        ],
        "example_questions": [
            "What is the total lead goal?",
            "How many leads are we targeting?",
            "What's our lead target for this period?",
        ],
    },
    "leads_received": {
        "name": "Leads Received",
        "definition": "The total count of valid, published leads delivered to the organization during the period",
        "formula": "COUNT(tracking_id) FROM dz_cs_lead_line_item_status WHERE published_at IS NOT NULL AND published_at BETWEEN start_date AND end_date",
        "category": "Lead Metrics",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "leads delivered",
            "delivered leads",
            "received leads",
            "leads accepted",
            "how many leads received",
            "leads we got",
            "published leads",
        ],
        "example_questions": [
            "How many leads have been received?",
            "What's the total leads delivered?",
            "How many leads did we get this period?",
        ],
    },
    "leads_received_pct_change_week": {
        "name": "Leads Received % Change (Week)",
        "definition": "The week-over-week percentage change in leads received",
        "formula": "((current_week_received - prior_week_received) / prior_week_received) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "weekly change",
            "week over week",
            "WoW leads",
            "weekly leads trend",
            "leads weekly change",
        ],
        "example_questions": [
            "What is the week-over-week change in leads received?",
            "How did leads received change this week?",
            "Show me weekly leads trend",
        ],
    },
    "leads_received_pct_change_month": {
        "name": "Leads Received % Change (Month)",
        "definition": "The month-over-month percentage change in leads received",
        "formula": "((current_month_received - prior_month_received) / prior_month_received) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "monthly change",
            "month over month",
            "MoM leads",
            "monthly leads trend",
            "leads monthly change",
        ],
        "example_questions": [
            "What is the month-over-month change in leads received?",
            "How did leads received change this month?",
            "Show me monthly leads trend",
        ],
    },
    "leads_received_pct_change_quarter": {
        "name": "Leads Received % Change (Quarter)",
        "definition": "The quarter-over-quarter percentage change in leads received",
        "formula": "((current_quarter_received - prior_quarter_received) / prior_quarter_received) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "quarterly change",
            "quarter over quarter",
            "QoQ leads",
            "quarterly leads trend",
            "leads quarterly change",
        ],
        "example_questions": [
            "What is the quarter-over-quarter change in leads received?",
            "How did leads received change this quarter?",
            "Show me quarterly leads trend",
        ],
    },
    "leads_received_pct_change_year": {
        "name": "Leads Received % Change (Year)",
        "definition": "The year-over-year percentage change in leads received",
        "formula": "((current_year_received - prior_year_received) / prior_year_received) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "yearly change",
            "year over year",
            "YoY leads",
            "yearly leads trend",
            "leads yearly change",
            "annual change",
        ],
        "example_questions": [
            "What is the year-over-year change in leads received?",
            "How did leads received change this year?",
            "Show me yearly leads trend",
        ],
    },
    "leads_returned": {
        "name": "Leads Returned",
        "definition": "The total number of published leads returned",
        "formula": "COUNT(tracking_id) FROM dz_cs_lead_line_item_status WHERE returned_at IS NOT NULL AND returned_at BETWEEN start_date AND end_date",
        "category": "Lead Metrics",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "returned_at",
                "return_reason",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "rejected leads",
            "returned leads",
            "leads sent back",
            "bad leads",
            "quality rejected",
            "how many leads returned",
        ],
        "example_questions": [
            "How many leads were returned?",
            "What's the number of rejected leads?",
            "How many leads were sent back?",
        ],
    },
    "leads_returned_pct_change_week": {
        "name": "Leads Returned % Change (Week)",
        "definition": "Week-over-week percentage change in returned leads",
        "formula": "((current_week_returned - prior_week_returned) / prior_week_returned) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "returned_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "weekly returned change",
            "week over week returned",
            "WoW returned leads",
            "weekly return trend",
        ],
        "example_questions": [
            "What is the week-over-week change in returned leads?",
            "How did returned leads change this week?",
            "Show me weekly return trend",
        ],
    },
    "leads_returned_pct_change_month": {
        "name": "Leads Returned % Change (Month)",
        "definition": "Month-over-month percentage change in returned leads",
        "formula": "((current_month_returned - prior_month_returned) / prior_month_returned) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "returned_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "monthly returned change",
            "month over month returned",
            "MoM returned leads",
            "monthly return trend",
        ],
        "example_questions": [
            "What is the month-over-month change in returned leads?",
            "How did returned leads change this month?",
            "Show me monthly return trend",
        ],
    },
    "leads_returned_pct_change_quarter": {
        "name": "Leads Returned % Change (Quarter)",
        "definition": "Quarter-over-quarter percentage change in returned leads",
        "formula": "((current_quarter_returned - prior_quarter_returned) / prior_quarter_returned) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "returned_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "quarterly returned change",
            "quarter over quarter returned",
            "QoQ returned leads",
            "quarterly return trend",
        ],
        "example_questions": [
            "What is the quarter-over-quarter change in returned leads?",
            "How did returned leads change this quarter?",
            "Show me quarterly return trend",
        ],
    },
    "leads_returned_pct_change_year": {
        "name": "Leads Returned % Change (Year)",
        "definition": "Year-over-year percentage change in returned leads",
        "formula": "((current_year_returned - prior_year_returned) / prior_year_returned) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "returned_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "yearly returned change",
            "year over year returned",
            "YoY returned leads",
            "yearly return trend",
            "annual return change",
        ],
        "example_questions": [
            "What is the year-over-year change in returned leads?",
            "How did returned leads change this year?",
            "Show me yearly return trend",
        ],
    },
    "leads_pending": {
        "name": "Leads Pending",
        "definition": "The net leads still needed to meet goal",
        "formula": "lead_goal_total - (leads_received - leads_returned)",
        "category": "Lead Metrics",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "line_item_target_start_date",
            ],
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "returned_at",
                "lineitem_id",
            ],
        },
        "related_terms": [
            "pending leads",
            "leads needed",
            "remaining leads",
            "leads to go",
            "net leads needed",
            "leads still needed",
            "shortfall",
        ],
        "example_questions": [
            "How many leads are pending?",
            "How many leads do we still need?",
            "What's the remaining lead count to meet goal?",
        ],
    },
    "leads_pending_pct_change_week": {
        "name": "Leads Pending % Change (Week)",
        "definition": "Week-over-week percentage change in pending leads",
        "formula": "((current_week_net_pending - prior_week_net_pending) / prior_week_net_pending) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "line_item_target_start_date",
            ],
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "returned_at",
                "lineitem_id",
            ],
        },
        "related_terms": [
            "weekly pending change",
            "week over week pending",
            "WoW pending leads",
            "weekly pending trend",
        ],
        "example_questions": [
            "What is the week-over-week change in pending leads?",
            "How did pending leads change this week?",
            "Show me weekly pending trend",
        ],
    },
    "leads_pending_pct_change_month": {
        "name": "Leads Pending % Change (Month)",
        "definition": "Month-over-month percentage change in pending leads",
        "formula": "((current_month_net_pending - prior_month_net_pending) / prior_month_net_pending) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "line_item_target_start_date",
            ],
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "returned_at",
                "lineitem_id",
            ],
        },
        "related_terms": [
            "monthly pending change",
            "month over month pending",
            "MoM pending leads",
            "monthly pending trend",
        ],
        "example_questions": [
            "What is the month-over-month change in pending leads?",
            "How did pending leads change this month?",
            "Show me monthly pending trend",
        ],
    },
    "leads_pending_pct_change_quarter": {
        "name": "Leads Pending % Change (Quarter)",
        "definition": "Quarter-over-quarter percentage change in pending leads",
        "formula": "((current_quarter_net_pending - prior_quarter_net_pending) / prior_quarter_net_pending) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "line_item_target_start_date",
            ],
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "returned_at",
                "lineitem_id",
            ],
        },
        "related_terms": [
            "quarterly pending change",
            "quarter over quarter pending",
            "QoQ pending leads",
            "quarterly pending trend",
        ],
        "example_questions": [
            "What is the quarter-over-quarter change in pending leads?",
            "How did pending leads change this quarter?",
            "Show me quarterly pending trend",
        ],
    },
    "leads_pending_pct_change_year": {
        "name": "Leads Pending % Change (Year)",
        "definition": "Year-over-year percentage change in pending leads",
        "formula": "((current_year_net_pending - prior_year_net_pending) / prior_year_net_pending) * 100, rounded to 2 decimal places",
        "category": "Lead Metrics - Trends",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "line_item_target_start_date",
            ],
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "returned_at",
                "lineitem_id",
            ],
        },
        "related_terms": [
            "yearly pending change",
            "year over year pending",
            "YoY pending leads",
            "yearly pending trend",
            "annual pending change",
        ],
        "example_questions": [
            "What is the year-over-year change in pending leads?",
            "How did pending leads change this year?",
            "Show me yearly pending trend",
        ],
    },
    # =============================================================================
    # BUDGET METRICS
    # =============================================================================
    "budget_total": {
        "name": "Budget Total",
        "definition": "The total allocated budget for lead goals in the period (leads x cost per lead)",
        "formula": "SUM(target_lead_goal * target_cost_per_lead) FROM dz_cs_line_items WHERE line_item_target_start_date BETWEEN start_date AND end_date",
        "category": "Budget Metrics",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "target_cost_per_lead",
                "line_item_target_start_date",
                "line_item_id",
                "campaign_id",
            ]
        },
        "related_terms": [
            "total budget",
            "budget allocated",
            "total allocation",
            "campaign budget",
            "budget amount",
            "planned budget",
        ],
        "example_questions": [
            "What is the total budget?",
            "How much budget is allocated?",
            "What's our total campaign budget?",
        ],
    },
    "budget_total_pct_change_week": {
        "name": "Budget Total % Change (Week)",
        "definition": "Week-over-week percentage change in budgeted amount",
        "formula": "((current_week_budget - prior_week_budget) / prior_week_budget) * 100, rounded to 2 decimal places",
        "category": "Budget Metrics - Trends",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "target_cost_per_lead",
                "line_item_target_start_date",
            ]
        },
        "related_terms": [
            "weekly budget change",
            "week over week budget",
            "WoW budget",
            "weekly budget trend",
        ],
        "example_questions": [
            "What is the week-over-week change in budget?",
            "How did budget change this week?",
            "Show me weekly budget trend",
        ],
    },
    "budget_total_pct_change_month": {
        "name": "Budget Total % Change (Month)",
        "definition": "Month-over-month percentage change in budgeted amount",
        "formula": "((current_month_budget - prior_month_budget) / prior_month_budget) * 100, rounded to 2 decimal places",
        "category": "Budget Metrics - Trends",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "target_cost_per_lead",
                "line_item_target_start_date",
            ]
        },
        "related_terms": [
            "monthly budget change",
            "month over month budget",
            "MoM budget",
            "monthly budget trend",
        ],
        "example_questions": [
            "What is the month-over-month change in budget?",
            "How did budget change this month?",
            "Show me monthly budget trend",
        ],
    },
    "budget_total_pct_change_quarter": {
        "name": "Budget Total % Change (Quarter)",
        "definition": "Quarter-over-quarter percentage change in budgeted amount",
        "formula": "((current_quarter_budget - prior_quarter_budget) / prior_quarter_budget) * 100, rounded to 2 decimal places",
        "category": "Budget Metrics - Trends",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "target_cost_per_lead",
                "line_item_target_start_date",
            ]
        },
        "related_terms": [
            "quarterly budget change",
            "quarter over quarter budget",
            "QoQ budget",
            "quarterly budget trend",
        ],
        "example_questions": [
            "What is the quarter-over-quarter change in budget?",
            "How did budget change this quarter?",
            "Show me quarterly budget trend",
        ],
    },
    "budget_total_pct_change_year": {
        "name": "Budget Total % Change (Year)",
        "definition": "Year-over-year percentage change in budgeted amount",
        "formula": "((current_year_budget - prior_year_budget) / prior_year_budget) * 100, rounded to 2 decimal places",
        "category": "Budget Metrics - Trends",
        "tables": {
            "dz_cs_line_items": [
                "target_lead_goal",
                "target_cost_per_lead",
                "line_item_target_start_date",
            ]
        },
        "related_terms": [
            "yearly budget change",
            "year over year budget",
            "YoY budget",
            "yearly budget trend",
            "annual budget change",
        ],
        "example_questions": [
            "What is the year-over-year change in budget?",
            "How did budget change this year?",
            "Show me yearly budget trend",
        ],
    },
    "spent_actual": {
        "name": "Spent Actual",
        "definition": "The actual expenditure based on published leads multiplied by cost per lead",
        "formula": "SUM(COUNT(published_leads per line item) * target_cost_per_lead), rounded to 2 decimal places",
        "category": "Budget Metrics",
        "tables": {
            "dz_cs_line_items": ["target_cost_per_lead", "line_item_id"],
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "published_at",
                "lineitem_id",
            ],
        },
        "related_terms": [
            "actual spend",
            "money spent",
            "spent amount",
            "actual cost",
            "how much spent",
            "expenditure",
            "actual expenditure",
        ],
        "example_questions": [
            "How much have we spent?",
            "What's the actual spend?",
            "How much money was spent on leads?",
        ],
    },
    # =============================================================================
    # QUALITY & RISK METRICS
    # =============================================================================
    "return_reason_breakdown": {
        "name": "Return Reason Breakdown",
        "definition": "A categorized breakdown of returned leads by reason (e.g., invalid email, duplicates)",
        "formula": "COUNT(tracking_id) GROUP BY return_reason category (e.g., map 'invalid email' to 'Invalid Email')",
        "category": "Lead Quality Metrics",
        "tables": {
            "dz_cs_lead_line_item_status": [
                "tracking_id",
                "return_reason",
                "returned_at",
                "lineitem_id",
            ]
        },
        "related_terms": [
            "why returned",
            "rejection reasons",
            "return categories",
            "why rejected",
            "lead return reasons",
            "return breakdown",
        ],
        "example_questions": [
            "Why were leads returned?",
            "What are the return reasons?",
            "Show me rejection reason breakdown",
        ],
    },
    "at_risk": {
        "name": "At Risk",
        "definition": "A list of underperforming or stalled line items at risk of missing goals, including gaps, pacing risks, and timelines, for proactive intervention",
        "formula": "For each line item: Gap = (target_lead_goal - delivered_leads); Risk % = ((shortfall / expected_by_now) * 100) if behind; Days = (line_item_target_end_date - today) if positive, or overdue if negative",
        "category": "Risk Metrics",
        "tables": {
            "dz_cs_line_items": [
                "line_item_id",
                "name",
                "target_lead_goal",
                "billable_leads",
                "line_item_target_end_date",
                "line_item_target_start_date",
                "status",
            ]
        },
        "related_terms": [
            "at risk",
            "risk",
            "underperforming",
            "behind pacing",
            "missing goals",
            "stalled",
            "delivery risk",
            "at risk to deliver",
        ],
        "example_questions": [
            "Which line items are at risk?",
            "Show me at-risk campaigns",
            "What line items might miss their goals?",
        ],
    },
}


def get_all_kpis():
    """Return list of all KPI names"""
    return list(KPI_DICTIONARY.keys())


def get_kpi_by_name(kpi_name):
    """Get KPI details by name"""
    return KPI_DICTIONARY.get(kpi_name)


def get_kpis_by_category(category):
    """Get all KPIs in a specific category"""
    return {
        k: v for k, v in KPI_DICTIONARY.items() if v["category"] == category
    }


def search_kpis_by_term(search_term):
    """Search KPIs by related terms"""
    search_term = search_term.lower()
    matching_kpis = []

    for kpi_key, kpi_data in KPI_DICTIONARY.items():
        # Check in related terms
        if any(
            search_term in term.lower() for term in kpi_data["related_terms"]
        ):
            matching_kpis.append((kpi_key, kpi_data))
        # Check in name
        elif search_term in kpi_data["name"].lower():
            matching_kpis.append((kpi_key, kpi_data))
        # Check in definition
        elif search_term in kpi_data["definition"].lower():
            matching_kpis.append((kpi_key, kpi_data))

    return matching_kpis
