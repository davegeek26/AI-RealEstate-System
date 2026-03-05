"""
MCP Scheduling Server - Property showing booking and calendar tools.
"""
from fastmcp import FastMCP

# In-memory calendar (per-process; not shared with main.py or other servers)
MOCK_CALENDAR: list[dict] = []

mcp = FastMCP("Scheduling")


@mcp.tool()
def check_availability(date_str: str, time_str: str) -> str:
    """
    Check if a time slot is available for booking.
    Format: date_str YYYY-MM-DD, time_str HH:MM
    """
    slot = f"{date_str} {time_str}"
    booked = [event["slot"] for event in MOCK_CALENDAR]
    return "Available" if slot not in booked else f"Booked - {slot} unavailable"


@mcp.tool()
def book_showing(
    property_address: str, date_str: str, time_str: str, client_name: str
) -> str:
    """
    Book a property showing appointment.

    Args:
        property_address: Address of the property
        date_str: Date in YYYY-MM-DD format
        time_str: Time in HH:MM format
        client_name: Name of the client attending
    """
    slot = f"{date_str} {time_str}"

    booked_slots = [event["slot"] for event in MOCK_CALENDAR]
    if slot in booked_slots:
        return f"ERROR: {slot} already booked. Choose another time."

    event = {
        "type": "showing",
        "property": property_address,
        "slot": slot,
        "client": client_name,
        "id": len(MOCK_CALENDAR) + 1,
    }
    MOCK_CALENDAR.append(event)
    return f"✓ Showing booked: {property_address} on {slot} for {client_name}"


@mcp.tool()
def view_calendar() -> str:
    """
    View all scheduled showings.
    Use when the user asks to see the calendar, list showings, or what's scheduled.
    """
    if not MOCK_CALENDAR:
        return "No showings scheduled"
    return "\n".join(
        [f"[{e['id']}] {e['property']} - {e['slot']} - {e['client']}" for e in MOCK_CALENDAR]
    )


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8003)
