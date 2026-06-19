"""
Instagram MCP Server for AI Employee Gold Tier
Handles Instagram posting and basic analytics via Facebook Graph API
(Instagram Basic Display API and Instagram Graph API)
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
IG_ACCESS_TOKEN = os.getenv("IG_ACCESS_TOKEN", "")
IG_USER_ID = os.getenv("IG_USER_ID", "")  # Instagram Business Account ID
FB_ACCESS_TOKEN = os.getenv("FB_ACCESS_TOKEN", "")  # Fallback to FB token
FB_API_VERSION = "v18.0"
FB_BASE_URL = f"https://graph.facebook.com/{FB_API_VERSION}"

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("instagram-mcp")

class InstagramClient:
    """Handles communication with Instagram Graph API"""

    def __init__(self, access_token: str, user_id: str):
        self.access_token = access_token or FB_ACCESS_TOKEN
        self.user_id = user_id
        self.base_url = FB_BASE_URL

    def _make_request(self, endpoint: str, method: str = "GET", data: Optional[Dict] = None) -> Dict:
        """Make a request to Facebook Graph API (Instagram endpoints)"""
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
            logger.error(f"Instagram/Facebook API error: {e}")
            if hasattr(e.response, 'json'):
                error_data = e.response.json()
                logger.error(f"API error details: {error_data}")
            raise

# Initialize Instagram client
ig_client = InstagramClient(IG_ACCESS_TOKEN, IG_USER_ID)

# MCP Server Definition
server = Server("instagram-mcp")

# ----------------------------------------------------------------------
# Tool: create_media_container
# ----------------------------------------------------------------------
@server.tool()
async def create_media_container(
    image_url: str,
    caption: Optional[str] = None
) -> str:
    """
    Create a media container for Instagram post (first step in publishing)

    Parameters
    ----------
    image_url: URL of the image to post
    caption: Optional caption for the post
    """
    container_data = {
        "image_url": image_url,
    }
    if caption:
        container_data["caption"] = caption

    # Note: This requires Instagram Business Account
    endpoint = f"{ig_client.user_id}/media"
    response = ig_client._make_request(endpoint, "POST", container_data)
    container_id = response.get("id")

    return f"Created Instagram media container with ID: {container_id}"

# ----------------------------------------------------------------------
# Tool: publish_media_container
# ----------------------------------------------------------------------
@server.tool()
async def publish_media_container(
    creation_id: str
) -> str:
    """
    Publish a media container to Instagram (second step)

    Parameters
    ----------
    creation_id: ID of the media container to publish
    """
    publish_data = {
        "creation_id": creation_id,
    }

    endpoint = f"{ig_client.user_id}/media_publish"
    response = ig_client._make_request(endpoint, "POST", publish_data)
    post_id = response.get("id")

    return f"Published Instagram post with ID: {post_id}"

# ----------------------------------------------------------------------
# Tool: get_account_info
# ----------------------------------------------------------------------
@server.tool()
async def get_account_info() -> str:
    """
    Get basic information about the Instagram Business Account
    """
    fields = ["id", "username", "name", "profile_picture_url", "followers_count", "media_count"]
    endpoint = f"{ig_client.user_id}"
    response = ig_client._make_request(endpoint, "GET", {"fields": ",".join(fields)})
    return json.dumps(response, indent=2)

# ----------------------------------------------------------------------
# Tool: get_media_insights
# ----------------------------------------------------------------------
@server.tool()
async def get_media_insights(
    media_id: str,
    metric: str = "engagement"
) -> str:
    """
    Get insights for a specific Instagram media object

    Parameters
    ----------
    media_id: ID of the media object
    metric: Metric to retrieve (engagement, impressions, reach, etc.)
    """
    endpoint = f"{media_id}/insights"
    params = {"metric": metric}
    response = ig_client._make_request(endpoint, "GET", params)
    return json.dumps(response, indent=2)

# ----------------------------------------------------------------------
# Tool: generate_weekly_summary
# ----------------------------------------------------------------------
@server.tool()
async def generate_weekly_summary() -> str:
    """
    Generate a weekly summary of Instagram activity and engagement.
    Reads recent media and their insights to produce a business summary.
    """
    try:
        account_info = ig_client._make_request(
            ig_client.user_id,
            "GET",
            {"fields": "id,username,name,profile_picture_url,followers_count,media_count"}
        )

        media = ig_client._make_request(
            f"{ig_client.user_id}/media",
            "GET",
            {"fields": "id,caption,media_type,like_count,comments_count,timestamp",
             "limit": 10}
        )

        summary = {
            "platform": "Instagram",
            "generated_at": datetime.now().isoformat(),
            "account_name": account_info.get("name", account_info.get("username", "Unknown")),
            "followers": account_info.get("followers_count", 0),
            "total_posts": account_info.get("media_count", 0),
            "recent_posts": media.get("data", []),
            "recommendations": [
                "Post at least 1 story and 1 feed post daily",
                "Use relevant hashtags for discoverability",
                "Engage with comments within 24 hours",
                "Leverage Instagram Reels for higher reach"
            ]
        }

        summary_file = Path(__file__).parent.parent / "Updates" / "instagram_weekly_summary.md"
        summary_file.parent.mkdir(exist_ok=True)
        summary_file.write_text(f"""---
generated: {datetime.now().isoformat()}
platform: Instagram
---

# Instagram Weekly Summary

## Account Overview
- **Name**: {account_info.get("name", account_info.get("username", "Unknown"))}
- **Followers**: {account_info.get("followers_count", 0)}
- **Total Posts**: {account_info.get("media_count", 0)}

## Recent Posts
{json.dumps(media.get("data", []), indent=2)}

## Recommendations
{"".join(f'- {r}\n' for r in summary['recommendations'])}
---
*Generated by AI Employee Instagram MCP*
""")
        return json.dumps(summary, indent=2)

    except Exception as e:
        logger.error(f"Error generating Instagram summary: {e}")
        return json.dumps({"error": str(e)})


# ----------------------------------------------------------------------
# MCP Server Lifecycle
# ----------------------------------------------------------------------
async def initialize_server() -> InitializeResult:
    """Initialize the MCP server."""
    return InitializeResult(
        serverInfo=dict(name="instagram-mcp", version="0.1.0"),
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