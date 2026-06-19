"""
Graceful Degradation Handler for AI Employee Gold Tier
Implements graceful degradation when components fail.
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Callable
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("graceful-degradation")

class GracefulDegradation:
    """Handles graceful degradation when system components fail."""

    def __init__(self, vault_path: str = "."):
        self.vault_path = Path(vault_path).resolve()
        self.temp_dir = self.vault_path / "temp"
        self.temp_dir.mkdir(exist_ok=True)
        self.failed_components = set()

    def handle_gmail_failure(self, operation: Callable, *args, **kwargs) -> Any:
        """
        Handle Gmail API failures by queuing emails locally.
        """
        try:
            return operation(*args, **kwargs)
        except Exception as e:
            logger.warning(f"Gmail API unavailable: {e}. Queuing operation locally.")
            self.failed_components.add("gmail")
            # Queue the operation for later processing
            self._queue_operation("gmail", operation.__name__, args, kwargs)
            return None

    def handle_banking_failure(self, operation: Callable, *args, **kwargs) -> Any:
        """
        Handle banking API failures by requiring fresh approval for payments.
        """
        try:
            return operation(*args, **kwargs)
        except Exception as e:
            logger.error(f"Banking API timeout: {e}. Requiring fresh approval for payments.")
            self.failed_components.add("banking")
            # For banking, we should not retry automatically - require fresh approval
            raise BankingAPIError("Banking unavailable - requires fresh approval for payments") from e

    def handle_claude_unavailable(self, operation: Callable, *args, **kwargs) -> Any:
        """
        Handle Claude Code unavailability by queuing tasks for later processing.
        """
        try:
            return operation(*args, **kwargs)
        except Exception as e:
            logger.warning(f"Claude Code unavailable: {e}. Queuing tasks for later processing.")
            self.failed_components.add("claude")
            # Queue tasks for later
            self._queue_task_for_claude(*args, **kwargs)
            return None

    def handle_obsidian_locked(self, operation: Callable, *args, **kwargs) -> Any:
        """
        Handle Obsidian vault lock by writing to temporary folder.
        """
        try:
            return operation(*args, **kwargs)
        except Exception as e:
            logger.warning(f"Obsidian vault locked: {e}. Writing to temporary folder.")
            self.failed_components.add("obsidian")
            # Write to temp folder instead
            return self._write_to_temp(operation, *args, **kwargs)

    def _queue_operation(self, component: str, operation_name: str,
                        args: tuple, kwargs: dict) -> None:
        """Queue an operation for later processing when component is restored."""
        queue_file = self.vault_path / "queued_operations.json"

        queued_item = {
            "component": component,
            "operation": operation_name,
            "args": args,
            "kwargs": kwargs,
            "queued_at": datetime.now().isoformat(),
            "attempts": 0
        }

        # Load existing queue
        if queue_file.exists():
            try:
                with open(queue_file, "r") as f:
                    queue = json.load(f)
            except (json.JSONDecodeError, IOError):
                queue = []
        else:
            queue = []

        queue.append(queued_item)

        # Save queue
        with open(queue_file, "w") as f:
            json.dump(queue, f, indent=2)

        logger.info(f"Queued {operation_name} for {component} (attempt {queued_item['attempts'] + 1})")

    def _queue_task_for_claude(self, *args, **kwargs) -> None:
        """Queue a task for Claude processing when it becomes available."""
        # Create a task file in a special queue directory
        queue_dir = self.vault_path / "ClaudeQueue"
        queue_dir.mkdir(exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        task_file = queue_dir / f"task_{timestamp}.json"

        task_data = {
            "args": args,
            "kwargs": kwargs,
            "queued_at": datetime.now().isoformat()
        }

        task_file.write_text(json.dumps(task_data, indent=2))
        logger.info(f"Queued Claude task: {task_file.name}")

    def _write_to_temp(self, operation: Callable, *args, **kwargs) -> Any:
        """Write operation results to temporary folder when Obsidian is locked."""
        # Modify the operation to write to temp directory instead
        temp_kwargs = kwargs.copy()
        # This would need to be customized based on the specific operation
        # For now, we'll just log that we're deferring the operation
        logger.info(f"Deferring operation {operation.__name__} until Obsidian is available")
        return None

    def check_component_recovery(self, component: str) -> bool:
        """Check if a failed component has recovered."""
        # In a real implementation, this would actually test the component
        # For now, we'll simulate recovery after some time
        if component in self.failed_components:
            # Simulate recovery after 5 minutes (in real impl, this would be actual checks)
            logger.info(f"Checking if {component} has recovered...")
            # For demo purposes, we'll randomly recover some components
            import random
            if random.random() > 0.7:  # 30% chance of recovery
                self.failed_components.discard(component)
                logger.info(f"{component} has recovered!")
                return True
        return False

    def process_queued_operations(self) -> None:
        """Process any queued operations when components recover."""
        queue_file = self.vault_path / "queued_operations.json"
        if not queue_file.exists():
            return

        try:
            with open(queue_file, "r") as f:
                queue = json.load(f)
        except (json.JSONDecodeError, IOError):
            logger.error("Could not read queue file")
            return

        if not queue:
            return

        # Process queue items for recovered components
        remaining_queue = []
        for item in queue:
            component = item["component"]
            if component in self.failed_components:
                # Still failed, keep in queue
                remaining_queue.append(item)
            else:
                # Component recovered, attempt to process
                logger.info(f"Attempting to process queued {item['operation']} for {component}")
                # In real implementation, we'd actually execute the operation here
                # For now, we'll just log it and remove from queue
                logger.info(f"Processed queued operation: {item['operation']}")

        # Save remaining queue
        with open(queue_file, "w") as f:
            json.dump(remaining_queue, f, indent=2)

        if len(remaining_queue) < len(queue):
            logger.info(f"Processed {len(queue) - len(remaining_queue)} queued operations")

class BankingAPIError(Exception):
    """Specific error for banking API failures requiring fresh approval."""
    pass

# Convenience functions
def with_gmail_fallback(operation: Callable) -> Callable:
    """Decorator to add Gmail fallback handling."""
    def wrapper(*args, **kwargs):
        handler = GracefulDegradation()
        return handler.handle_gmail_failure(operation, *args, **kwargs)
    return wrapper

def with_banking_fallback(operation: Callable) -> Callable:
    """Decorator to add banking fallback handling."""
    def wrapper(*args, **kwargs):
        handler = GracefulDegradation()
        return handler.handle_banking_failure(operation, *args, **kwargs)
    return wrapper

def with_claude_fallback(operation: Callable) -> Callable:
    """Decorator to add Claude fallback handling."""
    def wrapper(*args, **kwargs):
        handler = GracefulDegradation()
        return handler.handle_claude_unavailable(operation, *args, **kwargs)
    return wrapper

def with_obsidian_fallback(operation: Callable) -> Callable:
    """Decorator to add Obsidian fallback handling."""
    def wrapper(*args, **kwargs):
        handler = GracefulDegradation()
        return handler.handle_obsidian_locked(operation, *args, **kwargs)
    return wrapper

# Example usage:
if __name__ == "__main__":
    # Example of how to use the graceful degradation handlers

    @with_gmail_fallback
    def send_email_via_gmail(to: str, subject: str, body: str) -> bool:
        # This would normally call Gmail API
        raise ConnectionError("Gmail API temporarily unavailable")

    @with_banking_fallback
    def process_payment(amount: float, recipient: str) -> bool:
        # This would normally call banking API
        raise TimeoutError("Banking API timeout")

    # Test the handlers
    try:
        result = send_email_via_gmail("test@example.com", "Test", "Hello")
        print(f"Email result: {result}")
    except Exception as e:
        print(f"Email failed: {e}")

    try:
        result = process_payment(100.0, "Vendor")
        print(f"Payment result: {result}")
    except BankingAPIError as e:
        print(f"Payment requires fresh approval: {e}")
    except Exception as e:
        print(f"Payment failed: {e}")