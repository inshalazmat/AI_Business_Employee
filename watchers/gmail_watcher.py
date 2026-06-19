import os
import time
import logging
from pathlib import Path
import imaplib
import email
from email.header import decode_header, make_header
from .base_watcher import BaseWatcher

class GmailWatcher(BaseWatcher):
    def __init__(self, vault_path: str, check_interval: int = 30):
        super().__init__(vault_path, check_interval)
        self.needs_action = Path(vault_path) / "Needs_Action"
        self.processed_message_ids = set()
        # Credentials from environment variables for security
        self.imap_user = os.getenv('GMAIL_USER')
        self.imap_pass = os.getenv('GMAIL_PASS')
        if not self.imap_user or not self.imap_pass:
            self.logger.warning("Gmail credentials not set in environment variables")

    def check_for_updates(self):
        """Fetch unread emails from Gmail and return list of new items"""
        new_items = []
        try:
            if not self.imap_user or not self.imap_pass:
                self.logger.warning("Gmail credentials not configured")
                return new_items

            # Connect to Gmail IMAP server
            imap = imaplib.IMAP4_SSL('imap.gmail.com', 993)
            imap.login(self.imap_user, self.imap_pass)
            imap.select('INBOX')

            # Search for unread messages
            typ, data = imap.search(None, 'UNSEEN')
            if typ != 'OK':
                self.logger.error("Failed to search for unread messages")
                imap.logout()
                return new_items

            msg_ids = data[0].split()
            for msg_id in msg_ids:
                # Fetch the email content
                typ, msg_data = imap.fetch(msg_id, '(RFC822)')
                if typ == 'OK':
                    for response_part in msg_data:
                        if isinstance(response_part, tuple):
                            if response_part[0] == b'RFC822':
                                raw_email = response_part[1]
                                email_msg = email.message_from_bytes(msg_data[1])

                                # Extract email headers
                                subject = self._decode_header(email_msg.get('Subject', '').encode())
                                sender = email_msg.get('From', 'Unknown')

                                # Create a unique identifier for this email
                                msg_id = msg_id.decode()

                                # Only process if we haven't seen this message before
                                if msg_id not in self.processed_message_ids:
                                    new_items.append({
                                        'msg_id': msg_id,
                                        'subject': subject,
                                        'sender': sender,
                                        'filename': f"EMAIL_{msg_id}.txt"
                                    })
                                    self.processed_message_ids.add(msg_id)

            imap.logout()
        except Exception as e:
            self.logger.error(f"Error checking Gmail: {e}")
        return new_items

    def _decode_header(self, header_bytes):
        """Decode email header bytes to string"""
        if isinstance(header_bytes, bytes):
            header_bytes = header_bytes.decode('utf-8', errors='ignore')
        return str(make_header(header_bytes))

    def create_action_file(self, item) -> Path:
        """Create a .md file in Needs_Action for the email"""
        # item is expected to be a dict with 'subject', 'sender', etc.
        email_content = f"""---
        type: email
        from: {item['sender']}
        subject: {item['subject']}
        status: pending
        ---
        Generated action for email from Gmail integration.
        """
        action_md = self.needs_action / f"EMAIL_{item['msg_id']}.md"
        action_md.write_text(email_content)
        return action_md