"""
Simple browser MCP server skeleton.

This server uses Playwright to control a headless browser and exposes
tools such as `navigate`, `click`, `fill`, and `extract` that can be
called by the orchestrator to interact with web pages.

Credentials / configuration are read from environment variables for
security (e.g., the path to a persistent browser context).
"""

import os
import asyncio
from pathlib import Path
from typing import Dict, Any, List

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
# Configuration
# ----------------------------------------------------------------------
PERSISTENT_CONTEXT_PATH = os.getenv("BROWSER_CONTEXT_PATH", "")
HEADLESS = os.getenv("BROWSER_HEADLESS", "true").lower() == "true"

# ----------------------------------------------------------------------
# Helper – launch persistent browser context
# ----------------------------------------------------------------------
async def get_browser_context():
    """Launch a persistent Playwright context, reusing it if already exists."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        if Path(PERSISTENT_CONTEXT_PATH).exists():
            # Load storage state (cookies, etc.) if present
            context = await p.chromium.load_context(
                str(Path(PERSISTENT_CONTEXT_PATH) / "storage.json")
            )
        else:
            context = await p.chromium.launch_persistent_context(
                PERSISTENT_CONTEXT_PATH or "browser_context",
                headless=HEADLESS,
                timeout=60000,
            )
        page = context.new_page()
        yield context, page
        await context.close()

# ----------------------------------------------------------------------
# MCP Server Definition
# ----------------------------------------------------------------------
server = Server("browser-mcp")

# ----------------------------------------------------------------------
# Tool: navigate
# ----------------------------------------------------------------------
@server.tool()
async def navigate(url: str) -> str:
    """
    Navigate to a given URL.

    Parameters
    ----------
    url: Target URL to load in the browser.
    """
    async with get_browser_context() as (context, page):
        await page.goto(url)
        await page.wait_for_load_state("networkidle")
        return f"Navigated to {url}"

# ----------------------------------------------------------------------
# Tool: click
# ----------------------------------------------------------------------
@server.tool()
async def click(selector: str) -> str:
    """
    Click a DOM element identified by a CSS selector.

    Parameters
    ----------
    selector: CSS selector string.
    """
    async with get_browser_context() as (context, page):
        await page.click(selector)
        await page.wait_for_timeout(500)  # small pause for stability
        return f"Clicked element matching '{selector}'"

# ----------------------------------------------------------------------
# Tool: fill
# ----------------------------------------------------------------------
@server.tool()
async def fill(selector: str, value: str) -> str:
    """
    Fill an input element with a given value.

    Parameters
    ----------
    selector: CSS selector of the input element.
    value: Text to type into the input.
    """
    async with get_browser_context() as (context, page):
        await page.fill(selector, value)
        return f"Filled element matching '{selector}' with '{value}'"

# ----------------------------------------------------------------------
# Tool: extract
# ----------------------------------------------------------------------
@server.tool()
async def extract(selector: str) -> str:
    """
    Extract text content from elements matching a CSS selector.

    Parameters
    ----------
    selector: CSS selector string.
    """
    async with get_browser_context() as (context, page):
        elements = await page.query_selector_all(selector)
        extracted_texts = [el.inner_text() for el in elements]
        return "\n".join(extracted_texts) if extracted_texts else ""

# ----------------------------------------------------------------------
# Lifecycle callbacks
# ----------------------------------------------------------------------
async def initialize_server() -> InitializeResult:
    """Initialize the MCP server."""
    return InitializeResult(
        serverInfo=dict(name="browser-mcp", version="0.1.0"),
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