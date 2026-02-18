"""
Simple FastAPI Server - Single Unified Endpoint
Uses unified_query_api() to handle all query operations
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import sys
sys.path.insert(0, 'notebooks')

from graph_wrapper import unified_query_api, submit_feedback_api

app = FastAPI(title="Text-to-SQL API", version="1.0.0")


# ============================================================================
# Request Models
# ============================================================================

class QueryRequest(BaseModel):
    """Single unified request for all query operations"""
    query: str
    thread_id: Optional[str] = None
    clarification_context: Optional[Dict[str, Any]] = None

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "query": "What is the total budget?",
                    "thread_id": None,
                    "clarification_context": None
                },
                {
                    "query": "Show me performance",
                    "thread_id": "session-123",
                    "clarification_context": {
                        "selected_option_id": 0,
                        "clarification_options": [...],
                        "query": "Show me performance"
                    }
                }
            ]
        }


class FeedbackRequest(BaseModel):
    """Feedback submission request"""
    query_id: str
    feedback: str  # "thumbs_up" or "thumbs_down"


# ============================================================================
# API Endpoints
# ============================================================================

@app.post("/api/query")
async def execute_query(request: QueryRequest):
    """
    Unified endpoint for all query operations

    Handles:
    - New queries
    - Clarification responses
    - Query execution
    - Caching

    Returns:
    - Success response with data
    - Clarification needed response
    - Error response
    """
    try:
        response = unified_query_api(
            query=request.query,
            thread_id=request.thread_id,
            clarification_context=request.clarification_context
        )
        return response

    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "error_type": "system"
        }


@app.post("/api/feedback")
async def submit_feedback(request: FeedbackRequest):
    """Submit user feedback (thumbs up/down)"""
    try:
        response = submit_feedback_api(
            query_id=request.query_id,
            feedback=request.feedback
        )
        return response

    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "text-to-sql-api"}


@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "service": "Text-to-SQL API",
        "version": "1.0.0",
        "endpoints": {
            "query": "/api/query (POST)",
            "feedback": "/api/feedback (POST)",
            "health": "/health (GET)",
            "docs": "/docs (GET)"
        }
    }


# ============================================================================
# Usage Instructions
# ============================================================================

"""
To run this API server:

1. Install dependencies:
   pip install fastapi uvicorn

2. Start the server:
   uvicorn api_server:app --reload --port 8000

3. Access the API:
   - Swagger UI: http://localhost:8000/docs
   - ReDoc: http://localhost:8000/redoc
   - Health Check: http://localhost:8000/health

4. Example API Calls:

   # New Query
   curl -X POST "http://localhost:8000/api/query" \
     -H "Content-Type: application/json" \
     -d '{
       "query": "What is the total budget?",
       "thread_id": null,
       "clarification_context": null
     }'

   # Response to Clarification
   curl -X POST "http://localhost:8000/api/query" \
     -H "Content-Type: application/json" \
     -d '{
       "query": "Show me performance",
       "thread_id": "session-abc-123",
       "clarification_context": {
         "selected_option_id": 0,
         "clarification_options": [...],
         "query": "Show me performance"
       }
     }'

   # Submit Feedback
   curl -X POST "http://localhost:8000/api/feedback" \
     -H "Content-Type: application/json" \
     -d '{
       "query_id": "uuid-here",
       "feedback": "thumbs_up"
     }'

5. Frontend Integration Flow:

   Step 1: User enters query
   POST /api/query {
     "query": "Show me performance",
     "thread_id": null
   }

   Response (clarification needed):
   {
     "status": "needs_clarification",
     "query_id": "...",
     "clarification_options": [
       {"option_id": 0, "kpi_name": "Supplier Performance", ...},
       {"option_id": 1, "kpi_name": "At Risk to Deliver", ...}
     ],
     "metadata": {"thread_id": "session-123"}
   }

   Step 2: User selects option 0
   POST /api/query {
     "query": "Show me performance",
     "thread_id": "session-123",
     "clarification_context": {
       "selected_option_id": 0,
       "clarification_options": [...],
       "query": "Show me performance"
     }
   }

   Response (success):
   {
     "status": "success",
     "query_id": "...",
     "sql": "SELECT ...",
     "data": [...]
   }

   Step 3: User gives feedback
   POST /api/feedback {
     "query_id": "...",
     "feedback": "thumbs_up"
   }
"""

if __name__ == "__main__":
    import uvicorn
    print("="*70)
    print("  Starting Text-to-SQL API Server")
    print("="*70)
    print("\n  Swagger UI: http://localhost:8000/docs")
    print("  ReDoc: http://localhost:8000/redoc")
    print("  Health: http://localhost:8000/health\n")
    print("="*70)
    uvicorn.run(app, host="0.0.0.0", port=8000)
