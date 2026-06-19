"""
Ralph Wiggum Loop Implementation for AI Employee Gold Tier
Provides autonomous multi-step task completion.
Invokes Claude Code CLI for real reasoning, with fallback simulation.
"""

import os
import time
import json
import logging
import subprocess
import re
from pathlib import Path
from typing import Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ralph-loop")

class RalphLoop:
    """Implements the Ralph Wiggum pattern for autonomous task completion"""

    def __init__(self, vault_path: str):
        self.vault_path = Path(vault_path)
        self.needs_action = self.vault_path / "Needs_Action"
        self.plans = self.vault_path / "Plans"
        self.done = self.vault_path / "Done"
        self.pending_approval = self.vault_path / "Pending_Approval"
        self.approved = self.vault_path / "Approved"

        for directory in [self.needs_action, self.plans, self.done,
                         self.pending_approval, self.approved]:
            directory.mkdir(exist_ok=True)

        self.state_file = self.vault_path / "ralph_state.json"
        self._has_claude = self._check_claude_available()

    def _check_claude_available(self) -> bool:
        """Check if Claude Code CLI is available"""
        try:
            result = subprocess.run(
                ["claude", "--version"],
                capture_output=True, text=True, timeout=10
            )
            available = result.returncode == 0
            logger.info(f"Claude Code CLI {'available' if available else 'not found'}")
            return available
        except (FileNotFoundError, subprocess.TimeoutExpired):
            logger.warning("Claude Code CLI not available, using simulation mode")
            return False

    def start_ralph_loop(self, prompt: str, completion_promise: str = "TASK_COMPLETE",
                         max_iterations: int = 10) -> bool:
        """
        Start a Ralph loop for autonomous task completion.
        Tries to use Claude Code CLI; falls back to simulation.
        """
        logger.info(f"Starting Ralph loop with prompt: {prompt[:80]}...")

        if self._is_task_complete():
            logger.info("Task already complete!")
            return True

        self._create_state_file(prompt)

        if self._has_claude:
            return self._run_claude_loop(prompt, completion_promise, max_iterations)
        else:
            return self._run_simulation_loop(prompt, completion_promise, max_iterations)

    def _run_claude_loop(self, prompt: str, completion_promise: str,
                         max_iterations: int) -> bool:
        """Run the Ralph loop using actual Claude Code CLI"""
        for iteration in range(max_iterations):
            logger.info(f"Ralph iteration {iteration + 1}/{max_iterations}")

            try:
                full_prompt = (
                    f"You are an AI Employee in an Obsidian vault at {self.vault_path}. "
                    f"Your task: {prompt}\n\n"
                    f"You have access to the file system. Read files from Needs_Action/, "
                    f"create plans in Plans/, request approvals in Pending_Approval/, "
                    f"and move completed work to Done/.\n\n"
                    f"When ALL tasks are complete, output exactly: <promise>{completion_promise}</promise>"
                )

                result = subprocess.run(
                    ["claude", "--prompt", full_prompt],
                    capture_output=True, text=True, timeout=300,
                    cwd=str(self.vault_path)
                )

                output = (result.stdout or "") + (result.stderr or "")
                logger.info(f"Claude iteration {iteration + 1} output length: {len(output)}")

                if f"<promise>{completion_promise}</promise>" in output:
                    logger.info("Claude signaled task completion!")
                    self._update_state("completed")
                    self._move_to_done()
                    return True

            except subprocess.TimeoutExpired:
                logger.warning(f"Claude timed out on iteration {iteration + 1}")
            except Exception as e:
                logger.error(f"Claude execution error: {e}")

            time.sleep(2)

        self._update_state("max_iterations_reached")
        logger.warning(f"Ralph loop reached max iterations ({max_iterations}) without completion")
        return False

    def _run_simulation_loop(self, prompt: str, completion_promise: str,
                             max_iterations: int) -> bool:
        """Fallback simulation loop when Claude Code CLI is not available"""
        logger.info("Running simulation Ralph loop (Claude CLI not available)")
        return self._simulate_task_processing(prompt, completion_promise, max_iterations)

    def _simulate_task_processing(self, prompt: str, completion_promise: str,
                                   max_iterations: int) -> bool:
        """Process files in Needs_Action and create plans"""
        for iteration in range(max_iterations):
            logger.info(f"Simulation iteration {iteration + 1}/{max_iterations}")
            self._update_state({"iteration": iteration + 1})

            needs_files = list(self.needs_action.glob("*.md"))
            if not needs_files:
                self._update_state("completed")
                return True

            for needs_file in needs_files:
                content = needs_file.read_text()
                self._create_plan_for_file(needs_file, content)

            all_planned = all(
                self._has_plan_for(needs_file)
                for needs_file in needs_files
            )
            if all_planned:
                logger.info("All Needs_Action files have plans created")
                for needs_file in needs_files:
                    self._move_to_done_file(needs_file)
                self._update_state("completed")
                return True

            time.sleep(2)

        self._update_state("max_iterations_reached")
        return False

    def _create_plan_for_file(self, needs_file: Path, content: str):
        """Create a plan file for a given Needs_Action item"""
        content_lower = (needs_file.name + content).lower()

        is_personal = any(kw in content_lower for kw in
                          ['email', 'whatsapp', 'file', 'personal', 'private'])
        is_business = any(kw in content_lower for kw in
                          ['invoice', 'client', 'payment', 'order', 'business',
                           'revenue', 'profit', 'account', 'odoo', 'linkedin', 'social'])
        is_cross_domain = is_personal and is_business

        base = needs_file.stem
        plan_file = self.plans / f"PLAN_{base}.md"
        if plan_file.exists():
            return

        if is_cross_domain:
            domain = "cross-domain"
            steps = [
                "- [ ] Analyze personal request in " + needs_file.name,
                "- [ ] Analyze business context and requirements",
                "- [ ] Determine personal actions needed",
                "- [ ] Determine business actions needed (Odoo/social integration)",
                "- [ ] Coordinate personal and business execution",
                "- [ ] Get human approval for both domains",
                "- [ ] Complete personal task",
                "- [ ] Complete business transaction",
            ]
        elif is_business:
            domain = "business"
            steps = [
                "- [ ] Analyze business request in " + needs_file.name,
                "- [ ] Determine Odoo/social media requirements",
                "- [ ] Create draft in external system",
                "- [ ] Verify business context",
                "- [ ] Get human approval",
                "- [ ] Complete business transaction",
            ]
        else:
            domain = "personal"
            steps = [
                "- [ ] Analyze request in " + needs_file.name,
                "- [ ] Determine action needed",
                "- [ ] Execute action",
                "- [ ] Verify completion",
            ]

        plan_content = f"""---
created: {time.strftime('%Y-%m-%dT%H:%M:%SZ')}
status: pending_approval
domain: {domain}
source: {needs_file.name}
---

# Objective
Process {needs_file.name} as {domain} operation

## Steps
{"\n".join(steps)}

## Approval Required
{"This cross-domain plan requires human approval." if is_cross_domain else "Review and approve before execution."}
"""
        plan_file.write_text(plan_content)
        logger.info(f"Created plan: {plan_file.name} (domain: {domain})")

        if is_business:
            odoo_file = self.plans / f"ODOO_{base}.md"
            if not odoo_file.exists():
                odoo_file.write_text(f"""---
created: {time.strftime('%Y-%m-%dT%H:%M:%SZ')}
status: pending_approval
domain: odoo
---

# Odoo Action for {needs_file.name}

- [ ] Authenticate with Odoo
- [ ] Create/update partner
- [ ] Create invoice draft
- [ ] Add line items
- [ ] Post invoice
- [ ] Get human approval
- [ ] Confirm completion
""")
                logger.info(f"Created Odoo task: {odoo_file.name}")

    def _has_plan_for(self, needs_file: Path) -> bool:
        base = needs_file.stem
        return (self.plans / f"PLAN_{base}.md").exists()

    def _move_to_done_file(self, file_path: Path):
        """Move a single file to Done folder"""
        done_path = self.done / file_path.name
        file_path.rename(done_path)
        logger.info(f"Moved {file_path.name} to Done")

    def _move_to_done(self):
        """Move all processed files to Done"""
        for f in list(self.needs_action.glob("*.md")):
            self._move_to_done_file(f)
        for f in list(self.plans.glob("*.md")):
            done_path = self.done / f.name
            f.rename(done_path)

    def _create_state_file(self, prompt: str):
        state = {
            "prompt": prompt,
            "timestamp": time.time(),
            "status": "in_progress",
            "iteration": 0
        }
        self.state_file.write_text(json.dumps(state))
        logger.info(f"Created state file: {self.state_file.name}")

    def _update_state(self, status_or_update):
        """Update the Ralph loop state"""
        if isinstance(status_or_update, str):
            update = {"status": status_or_update, "timestamp": time.time()}
        else:
            update = status_or_update
            update["timestamp"] = time.time()

        try:
            if self.state_file.exists():
                state = json.loads(self.state_file.read_text())
            else:
                state = {"status": "unknown"}
            state.update(update)
            self.state_file.write_text(json.dumps(state))
        except Exception as e:
            logger.error(f"Failed to update state: {e}")

    def _is_task_complete(self) -> bool:
        return len(list(self.done.glob("*.md"))) > 0


def start_ralph_loop(prompt: str, vault_path: str = ".",
                     completion_promise: str = "TASK_COMPLETE",
                     max_iterations: int = 10) -> bool:
    loop = RalphLoop(vault_path)
    return loop.start_ralph_loop(prompt, completion_promise, max_iterations)

if __name__ == "__main__":
    import sys
    vault_path = sys.argv[1] if len(sys.argv) > 1 else "."
    prompt = sys.argv[2] if len(sys.argv) > 2 else "Process pending tasks"
    success = start_ralph_loop(prompt, vault_path)
    print(f"Ralph loop completed: {success}")
