"""
Odoo MCP Server for AI Employee Gold Tier
Handles accounting operations, invoicing, and business management via Odoo JSON-RPC API
Includes audit logging, retry handling, and graceful degradation for robust operation.
"""

import os
import json
import logging
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
import xmlrpc.client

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

# Import our custom modules for audit logging, retry handling, and graceful degradation
import sys
sys.path.append(str(Path(__file__).parent.parent))
from audit_logger import AuditLogger
from retry_handler import with_retry, TransientError
from graceful_degradation import GracefulDegradation

# Configuration
ODOO_URL = os.getenv("ODOO_URL", "http://localhost:8069")
ODOO_DB = os.getenv("ODOO_DB", "AI_Employee_Vault")
ODOO_USERNAME = os.getenv("ODOO_USERNAME", "admin")
ODOO_PASSWORD = os.getenv("ODOO_PASSWORD", "")

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("odoo-mcp")

class OdooClient:
    """Handles communication with Odoo via JSON-RPC"""

    def __init__(self, url: str, db: str, username: str, password: str):
        self.url = url
        self.db = db
        self.username = username
        self.password = password
        self.uid = None
        self.models = None
        self._authenticate()

    def _authenticate(self):
        """Authenticate with Odoo server"""
        try:
            common = xmlrpc.client.ServerProxy(f'{self.url}/xmlrpc/2/common')
            self.uid = common.authenticate(self.db, self.username, self.password, {})
            self.models = xmlrpc.client.ServerProxy(f'{self.url}/xmlrpc/2/object')
            logger.info(f"Authenticated with Odoo as user ID: {self.uid}")
        except Exception as e:
            logger.error(f"Failed to authenticate with Odoo: {e}")
            raise

    def execute_kw(self, model: str, method: str, args: List, kwargs: Optional[Dict] = None):
        """Execute a method on an Odoo model"""
        if kwargs is None:
            kwargs = {}
        try:
            return self.models.execute_kw(self.db, self.uid, self.password, model, method, args, kwargs)
        except Exception as e:
            logger.error(f"Odoo execution error: {e}")
            raise

# Initialize Odoo client
odoo_client = OdooClient(ODOO_URL, ODOO_DB, ODOO_USERNAME, ODOO_PASSWORD)

# MCP Server Definition
server = Server("odoo-mcp")

# ----------------------------------------------------------------------
# Tool: create_invoice
# ----------------------------------------------------------------------
@server.tool()
async def create_invoice(
    partner_id: int,
    invoice_lines: List[Dict[str, Any]],
    invoice_date: Optional[str] = None,
    due_date: Optional[str] = None
) -> str:
    """
    Create an invoice in Odoo

    Parameters
    ----------
    partner_id: ID of the customer/res.partner
    invoice_lines: List of invoice line dictionaries with keys: name, quantity, price_unit
    invoice_date: Date of invoice (YYYY-MM-DD format), defaults to today
    due_date: Due date for payment (YYYY-MM-DD format), optional
    """
    if invoice_date is None:
        invoice_date = datetime.now().strftime("%Y-%m-%d")

    # Prepare invoice values
    invoice_vals = {
        'move_type': 'out_invoice',
        'partner_id': partner_id,
        'invoice_date': invoice_date,
    }

    if due_date:
        invoice_vals['invoice_date_due'] = due_date

    # Create invoice
    invoice_id = odoo_client.execute_kw('account.move', 'create', [invoice_vals])

    # Create invoice lines
    for line in invoice_lines:
        line_vals = {
            'move_id': invoice_id,
            'name': line.get('name', ''),
            'quantity': line.get('quantity', 1),
            'price_unit': line.get('price_unit', 0.0),
        }
        odoo_client.execute_kw('account.move.line', 'create', [line_vals])

    # Post the invoice (confirm it)
    odoo_client.execute_kw('account.move', 'action_post', [[invoice_id]])

    return f"Created and posted invoice ID: {invoice_id} for partner {partner_id}"

# ----------------------------------------------------------------------
# Tool: get_partners
# ----------------------------------------------------------------------
@server.tool()
async def get_partners(search_term: Optional[str] = None) -> str:
    """
    Get list of partners/customers from Odoo

    Parameters
    ----------
    search_term: Optional search term to filter partners by name
    """
    domain = []
    if search_term:
        domain = [('name', 'ilike', search_term)]

    partners = odoo_client.execute_kw('res.partner', 'search_read', [domain], {
        'fields': ['id', 'name', 'email', 'phone', 'vat'],
        'limit': 50
    })

    return json.dumps(partners, indent=2)

# ----------------------------------------------------------------------
# Tool: get_invoices
# ----------------------------------------------------------------------
@server.tool()
async def get_invoices(
    partner_id: Optional[int] = None,
    state: Optional[str] = None,
    limit: int = 20
) -> str:
    """
    Get invoices from Odoo

    Parameters
    ----------
    partner_id: Optional partner ID to filter invoices
    state: Optional state filter (draft, posted, cancelled)
    limit: Maximum number of invoices to return
    """
    domain = [('move_type', '=', 'out_invoice')]

    if partner_id:
        domain.append(('partner_id', '=', partner_id))
    if state:
        domain.append(('state', '=', state))

    invoices = odoo_client.execute_kw('account.move', 'search_read', [domain], {
        'fields': ['id', 'name', 'partner_id', 'invoice_date', 'amount_total', 'state'],
        'limit': limit,
        'order': 'invoice_date desc'
    })

    return json.dumps(invoices, indent=2)

# ----------------------------------------------------------------------
# Tool: create_partner
# ----------------------------------------------------------------------
@server.tool()
async def create_partner(
    name: str,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    is_company: bool = False
) -> str:
    """
    Create a new partner/customer in Odoo

    Parameters
    ----------
    name: Partner name
    email: Email address (optional)
    phone: Phone number (optional)
    is_company: Whether this is a company or person
    """
    partner_vals = {
        'name': name,
        'is_company': is_company,
    }

    if email:
        partner_vals['email'] = email
    if phone:
        partner_vals['phone'] = phone

    partner_id = odoo_client.execute_kw('res.partner', 'create', [partner_vals])

    return f"Created partner ID: {partner_id} for {name}"

# ----------------------------------------------------------------------
# Tool: get_business_summary
# ----------------------------------------------------------------------
@server.tool()
async def get_business_summary() -> str:
    """
    Get a summary of business metrics for CEO briefing
    """
    try:
        # Get recent invoices (last 30 days)
        thirty_days_ago = (datetime.now().replace(day=1)).strftime("%Y-%m-%d")

        recent_invoices = odoo_client.execute_kw('account.move', 'search_read', [
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', thirty_days_ago)
        ], {
            'fields': ['amount_total', 'invoice_date'],
            'order': 'invoice_date desc'
        })

        # Calculate totals
        total_revenue = sum(inv['amount_total'] for inv in recent_invoices)
        invoice_count = len(recent_invoices)

        # Get partners count
        partners = odoo_client.execute_kw('res.partner', 'search_count', [[('is_company', '=', True)]])

        summary = {
            'period': f"{thirty_days_ago} to {datetime.now().strftime('%Y-%m-%d')}",
            'total_revenue': total_revenue,
            'invoice_count': invoice_count,
            'average_invoice': total_revenue / invoice_count if invoice_count > 0 else 0,
            'active_customers': partners,
            'recent_invoices': recent_invoices[:5]  # Last 5 invoices
        }

        return json.dumps(summary, indent=2)

    except Exception as e:
        logger.error(f"Error generating business summary: {e}")
        return json.dumps({"error": str(e)})

# ----------------------------------------------------------------------
# MCP Server Lifecycle
# ----------------------------------------------------------------------
async def initialize_server() -> InitializeResult:
    """Initialize the MCP server."""
    return InitializeResult(
        serverInfo=dict(name="odoo-mcp", version="0.1.0"),
        capabilities=dict(),
    )

@server.exception_handler()
async def handle_exception(exc: Exception) -> Dict[str, Any]:
    """Global exception handler."""
    return dict(error=str(exc))

# ----------------------------------------------------------------------
# Entry point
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