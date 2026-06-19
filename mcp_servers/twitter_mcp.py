"""
Twitter/X MCP Server for AI Employee Gold Tier
Handles Twitter posting and basic analytics via Twitter API v2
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
TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN", "")
TWITTER_API_URL = "https://api.twitter.com/2"

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("twitter-mcp")

class TwitterClient:
    """Handles communication with Twitter API v2"""

    def __init__(self, bearer_token: str):
        self.bearer_token = bearer_token
        self.api_url = TWITTER_API_URL
        self.headers = {
            "Authorization": f"Bearer {self.bearer_token}",
            "Content-Type": "application/json"
        }

    def _make_request(self, endpoint: str, method: str = "GET", data: Optional[Dict] = None, params: Optional[Dict] = None) -> Dict:
        """Make a request to Twitter API"""
        url = f"{self.api_url}/{endpoint}"

        try:
            if method == "GET":
                response = requests.get(url, headers=self.headers, params=params)
            elif method == "POST":
                response = requests.post(url, headers=self.headers, json=data)
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Twitter API error: {e}")
            if hasattr(e.response, 'text'):
                logger.error(f"Twitter error details: {e.response.text}")
            raise

# Initialize Twitter client
twitter_client = TwitterClient(TWITTER_BEARER_TOKEN)

# MCP Server Definition
server = Server("twitter-mcp")

# ----------------------------------------------------------------------
# Tool: create_tweet
# ----------------------------------------------------------------------
@server.tool()
async def create_tweet(
    text: str,
    reply_to: Optional[str] = None
) -> str:
    """
    Create a tweet on Twitter/X

    Parameters
    ----------
    text: The text content of the tweet (max 280 characters)
    reply_to: Optional tweet ID to reply to
    """
    tweet_data = {
        "text": text,
    }

    if reply_to:
        tweet_data["reply"] = {"in_reply_to_tweet_id": reply_to}

    response = twitter_client._make_request("tweets", "POST", tweet_data)
    tweet_id = response.get("data", {}).get("id")

    return f"Created tweet with ID: {tweet_id}"

# ----------------------------------------------------------------------
# Tool: get_user_info
# ----------------------------------------------------------------------
@server.tool()
async def get_user_info(
    username: Optional[str] = None
) -> str:
    """
    Get information about the authenticated user or a specific user

    Parameters
    ----------
    username: Optional username to lookup (if not provided, gets authenticated user)
    """
    if username:
        # First get user ID by username
        user_response = twitter_client._make_request(f"users/by/username/{username}")
        user_id = user_response.get("data", {}).get("id")
        if not user_id:
            return json.dumps({"error": f"User {username} not found"})

        # Then get user info
        user_info = twitter_client._make_request(f"users/{user_id}")
        return json.dumps(user_info, indent=2)
    else:
        # Get authenticated user info
        user_info = twitter_client._make_request("users/me")
        return json.dumps(user_info, indent=2)

# ----------------------------------------------------------------------
# Tool: get_tweet_metrics
# ----------------------------------------------------------------------
@server.tool()
async def get_tweet_metrics(
    tweet_id: str
) -> str:
    """
    Get engagement metrics for a specific tweet

    Parameters
    ----------
    tweet_id: ID of the tweet to get metrics for
    """
    params = {
        "tweet.fields": "public_metrics,created_at,author_id"
    }
    response = twitter_client._make_request(f"tweets/{tweet_id}", "GET", params=params)
    return json.dumps(response, indent=2)

# ----------------------------------------------------------------------
# Tool: search_tweets
# ----------------------------------------------------------------------
@server.tool()
async def search_tweets(
    query: str,
    max_results: int = 10
) -> str:
    """
    Search for recent tweets matching a query

    Parameters
    ----------
    query: Search query string
    max_results: Maximum number of tweets to return (10-100)
    """
    params = {
        "query": query,
        "max_results": min(max(10, max_results), 100),  # Clamp between 10-100
        "tweet.fields": "public_metrics,created_at,author_id",
        "user.fields": "username,name,verified",
        "expansions": "author_id"
    }

    response = twitter_client._make_request("tweets/search/recent", "GET", params=params)
    return json.dumps(response, indent=2)

# ----------------------------------------------------------------------
# Tool: generate_weekly_summary
# ----------------------------------------------------------------------
@server.tool()
async def generate_weekly_summary(username: Optional[str] = None) -> str:
    """
    Generate a weekly summary of Twitter/X activity and engagement.
    Reads recent tweets and their metrics to produce a business summary.

    Parameters
    ----------
    username: Optional username to analyze (defaults to authenticated user)
    """
    try:
        if username:
            user_resp = twitter_client._make_request(f"users/by/username/{username}")
            user_id = user_resp.get("data", {}).get("id", "")
            user_info = twitter_client._make_request(
                f"users/{user_id}",
                "GET",
                {"user.fields": "public_metrics,description,created_at"}
            )
        else:
            user_info = twitter_client._make_request(
                "users/me",
                "GET",
                {"user.fields": "public_metrics,description,created_at"}
            )

        user_data = user_info.get("data", {})
        user_id = user_data.get("id", "")

        tweets = twitter_client._make_request(
            f"users/{user_id}/tweets",
            "GET",
            {
                "max_results": 10,
                "tweet.fields": "public_metrics,created_at",
                "exclude": "retweets,replies"
            }
        )

        metrics = user_data.get("public_metrics", {})
        summary = {
            "platform": "Twitter/X",
            "generated_at": datetime.now().isoformat(),
            "username": user_data.get("username", "Unknown"),
            "followers": metrics.get("followers_count", 0),
            "following": metrics.get("following_count", 0),
            "total_tweets": metrics.get("tweet_count", 0),
            "recent_tweets": tweets.get("data", []),
            "recommendations": [
                "Tweet at least 3 times per day for consistent engagement",
                "Engage with replies within 1 hour",
                "Use relevant hashtags and media in tweets",
                "Share industry insights and thought leadership"
            ]
        }

        summary_file = Path(__file__).parent.parent / "Updates" / "twitter_weekly_summary.md"
        summary_file.parent.mkdir(exist_ok=True)
        summary_file.write_text(f"""---
generated: {datetime.now().isoformat()}
platform: Twitter/X
---

# Twitter/X Weekly Summary

## Account Overview
- **Username**: @{user_data.get("username", "Unknown")}
- **Followers**: {metrics.get("followers_count", 0)}
- **Following**: {metrics.get("following_count", 0)}
- **Total Tweets**: {metrics.get("tweet_count", 0)}

## Recent Tweets
{json.dumps(tweets.get("data", []), indent=2)}

## Recommendations
{"".join(f'- {r}\n' for r in summary['recommendations'])}
---
*Generated by AI Employee Twitter MCP*
""")
        return json.dumps(summary, indent=2)

    except Exception as e:
        logger.error(f"Error generating Twitter summary: {e}")
        return json.dumps({"error": str(e)})


# ----------------------------------------------------------------------
# MCP Server Lifecycle
# ----------------------------------------------------------------------
async def initialize_server() -> InitializeResult:
    """Initialize the MCP server."""
    return InitializeResult(
        serverInfo=dict(name="twitter-mcp", version="0.1.0"),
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