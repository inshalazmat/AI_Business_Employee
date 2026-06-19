---
name: task_orchestration
description: Core task management and orchestration across all domains
capabilities:
  - Monitor Needs_Action/ for new tasks
  - Create plans and track progress
  - Cross-domain integration (personal + business)
  - Human-in-the-loop approval workflow
  - Move completed tasks to Done/
triggers:
  - Any file in Needs_Action/
  - Approved file in Approved/
  - Ralph loop activation
workflow:
  1. Detects new file in Needs_Action/
  2. Reads Company_Handbook.md for rules
  3. Classifies task as personal, business, or cross-domain
  4. Creates detailed plan in Plans/
  5. Routes to appropriate MCP server
  6. Requests human approval for sensitive actions
  7. Executes on approval
  8. Logs audit entry
  9. Moves to Done/
