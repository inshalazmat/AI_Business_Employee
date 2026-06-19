#!/usr/bin/env python3
"""Test script for Ralph Wiggum loop implementation"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ralph_loop import RalphLoop

def main():
    # Set up the vault path (current directory)
    vault_path = "."

    # Create a simple test prompt
    prompt = "Process the test task in Needs_Action/test.md and mark it as complete"

    print("Starting Ralph Wiggum loop test...")
    print(f"Vault path: {vault_path}")
    print(f"Prompt: {prompt}")

    # Temporarily clear Done/ so the Ralph loop doesn't think tasks are already complete
    done_dir = os.path.join(vault_path, "Done")
    backup_dir = os.path.join(vault_path, "temp", "done_backup")
    import shutil
    if os.path.exists(done_dir):
        if os.path.exists(backup_dir):
            shutil.rmtree(backup_dir)
        shutil.copytree(done_dir, backup_dir)
        for f in os.listdir(done_dir):
            os.remove(os.path.join(done_dir, f))

    # Create Ralph loop instance and start it
    loop = RalphLoop(vault_path)
    success = loop.start_ralph_loop(prompt)

    # Restore Done/ contents
    if os.path.exists(backup_dir):
        for f in os.listdir(backup_dir):
            shutil.copy2(os.path.join(backup_dir, f), os.path.join(done_dir, f))
        shutil.rmtree(backup_dir)

    print(f"Ralph loop completed: {success}")

    # Check if task was completed
    if success:
        print("[SUCCESS] Task completed successfully!")
        # Check if test.md was moved to Done directory
        done_dir = os.path.join(vault_path, "Done")
        if os.path.exists(done_dir):
            test_files = [f for f in os.listdir(done_dir) if "test" in f]
            if test_files:
                print(f"[OK] Test file(s) moved to Done directory: {test_files}")
            else:
                print("[WARN] No test files found in Done directory")
        else:
            print("[WARN] Done directory not found")
    else:
        print("[FAIL] Task did not complete within max iterations")

if __name__ == "__main__":
    main()