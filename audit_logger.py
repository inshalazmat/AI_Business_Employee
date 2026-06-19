"""
Audit Logger for AI Employee Gold Tier
Logs every action the AI takes for review.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

class AuditLogger:
    """Logs actions in the required format."""

    def __init__(self, vault_path: str = "."):
        self.vault_path = Path(vault_path).resolve()
        self.logs_dir = self.vault_path / "Logs"
        self.logs_dir.mkdir(exist_ok=True)

    def _get_log_file(self, date: Optional[datetime] = None) -> Path:
        """Get the log file for a given date (defaults to today)."""
        if date is None:
            date = datetime.now()
        date_str = date.strftime("%Y-%m-%d")
        return self.logs_dir / f"{date_str}.json"

    def log_action(self, action_type: str, actor: str, target: str,
                   parameters: Dict[str, Any], approval_status: str,
                   approved_by: str, result: str,
                   timestamp: Optional[datetime] = None) -> None:
        """
        Log an action in the required JSON format.

        Required log format:
        {
          "timestamp": "2026-01-07T10:30:00Z",
          "action_type": "email_send",
          "actor": "claude_code",
          "target": "client@example.com",
          "parameters": {"subject": "Invoice #123"},
          "approval_status": "approved",
          "approved_by": "human",
          "result": "success"
        }
        """
        if timestamp is None:
            timestamp = datetime.now()

        log_entry = {
            "timestamp": timestamp.isoformat() + "Z",
            "action_type": action_type,
            "actor": actor,
            "target": target,
            "parameters": parameters,
            "approval_status": approval_status,
            "approved_by": approved_by,
            "result": result
        }

        log_file = self._get_log_file(timestamp)
        # Read existing logs, append new entry, or create new list
        if log_file.exists():
            try:
                with open(log_file, "r") as f:
                    logs = json.load(f)
                if not isinstance(logs, list):
                    logs = []
            except (json.JSONDecodeError, IOError):
                logs = []
        else:
            logs = []

        logs.append(log_entry)

        # Write back to file
        with open(log_file, "w") as f:
            json.dump(logs, f, indent=2)

# Convenience function for easy importing
def log_action(vault_path: str, **kwargs) -> None:
    """Log an action using the default vault path."""
    logger = AuditLogger(vault_path)
    logger.log_action(**kwargs)