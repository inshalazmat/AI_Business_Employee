import time
import logging
from pathlib import Path
from abc import ABC, abstractmethod
from playwright.sync_api import sync_playwright

# Import the base watcher
from .base_watcher import BaseWatcher

class WhatsAppWatcher(BaseWatcher):
    def __init__(self, vault_path: str, watch_dir: str = "whatsapp_watch", check_interval: int = 30):
        super().__init__(vault_path, check_interval)
        self.watch_dir = Path(watch_dir)
        self.needs_action = Path(vault_path) / "Needs_Action"
        self.processed_messages = set()

        # Keywords that should trigger an action file
        self.keywords = ["urgent", "asap", "invoice", "payment", "help", "meeting", "deadline"]

    def check_for_updates(self) -> list:
        """Open WhatsApp Web, scan for unread messages, and return any that match keywords."""
        with sync_playwright() as p:
            # Use persistent context so we stay logged in
            browser = p.chromium.launch_persistent_context(
                self.watch_dir, headless=True
            )
            page = browser.pages[0]
            page.goto("https://web.whatsapp.com")
            page.wait_for_selector('[aria-label="Chats"]', timeout=30000)

            # Find all unread message bubbles
            unread_elements = page.query_selector_all('div[aria-label*="unread"]')
            messages = []

            for el in unread_elements:
                # Get the associated chat text
                try:
                    # The message text is usually in a child span with role="textbox"
                    text_el = el.query_selector('span[role="textbox"]')
                    if text_el:
                        msg_text = text_el.inner_text().lower()
                        messages.append(msg_text)
                except Exception:
                    continue

            browser.close()

        # Filter messages by keywords and track processed ones
        new_messages = []
        for msg_text in messages:
            if any(kw in msg_text for kw in self.keywords):
                # Use a hash to uniquely identify the message
                msg_hash = hash(msg_text)
                if msg_hash not in self.processed_messages:
                    new_messages.append({"text": msg_text, "hash": msg_hash})
                    self.processed_messages.add(msg_hash)

        return new_messages

    def create_action_file(self, item) -> Path:
        """Create a markdown file in /Needs_Action summarizing the detected WhatsApp message."""
        # Generate a unique filename based on timestamp and message snippet
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        filename = f"WHATSAPP_{timestamp}_{item['hash']}.md"
        action_md = self.needs_action / filename

        content = f"""---
type: whatsapp
detected_at: {time.strftime("%Y-%m-%dT%H:%M:%SZ")}
message: |
  {item['text']}
status: pending
---

Generated action for a WhatsApp message containing a keyword.
"""

        action_md.write_text(content)
        return action_md