---
name: ceo_briefing
description: Generate weekly business audit and CEO briefing reports
capabilities:
  - Read completed tasks from Done/
  - Analyze revenue from Accounting/
  - Identify bottlenecks from Logs/
  - Audit subscriptions for unused services
  - Generate Monday Morning CEO Briefing
triggers:
  - Monday morning (weekly schedule)
  - Manual request via Needs_Action/
workflow:
  1. Trigger on Monday at 7-9 AM
  2. Collect data from Done/, Accounting/, Logs/, Business_Goals.md
  3. Calculate revenue, task completion rates, bottlenecks
  4. Flag cost optimization opportunities
  5. Generate Briefing markdown report
  6. Save to Briefings/
  7. Update Dashboard.md
