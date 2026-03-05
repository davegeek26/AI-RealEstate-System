"""
MCP Communication Server - Email and SMS tools (mock implementations).
"""
import datetime

from fastmcp import FastMCP

# In-memory log (per-process; not shared with main.py or other servers)
SENT_MESSAGES: list[dict] = []

mcp = FastMCP("Communication")


@mcp.tool()
def send_email(recipient: str, subject: str, body: str) -> str:
    """
    Send an email (mock - logs message).
    Use when the user wants to email a client or contact.
    """
    email = {
        "type": "email",
        "to": recipient,
        "subject": subject,
        "body": body,
        "sent_at": datetime.datetime.now().isoformat(),
    }
    SENT_MESSAGES.append(email)
    return f"✓ Email sent to {recipient}: '{subject}'"


@mcp.tool()
def send_sms(phone: str, message: str) -> str:
    """
    Send SMS (mock - logs message).
    Use when the user wants to text a client or contact.
    """
    sms = {
        "type": "sms",
        "to": phone,
        "message": message,
        "sent_at": datetime.datetime.now().isoformat(),
    }
    SENT_MESSAGES.append(sms)
    return f"✓ SMS sent to {phone}"


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8004)
