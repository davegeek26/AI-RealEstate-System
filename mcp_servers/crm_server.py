"""
MCP CRM Server - Client profile management tools for real estate.
"""
import datetime
import json
import sqlite3
from pathlib import Path
from typing import Optional

from fastmcp import FastMCP

# DB path: project root / real_estate_crm.db (same as main.py)
SQL_DB_PATH = Path(__file__).resolve().parent.parent / "real_estate_crm.db"

mcp = FastMCP("CRM")


@mcp.tool()
def create_or_update_client(
    name: str,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    budget_max: Optional[int] = None,
    budget_min: Optional[int] = None,
    min_bedrooms: Optional[int] = None,
    min_bathrooms: Optional[float] = None,
    preferred_neighborhoods: Optional[str] = None,
    must_have_features: Optional[str] = None,
    notes: Optional[str] = None,
    stage: str = "Active Buyer",
) -> str:
    """
    Create a new client profile or update an existing one in the CRM.

    Use this when an agent shares client information.
    Example: "New buyer John Smith, budget 500k, needs 3 beds, backyard for dog, Oak Hills"

    Args:
        name: Client's full name
        email: Email address
        phone: Phone number
        budget_max: Maximum budget in dollars
        budget_min: Minimum budget in dollars
        min_bedrooms: Minimum number of bedrooms needed
        min_bathrooms: Minimum number of bathrooms needed
        preferred_neighborhoods: Comma-separated neighborhoods (e.g., "Oak Hills,Downtown")
        must_have_features: Comma-separated features (e.g., "backyard,garage,pool")
        notes: Additional notes about the client
        stage: Client stage (Lead, Active Buyer, Under Contract, Closed)
    """
    conn = sqlite3.connect(str(SQL_DB_PATH))
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM clients WHERE LOWER(name) = LOWER(?)", (name,))
    existing = cursor.fetchone()

    neighborhoods_json = (
        json.dumps([n.strip() for n in preferred_neighborhoods.split(",") if n.strip()])
        if preferred_neighborhoods
        else json.dumps([])
    )
    features_json = (
        json.dumps([f.strip() for f in must_have_features.split(",") if f.strip()])
        if must_have_features
        else json.dumps([])
    )

    if existing:
        client_id = existing[0]
        cursor.execute(
            """
            UPDATE clients
            SET email = COALESCE(?, email),
                phone = COALESCE(?, phone),
                budget_min = COALESCE(?, budget_min),
                budget_max = COALESCE(?, budget_max),
                min_bedrooms = COALESCE(?, min_bedrooms),
                min_bathrooms = COALESCE(?, min_bathrooms),
                preferred_neighborhoods = COALESCE(?, preferred_neighborhoods),
                must_have_features = COALESCE(?, must_have_features),
                notes = COALESCE(?, notes),
                stage = COALESCE(?, stage),
                updated_at = ?
            WHERE id = ?
        """,
            (
                email,
                phone,
                budget_min,
                budget_max,
                min_bedrooms,
                min_bathrooms,
                neighborhoods_json,
                features_json,
                notes,
                stage,
                datetime.datetime.now(),
                client_id,
            ),
        )
        conn.commit()
        conn.close()
        return f"✅ Updated client profile for {name} (ID: {client_id})"
    else:
        cursor.execute(
            """
            INSERT INTO clients (
                name, email, phone, budget_min, budget_max, min_bedrooms,
                min_bathrooms, preferred_neighborhoods, must_have_features, notes, stage
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                name,
                email,
                phone,
                budget_min,
                budget_max,
                min_bedrooms,
                min_bathrooms,
                neighborhoods_json,
                features_json,
                notes,
                stage,
            ),
        )
        client_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return f"✅ Created new client profile for {name} (ID: {client_id})"


@mcp.tool()
def get_client_profile(name: str) -> str:
    """
    Retrieve a client's full profile and preferences from the CRM.
    Use this to look up what a client is looking for.
    For example, if the user asks "What does John Smith want?" or
    "Show me Jane Doe's profile", or
    "How many bedrooms does sara johnson prefer?",
    use this tool to get their details.
    """
    conn = sqlite3.connect(str(SQL_DB_PATH))
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM clients WHERE LOWER(name) LIKE LOWER(?)", (f"%{name}%",))
    result = cursor.fetchone()
    conn.close()

    if not result:
        return f"No client found matching '{name}'"

    try:
        neighborhoods = json.loads(result[8]) if result[8] else []
    except (json.JSONDecodeError, TypeError):
        neighborhoods = []
    try:
        features = json.loads(result[9]) if result[9] else []
    except (json.JSONDecodeError, TypeError):
        features = []

    budget_min = result[4]
    budget_max = result[5]
    if budget_min is not None and budget_max is not None:
        budget_str = f"${budget_min:,} - ${budget_max:,}"
    elif budget_min is not None:
        budget_str = f"${budget_min:,} min"
    elif budget_max is not None:
        budget_str = f"${budget_max:,} max"
    else:
        budget_str = "Not specified"

    profile = f"""
📋 Client Profile: {result[1]}

Contact:
  Email: {result[2] or 'Not provided'}
  Phone: {result[3] or 'Not provided'}

Budget: {budget_str}
Requirements:
  Bedrooms: {result[6] if result[6] is not None else 'Any'}+ beds
  Bathrooms: {result[7] if result[7] is not None else 'Any'}+ baths

Preferred Neighborhoods: {', '.join(neighborhoods) if neighborhoods else 'None specified'}
Must-Have Features: {', '.join(features) if features else 'None specified'}

Notes: {result[10] or 'None'}
Stage: {result[11]}
"""
    return profile


@mcp.tool()
def list_clients(stage: Optional[str] = None) -> str:
    """
    List all clients in the CRM. Optionally filter by stage (Lead, Active Buyer, Under Contract, Closed).
    Use this when the user asks to "show all customers", "list clients", "who are my clients", etc.
    """
    conn = sqlite3.connect(str(SQL_DB_PATH))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    if stage:
        cursor.execute(
            "SELECT * FROM clients WHERE LOWER(stage) = LOWER(?) ORDER BY name",
            (stage,),
        )
    else:
        cursor.execute("SELECT * FROM clients ORDER BY name")

    rows = cursor.fetchall()
    conn.close()

    if not rows:
        return "No clients found in the CRM."

    output = f"Found {len(rows)} client(s):\n\n"
    for row in rows:
        output += f"• {row['name']} (ID: {row['id']}) - {row['stage']}\n"

    return output


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8001)
