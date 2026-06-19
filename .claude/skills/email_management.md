---
name: email_management
description: Manage emails - read, draft, send, and organize
capabilities:
  - Read unread emails from Gmail via watcher
  - Draft email replies
  - Send emails via email-mcp MCP server
  - Categorize emails by priority
  - Create action items from important emails
triggers:
  - New email in Needs_Action/
  - Daily email digest
  - Approval requested for email send
workflow:
  1. File appears in Needs_Action/ from GmailWatcher
  2. Read email content and determine required action
  3. Create plan in Plans/
  4. If reply needed, draft and request approval
  5. On approval, send via email-mcp
  6. Log action and move to Done/
