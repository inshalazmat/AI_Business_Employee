import time
import logging
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from .base_watcher import BaseWatcher

class FilesystemWatcher(BaseWatcher):
    def __init__(self, vault_path: str, watch_dir: str = "filesystem_watch", check_interval: int = 30):
        super().__init__(vault_path, check_interval)
        self.watch_dir = Path(watch_dir)
        self.needs_action = Path(vault_path) / "Needs_Action"
        self.processed_files = set()

    def check_for_updates(self):
        """Check the watch directory for new files and return a list of them."""
        new_files = []
        if not self.watch_dir.exists():
            return new_files

        for file_path in self.watch_dir.iterdir():
            if file_path.is_file() and str(file_path) not in self.processed_files:
                new_files.append(file_path)
        return new_files

    def create_action_file(self, item) -> Path:
        """Create a markdown file in /Needs_Action for the new file."""
        # Generate a simple action file
        action_md = self.needs_action / f"FILE_{item.name}.md"
        content = f"""---
type: file_drop
original_name: {item.name}
path: {item.resolve()}
status: pending
---
New file detected and queued for processing.
"""
        action_md.write_text(content)
        self.processed_files.add(str(item))
        return action_md