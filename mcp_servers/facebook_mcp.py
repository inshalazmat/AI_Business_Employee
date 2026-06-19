"""
Facebook MCP Server for AI Employee Gold Tier
Handles Facebook posting and analytics via Facebook Graph API
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path
import requests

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

# Configuration
FB_ACCESS_TOKEN = os.getenv("FB_ACCESS_TOKEN", "")
FB_PAGE_ID = os.getenv("FB_PAGE_ID", "")
FB_API_VERSION = "v18.0"
FB_BASE_URL = f"https://graph.facebook.com/{FB_API_VERSION}"

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("facebook-mcp")

class FacebookClient:
    """Handles communication with Facebook Graph API"""

    def __init__(self, access_token: str, page_id: str):
        self.access_token = access_token
        self.page_id = page_id
        self.base_url = FB_BASE_URL

    def _make_request(self, endpoint: str, method: str = "GET", data: Optional[Dict] = None) -> Dict:
        """Make a request to Facebook Graph API"""
        url = f"{self.base_url}/{endpoint}"
        params = {"access_token": self.access_token}

        try:
            if method == "GET":
                response = requests.get(url, params=params)
            elif method == "POST":
                response = requests.post(url, params=params, json=data)
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Facebook API error: {e}")
            if hasattr(e.response, 'json'):
                error_data = e.response.json()
                logger.error(f"Facebook error details: {error_data}")
            raise

# Initialize Facebook client
fb_client = FacebookClient(FB_ACCESS_TOKEN, FB_PAGE_ID)

# MCP Server Definition
server = Server("facebook-mcp")

# ----------------------------------------------------------------------
# Tool: create_post
# ----------------------------------------------------------------------
@server.tool()
async def create_post(
    message: str,
    link: Optional[str] = None,
    image_url: Optional[str] = None
) -> str:
    """
    Create a post on Facebook Page

    Parameters
    ----------
    message: The text content of the post
    link: Optional link to share
    image_url: Optional image URL to include
    """
    post_data = {
        "message": message,
    }

    if link:
        post_data["link"] = link
    if image_url:
        post_data["attached_media"] = json.dumps([{"media_fbid": image_url}])

    # If we have an image URL, we need to upload it first
    if image_url and not image_url.isdigit():  # Assuming it's not already a media ID
        # For simplicity, we'll treat image_url as a direct image URL to attach
        # In production, you'd need to upload the image first
        pass

    response = fb_client._make_request(f"{FB_PAGE_ID}/feed", "POST", post_data)
    post_id = response.get("id")

    return f"Created Facebook post with ID: {post_id}"

# ----------------------------------------------------------------------
# Tool: get_page_insights
# ----------------------------------------------------------------------
@server.tool()
async def get_page_insights(
    metric: str = "page_impressions",
    period: str = "day",
    since: Optional[str] = None,
    until: Optional[str] = None
) -> str:
    """
    Get insights for Facebook Page

    Parameters
    ----------
    metric: Metric to retrieve (page_impressions, page_engaged_users, etc.)
    period: Period for metric (day, week, month)
    since: Start time (timestamp or YYYY-MM-DD)
    until: End time (timestamp or YYYY-MM-DD)
    """
    params = {
        "metric": metric,
        "period": period,
    }
    if since:
        params["since"] = since
    if until:
        params["until"] = until

    response = fb_client._make_request(f"{FB_PAGE_ID}/insights", "GET", params)
    return json.dumps(response, indent=2)

# ----------------------------------------------------------------------
# Tool: get_page_info
# ----------------------------------------------------------------------
@server.tool()
async def get_page_info() -> str:
    """
    Get basic information about the Facebook Page
    """
    fields = ["id", "name", "category", "followers_count", "engagement"]
    response = fb_client._make_request(FB_PAGE_ID, "GET", {"fields": ",".join(fields)})
    return json.dumps(response, indent=2)

# ----------------------------------------------------------------------
# Tool: generate_weekly_summary
# ----------------------------------------------------------------------
@server.tool()
async def generate_weekly_summary() -> str:
    """
    Generate a weekly summary of Facebook activity and engagement.
    Reads recent posts and their metrics to produce a business summary.
    """
    try:
        insights_data = fb_client._make_request(
            f"{FB_PAGE_ID}/insights",
            "GET",
            {
                "metric": "page_impressions,page_engaged_users,page_follows",
                "period": "week",
                "metric__array": json.dumps([
                    "page_impressions_unique",
                    "page_engaged_users",
                    "page_follows",
                    "page_impressions"
                ])
            }
        )

        page_info = fb_client._make_request(
            FB_PAGE_ID,
            "GET",
            {"fields": "name,followers_count,engagement"}
        )

        summary = {
            "platform": "Facebook",
            "generated_at": datetime.now().isoformat(),
            "page_name": page_info.get("name", "Unknown"),
            "followers": page_info.get("followers_count", 0),
            "insights": insights_data,
            "recommendations": [
                "Post at least 3 times per week for optimal engagement",
                "Respond to comments within 24 hours",
                "Share customer testimonials and case studies"
            ]
        }

        summary_file = Path(__file__).parent.parent / "Updates" / "facebook_weekly_summary.md"
        summary_file.parent.mkdir(exist_ok=True)
        summary_file.write_text(f"""---
generated: {datetime.now().isoformat()}
platform: Facebook
---

# Facebook Weekly Summary

## Page Overview
- **Name**: {page_info.get("name", "Unknown")}
- **Followers**: {page_info.get("followers_count", 0)}

## Insights
```json
{json.dumps(insights_data, indent=2)}
```

## Recommendations
{"".join(f'- {r}\n' for r in summary['recommendations'])}
---
*Generated by AI Employee Facebook MCP*
""")
        return json.dumps(summary, indent=2)

    except Exception as e:
        logger.error(f"Error generating Facebook summary: {e}")
        return json.dumps({"error": str(e)})


# ----------------------------------------------------------------------
# MCP Server Lifecycle
# ----------------------------------------------------------------------
async def initialize_server() -> InitializeResult:
    """Initialize the MCP server."""
    return InitializeResult(
        serverInfo=dict(name="facebook-mcp", version="0.1.0"),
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