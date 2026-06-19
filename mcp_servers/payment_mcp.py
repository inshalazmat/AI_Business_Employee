"""
Payment MCP server skeleton.

This server provides stub tools for:
- create_invoice
- initiate_payment
- cancel_payment

In a real implementation these would call an ERP system (e.g., Odoo) or a
payment gateway via HTTPS/JSON-RPC. For the hackathon we provide a
minimal in‑memory stub that records actions in a CSV file.
"""

import os
import csv
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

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
# Constants / File locations
# ----------------------------------------------------------------------
TRANSACTION_LOG = Path(__file__).parent.parent / "transaction_log.csv"

# Ensure the CSV file exists with headers
if not TRANSACTION_LOG.exists():
    with open(TRANSACTION_LOG, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["tx_id", "action", "amount", "currency", "status", "created_at", "metadata"])


# ----------------------------------------------------------------------
# Helper functions
# ----------------------------------------------------------------------
def _write_tx(action: str, amount: str, currency: str, status: str, **metadata: str) -> str:
    """Append a transaction row to the log and return the tx_id."""
    tx_id = str(uuid.uuid4())
    created_at = datetime.utcnow().isoformat() + "Z"
    metadata_str = "|".join(f"{k}={v}" for k, v in metadata.items())
    with open(TRANSACTION_LOG, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([tx_id, action, amount, currency, status, created_at, metadata_str])
    return tx_id


# ----------------------------------------------------------------------
# MCP Server Definition
# ----------------------------------------------------------------------
server = Server("payment-mcp")


@server.tool()
async def create_invoice(customer: str, amount: str, currency: str = "USD", **metadata: str) -> str:
    """
    Create an invoice and record it.

    Parameters
    ----------
    customer: Customer name or identifier
    amount: Invoice amount (numeric as string)
    currency: Currency code (default USD)
    metadata: Optional key/value pairs for extra info
    """
    # In a real system we would generate a PDF, store it, and persist the invoice.
    tx_id = _write_tx(
        action="invoice_created",
        amount=amount,
        currency=currency,
        status="draft",
        customer=customer,
        **metadata,
    )
    return f"Invoice created for {customer} (ID={tx_id})"


@server.tool()
async def initiate_payment(tx_id: str, amount: str, currency: str = "USD", **metadata: str) -> str:
    """
    Initiate a payment against an existing invoice.

    Parameters
    ----------
    tx_id: ID of the previously created invoice (from `create_invoice`)
    amount: Payment amount
    currency: Currency code
    metadata: Optional key/value pairs
    """
    # Record the payment; in a real system we would communicate with a payment gateway.
    _write_tx(
        action="payment_initiated",
        amount=amount,
        currency=currency,
        status="pending",
        tx_ref=tx_id,
        **metadata,
    )
    return f"Payment of {amount} {currency} initiated against invoice {tx_id}"


@server.tool()
async def cancel_payment(tx_id: str, reason: str = "user_request") -> str:
    """
    Cancel a pending payment.

    Parameters
    ----------
    tx_id: ID of the payment to cancel
    reason: Reason for cancellation
    """
    # Update status to cancelled
    _write_tx(
        action="payment_cancelled",
        amount="N/A",
        currency="N/A",
        status="cancelled",
        tx_ref=tx_id,
        reason=reason,
    )
    return f"Payment {tx_id} has been cancelled (reason: {reason})"


# ----------------------------------------------------------------------
# Lifecycle callbacks
# ----------------------------------------------------------------------
async def initialize_server() -> InitializeResult:
    """Initialize the MCP server."""
    return InitializeResult(
        serverInfo=dict(name="payment-mcp", version="0.1.0"),
        capabilities=dict(),
    )


@server.exception_handler()
async def handle_exception(exc: Exception) -> Dict[str, Any]:
    """Global exception handler."""
    return dict(error=str(exc))


# ----------------------------------------------------------------------
# Entrypoint
# ----------------------------------------------------------------------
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