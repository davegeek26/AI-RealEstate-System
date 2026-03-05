"""
FastAPI Real Estate CRM - Orchestrator uses MCP tools from external servers.

Prerequisites: Start all MCP servers before running this app:
  python mcp_servers/crm_server.py        # port 8001
  python mcp_servers/research_server.py   # port 8002
  python mcp_servers/scheduling_server.py # port 8003
  python mcp_servers/communication_server.py  # port 8004
"""
import json
import sqlite3
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from pydantic import BaseModel

load_dotenv()

SQL_DB_PATH = "real_estate_crm.db"
# Chat model; JSON shaping is enforced via prompt + manual parsing, not response_format
model = ChatOpenAI()

# MCP server URLs (ensure servers are running on these ports)
MCP_SERVERS = {
    "crm": {"transport": "http", "url": "http://localhost:8001/mcp"},
    "research": {"transport": "http", "url": "http://localhost:8002/mcp"},
    "scheduling": {"transport": "http", "url": "http://localhost:8003/mcp"},
    "communication": {"transport": "http", "url": "http://localhost:8004/mcp"},
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize MCP client and agent at startup."""
    mcp_client = MultiServerMCPClient(MCP_SERVERS)
    tools = await mcp_client.get_tools()
    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt="""You are the main coordinator for a real estate AI assistant.

You have tools for:
- CRM: create_or_update_client, get_client_profile, list_clients
- Research: search_zillow_listings, search_properties_for_client, search_company_policies
- Scheduling: check_availability, book_showing, view_calendar
- Communication: send_email, send_sms

WORKFLOW EXAMPLES:

1. "New buyer John Smith, budget 500k, needs 3 beds, Oak Hills"
   → Use create_or_update_client

2. "Show all customers" / "List my clients"
   → Use list_clients

3. "Update David Park - he now wants 3 bedrooms instead of 2"
   → Use create_or_update_client (same tool for updates)

4. "What does John Smith want?" / "Show me David's profile"
   → Use get_client_profile

5. "Find properties for John Smith"
   → Use search_properties_for_client

6. "Book showing at 123 Oak St tomorrow 2pm for John, send confirmation"
   → Use book_showing, then get_client_profile for email, then send_email

Be proactive and complete all parts of requests.

Respond ONLY with a valid JSON object. Use this shape: {"message": "your reply to the user here"}.
Use "message" for the main text the user sees. Do not include markdown or extra keys unless needed.""",
    )
    app.state.agent = agent
    app.state.mcp_client = mcp_client
    yield
    # Shutdown: no explicit cleanup needed for MCP client


app = FastAPI(lifespan=lifespan)


class QueryRequest(BaseModel):
    Querytext: str


origins = ["http://localhost:3000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/send-text")
async def recieve_text(request: Request, body: QueryRequest):
    """Process user query via orchestrator agent with MCP tools."""
    query_text = body.Querytext
    if not query_text:
        return {"AIresponse": "", "debug": {"calendar": [], "messages": []}}

    agent = request.app.state.agent
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": query_text}]}
    )
    final_answer = result["messages"][-1].content

    # Parse JSON so frontend always receives an object; fallback if model returns plain text
    try:
        ai_response_obj = json.loads(final_answer) if isinstance(final_answer, str) else final_answer
    except (json.JSONDecodeError, TypeError):
        ai_response_obj = {"message": final_answer or ""}

    return {
        "AIresponse": ai_response_obj,
        "debug": {
            "calendar": [],
            "messages": [],
        },
    }


@app.get("/system-state")
async def get_system_state():
    """Return system state. Note: calendar and messages live in MCP servers when using MCP architecture."""
    return {
        "calendar": [],
        "messages": [],
    }


def _row_to_client_dict(row: sqlite3.Row) -> dict:
    """Convert a sqlite Row to a JSON-serializable client dict."""
    neighborhoods = row["preferred_neighborhoods"]
    features = row["must_have_features"]
    try:
        preferred_neighborhoods = json.loads(neighborhoods) if neighborhoods else []
    except (json.JSONDecodeError, TypeError):
        preferred_neighborhoods = []
    try:
        must_have_features = json.loads(features) if features else []
    except (json.JSONDecodeError, TypeError):
        must_have_features = []

    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"] or None,
        "phone": row["phone"] or None,
        "budget_min": row["budget_min"],
        "budget_max": row["budget_max"],
        "min_bedrooms": row["min_bedrooms"],
        "min_bathrooms": row["min_bathrooms"],
        "preferred_neighborhoods": preferred_neighborhoods,
        "must_have_features": must_have_features,
        "notes": row["notes"] or None,
        "stage": row["stage"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@app.get("/customers")
async def get_customers():
    """Return all clients in the CRM as JSON for frontend display."""
    conn = sqlite3.connect(SQL_DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM clients ORDER BY name")
    rows = cursor.fetchall()
    conn.close()

    customers = [_row_to_client_dict(row) for row in rows]
    return {"customers": customers}
