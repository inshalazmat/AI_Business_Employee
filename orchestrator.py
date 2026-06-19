"""
Orchestrator for AI Employee Gold Tier
Coordinates watchers, MCP servers, Ralph loops, and CEO briefings
Launches MCP servers as real subprocesses, integrates audit logging,
graceful degradation, and watchdog monitoring.
"""

import os
import time
import json
import logging
import subprocess
import threading
import signal
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any

from watchers.base_watcher import BaseWatcher
from ralph_loop import RalphLoop
from ceo_briefing import CEOBriefingGenerator
from audit_logger import AuditLogger
from graceful_degradation import GracefulDegradation
from retry_handler import with_retry, TransientError

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("orchestrator.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("orchestrator")

class AIEmployeeOrchestrator:
    """Main orchestrator for the AI Employee system"""

    def __init__(self, vault_path: str = "."):
        self.vault_path = Path(vault_path).resolve()
        self.needs_action = self.vault_path / "Needs_Action"
        self.plans = self.vault_path / "Plans"
        self.done = self.vault_path / "Done"
        self.pending_approval = self.vault_path / "Pending_Approval"
        self.approved = self.vault_path / "Approved"
        self.rejected = self.vault_path / "Rejected"
        self.logs_dir = self.vault_path / "Logs"
        self.briefings_dir = self.vault_path / "Briefings"
        self.updates_dir = self.vault_path / "Updates"

        for directory in [self.needs_action, self.plans, self.done,
                         self.pending_approval, self.approved, self.rejected,
                         self.logs_dir, self.briefings_dir, self.updates_dir]:
            directory.mkdir(exist_ok=True)

        self.ralph_loop = RalphLoop(str(self.vault_path))
        self.ceo_briefing = CEOBriefingGenerator(str(self.vault_path))
        self.audit_logger = AuditLogger(str(self.vault_path))
        self.graceful = GracefulDegradation(str(self.vault_path))
        self.processes: Dict[str, Any] = {}
        self.mcp_subprocesses: Dict[str, subprocess.Popen] = {}
        self.running = False

    def start_watcher(self, watcher_class, watcher_name: str, *args, **kwargs):
        """Start a watcher in a background thread"""
        def run_watcher():
            try:
                watcher = watcher_class(str(self.vault_path), *args, **kwargs)
                self.audit_logger.log_action(
                    action_type="watcher_start",
                    actor="orchestrator",
                    target=watcher_name,
                    parameters={},
                    approval_status="auto",
                    approved_by="system",
                    result=f"Watcher {watcher_name} started"
                )
                watcher.run()
            except Exception as e:
                logger.error(f"Watcher {watcher_name} failed: {e}")
                self.audit_logger.log_action(
                    action_type="watcher_failure",
                    actor="orchestrator",
                    target=watcher_name,
                    parameters={"error": str(e)},
                    approval_status="auto",
                    approved_by="system",
                    result="failed"
                )
        thread = threading.Thread(target=run_watcher, daemon=True)
        thread.start()
        self.processes[watcher_name] = thread
        logger.info(f"Started watcher: {watcher_name}")

    def start_mcp_server_process(self, server_file: str, server_name: str):
        """Launch an MCP server as a real subprocess"""
        server_path = self.vault_path / "mcp_servers" / server_file
        if not server_path.exists():
            logger.warning(f"MCP server file not found: {server_file}")
            return

        try:
            proc = subprocess.Popen(
                ["python", str(server_path)],
                cwd=str(self.vault_path),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            self.mcp_subprocesses[server_name] = proc
            logger.info(f"Started MCP server subprocess: {server_name} (PID: {proc.pid})")
            self.audit_logger.log_action(
                action_type="mcp_server_start",
                actor="orchestrator",
                target=server_name,
                parameters={"pid": proc.pid, "file": server_file},
                approval_status="auto",
                approved_by="system",
                result=f"MCP server {server_name} started (PID: {proc.pid})"
            )
        except Exception as e:
            logger.error(f"Failed to start MCP server {server_name}: {e}")
            self.audit_logger.log_action(
                action_type="mcp_server_failure",
                actor="orchestrator",
                target=server_name,
                parameters={"error": str(e)},
                approval_status="auto",
                approved_by="system",
                result="failed"
            )

    def start_ralph_monitor(self, check_interval: int = 30):
        """Monitor for tasks that need Ralph loop processing"""
        def monitor_ralph():
            while self.running:
                try:
                    needs_files = list(self.needs_action.glob("*.md"))
                    plan_files = list(self.plans.glob("*.md"))
                    if needs_files and len(plan_files) < len(needs_files):
                        logger.info("Starting Ralph loop for pending tasks...")
                        self.audit_logger.log_action(
                            action_type="ralph_loop_start",
                            actor="orchestrator",
                            target="ralph_loop",
                            parameters={"needs_count": len(needs_files), "plan_count": len(plan_files)},
                            approval_status="auto",
                            approved_by="system",
                            result="started"
                        )
                        success = self.ralph_loop.start_ralph_loop(
                            prompt="Process all files in Needs_Action folder",
                            max_iterations=5
                        )
                        if success:
                            logger.info("Ralph loop completed successfully")
                        else:
                            logger.warning("Ralph loop did not complete in time")
                    time.sleep(check_interval)
                except Exception as e:
                    logger.error(f"Error in Ralph monitor: {e}")
                    time.sleep(check_interval)
        thread = threading.Thread(target=monitor_ralph, daemon=True)
        thread.start()
        self.processes["ralph_monitor"] = thread
        logger.info("Started Ralph loop monitor")

    def start_ceo_briefing_scheduler(self, check_interval: int = 300):
        """Schedule weekly CEO briefing generation"""
        def schedule_briefing():
            last_briefing_week = None
            while self.running:
                try:
                    now = datetime.now()
                    if now.weekday() == 0 and 7 <= now.hour <= 9:
                        current_week = (now.year, now.isocalendar()[1])
                        if last_briefing_week != current_week:
                            logger.info("Time for weekly CEO briefing generation...")
                            self.audit_logger.log_action(
                                action_type="ceo_briefing_start",
                                actor="orchestrator",
                                target="ceo_briefing",
                                parameters={},
                                approval_status="auto",
                                approved_by="system",
                                result="generating"
                            )
                            briefing_file = self.ceo_briefing.generate_weekly_briefing()
                            logger.info(f"Generated CEO briefing: {briefing_file}")
                            self.audit_logger.log_action(
                                action_type="ceo_briefing_complete",
                                actor="orchestrator",
                                target="ceo_briefing",
                                parameters={"file": str(briefing_file)},
                                approval_status="auto",
                                approved_by="system",
                                result="completed"
                            )
                            last_briefing_week = current_week
                    time.sleep(check_interval)
                except Exception as e:
                    logger.error(f"Error in CEO briefing scheduler: {e}")
                    time.sleep(check_interval)
        thread = threading.Thread(target=schedule_briefing, daemon=True)
        thread.start()
        self.processes["ceo_scheduler"] = thread
        logger.info("Started CEO briefing scheduler")

    def start_approval_monitor(self, check_interval: int = 10):
        """Monitor for approved tasks and execute them"""
        def monitor_approvals():
            while self.running:
                try:
                    approved_files = list(self.approved.glob("*.md"))
                    for file in approved_files:
                        content = file.read_text()
                        logger.info(f"Executing approved task: {file.name}")
                        self.audit_logger.log_action(
                            action_type="approval_executed",
                            actor="orchestrator",
                            target=file.name,
                            parameters={"content_preview": content[:200]},
                            approval_status="approved",
                            approved_by="human",
                            result="executing"
                        )
                        done_path = self.done / file.name
                        file.rename(done_path)
                        logger.info(f"Moved approved task to Done: {file.name}")
                    time.sleep(check_interval)
                except Exception as e:
                    logger.error(f"Error in approval monitor: {e}")
                    time.sleep(check_interval)
        thread = threading.Thread(target=monitor_approvals, daemon=True)
        thread.start()
        self.processes["approval_monitor"] = thread
        logger.info("Started approval monitor")

    def start_watchdog(self, check_interval: int = 60):
        """Watchdog: restart failed MCP subprocesses and check component health"""
        def watchdog_loop():
            while self.running:
                try:
                    for name, proc in list(self.mcp_subprocesses.items()):
                        if proc.poll() is not None:
                            logger.warning(f"MCP server {name} crashed with code {proc.returncode}. Restarting...")
                            self.audit_logger.log_action(
                                action_type="watchdog_restart",
                                actor="watchdog",
                                target=name,
                                parameters={"returncode": proc.returncode},
                                approval_status="auto",
                                approved_by="system",
                                result="restarting"
                            )
                            self.start_mcp_server_process(
                                f"{name.replace('-', '_')}.py",
                                name
                            )
                    for component in ["gmail", "banking", "claude", "obsidian"]:
                        self.graceful.check_component_recovery(component)
                    self.graceful.process_queued_operations()
                    time.sleep(check_interval)
                except Exception as e:
                    logger.error(f"Error in watchdog: {e}")
                    time.sleep(check_interval)
        thread = threading.Thread(target=watchdog_loop, daemon=True)
        thread.start()
        self.processes["watchdog"] = thread
        logger.info("Started watchdog monitor")

    def start_all_watchers(self):
        """Start all available watcher threads"""
        watchers = [
            ("watchers.gmail_watcher", "GmailWatcher", "GmailWatcher"),
            ("watchers.whatsapp_watcher", "WhatsAppWatcher", "WhatsAppWatcher"),
            ("watchers.filesystem_watcher", "FilesystemWatcher", "FilesystemWatcher"),
            ("watchers.linkedin_watcher", "LinkedInWatcher", "LinkedInWatcher"),
        ]
        for module_path, class_name, name in watchers:
            try:
                import importlib
                module = importlib.import_module(module_path)
                watcher_class = getattr(module, class_name)
                self.start_watcher(watcher_class, name)
            except (ImportError, AttributeError) as e:
                logger.warning(f"Could not start {name}: {e}")

    def start_mcp_servers(self):
        """Launch all MCP servers as real subprocesses"""
        servers = [
            ("odoo_mcp.py", "odoo-mcp"),
            ("email_mcp.py", "email-mcp"),
            ("payment_mcp.py", "payment-mcp"),
            ("browser_mcp.py", "browser-mcp"),
            ("facebook_mcp.py", "facebook-mcp"),
            ("instagram_mcp.py", "instagram-mcp"),
            ("twitter_mcp.py", "twitter-mcp"),
        ]
        for server_file, server_name in servers:
            self.start_mcp_server_process(server_file, server_name)

    def start(self):
        """Start the AI Employee orchestrator"""
        logger.info("Starting AI Employee Orchestrator...")
        self.running = True

        self.audit_logger.log_action(
            action_type="orchestrator_start",
            actor="orchestrator",
            target="system",
            parameters={"vault_path": str(self.vault_path)},
            approval_status="auto",
            approved_by="system",
            result="starting"
        )

        self.start_all_watchers()
        self.start_ralph_monitor()
        self.start_ceo_briefing_scheduler()
        self.start_approval_monitor()
        self.start_mcp_servers()
        self.start_watchdog()

        logger.info("AI Employee Orchestrator started successfully")
        logger.info("Press Ctrl+C to stop")

        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Shutting down AI Employee Orchestrator...")
            self.stop()

    def stop(self):
        """Stop the orchestrator and all processes"""
        logger.info("Stopping AI Employee Orchestrator...")
        self.running = False

        for name, proc in self.mcp_subprocesses.items():
            logger.info(f"Terminating MCP server: {name}")
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception as e:
                logger.warning(f"Could not terminate {name}: {e}")

        self.audit_logger.log_action(
            action_type="orchestrator_stop",
            actor="orchestrator",
            target="system",
            parameters={},
            approval_status="auto",
            approved_by="system",
            result="stopped"
        )
        time.sleep(2)
        logger.info("AI Employee Orchestrator stopped")

def main():
    import sys
    vault_path = sys.argv[1] if len(sys.argv) > 1 else "."
    orchestrator = AIEmployeeOrchestrator(vault_path)
    orchestrator.start()

if __name__ == "__main__":
    main()
