---
name: invoice_management
description: Create and manage invoices via Odoo integration
capabilities:
  - Create customer invoices in Odoo
  - Manage invoice lines and amounts
  - Post invoices and track payments
  - Get business revenue summaries
  - Create partners/customers
triggers:
  - Invoice request in Needs_Action/
  - Weekly business audit
  - Payment received notification
workflow:
  1. Receive invoice request from WhatsApp/Email
  2. Identify customer (create if new)
  3. Create invoice draft in Odoo via odoo-mcp
  4. Present for human approval
  5. Post invoice on approval
  6. Log transaction in Accounting/
  7. Move to Done/
