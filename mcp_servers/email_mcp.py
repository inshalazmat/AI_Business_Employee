"""
Email MCP server with audit logging, retry handling, and graceful degradation.

This server exposes a single tool `send_email` that can be called
by the orchestrator to dispatch emails via an SMTP backend.

The implementation uses Python's `smtplib` and `email.message`.
It reads SMTP credentials from environment variables for security.
Includes audit logging, retry logic for transient errors, and graceful degradation.
"""

import os
import smtplib
import time
from email.message import EmailMessage
from pathlib import Path
from typing import Dict, Any

# Import our custom modules for audit logging, retry handling, and graceful degradation
import sys
sys.path.append(str(Path(__file__).parent.parent))
from audit_logger import AuditLogger
from retry_handler import with_retry, TransientError
from graceful_degradation import GracefulDegradation

# MCP imports
from mcp import Server, Context, StdioTransport
from mcp.types import (
    Request,
    InitializeRequest,
    InitializeResult,
    ListToolsRequest,
    ListToolsResult,
    Tool,
    CallToolRequest,
    CallToolResult,
    GetServerVersionRequest,
    GetServerVersionResult,
)

# ----------------------------------------------------------------------
# Configuration & Credentials
# ----------------------------------------------------------------------
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.example.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_SENDER = os.getenv("SMTP_SENDER", "")

# Initialize our custom modules
audit_logger = AuditLogger(str(Path(__file__).parent.parent))
graceful_handler = GracefulDegradation(str(Path(__file__).parent.parent))

# ----------------------------------------------------------------------
# Helper functions
# ----------------------------------------------------------------------
def build_email(to: str, subject: str, body: str) -> EmailMessage:
    """Create an EmailMessage object."""
    msg = EmailMessage()
    msg["From"] = SMTP_SENDER
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    return msg


@with_retry(max_attempts=3, base_delay=1.0, max_delay=30.0)
def send_smtp_with_retry(email: EmailMessage) -> None:
    """Send the email via SMTP with retry logic for transient errors."""
    if not all([SMTP_HOST, SMTP_USER, SMTP_PASS, SMTP_SENDER]):
        raise RuntimeError("SMTP configuration is incomplete.")
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(email)


def send_smtp(email: EmailMessage) -> None:
    """Send the email via SMTP with graceful degradation."""
    try:
        send_smtp_with_retry(email)
    except Exception as e:
        # Handle SMTP failures gracefully
        logger = logging.getLogger("email-mcp")
        logger.warning(f"SMTP send failed: {e}. Applying graceful degradation.")
        # In a real implementation, we might queue the email for later
        # For now, we'll raise the exception so the caller knows it failed
        raise


# ----------------------------------------------------------------------
# MCP Server Implementation
# ----------------------------------------------------------------------
server = Server("email-mcp")


@server.tool()
async def send_email(to: str, subject: str, body: str) -> str:
    """
    Send an email.

    Parameters
    ----------
    to: recipient email address
    subject: email subject
    body: plain‑text email body
    """
    # Build and send the email
    email_msg = build_email(to, subject, body)
    send_smtp(email_msg)
    return f"Email sent to {to} with subject '{subject}'."


# ----------------------------------------------------------------------
# Standard MCP lifecycle callbacks
# ----------------------------------------------------------------------
async def initialize_server() -> InitializeResult:
    """Handle the initialize JSON-RPC call."""
    return InitializeResult(
        serverInfo=dict(
            name="email-mcp",
            version="0.1.0",
        ),
        capabilities=dict(),
    )


@server.exception_handler()
async def handle_exception(exc: Exception) -> Dict[str, Any]:
    """Global exception handler – just return a generic error response."""
    return dict(error=str(exc))


async def main() -> None:
    """Run the MCP server."""
    server.setup_logging()
    async with server.create_initialization_params() as params:
        server.initialize_server(params)
        server.load_server()
        server.start_server()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())