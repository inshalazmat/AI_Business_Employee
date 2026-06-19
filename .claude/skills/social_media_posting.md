---
name: social_media_posting
description: Create and schedule posts on Facebook, Instagram, and Twitter/X
capabilities:
  - Create Facebook page posts
  - Create Instagram media containers and publish
  - Create tweets on Twitter/X
  - Generate weekly engagement summaries
  - Monitor social media performance
triggers:
  - Scheduled post time
  - New business content in Updates/
  - Weekly summary generation
workflow:
  1. Detect scheduled post trigger
  2. Draft post content based on business context
  3. Request human approval with preview
  4. On approval, post via appropriate MCP server
  5. Generate weekly summary with engagement metrics
  6. Save summary to Updates/
