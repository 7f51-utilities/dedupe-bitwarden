#!/usr/bin/env python3
"""
Dedupe Bitwarden JSON export by username+password.
Rules:
- If multiple items share the same (username, password) pair:
  - If any of them have a non-null folderId, KEEP ALL items that have a folderId and REMOVE ALL items that do NOT have a folderId.
  - If none of them have a folderId, KEEP the first occurrence and REMOVE the rest.
- Items without a `login` object or without username/password are left untouched.
- Creates a timestamped backup next to the original file before modifying it.

This script intentionally prints only summary information (no secrets).
"""

import json
import sys
import shutil
import time
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        print("Usage: dedupe_bitwarden.py <path-to-bitwarden-export.json>")
        sys.exit(2)

    path = Path(sys.argv[1])
    if not path.exists():
        print(f"File not found: {path}")
        sys.exit(1)

    # Create backup
    ts = time.strftime("%Y%m%d%H%M%S")
    backup_path = path.with_name(path.name + f".bak.{ts}")
    shutil.copy2(path, backup_path)

    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get("items")
    if not isinstance(items, list):
        print("No 'items' array found in JSON. Nothing to do.")
        sys.exit(0)

    # Map (username, password) -> { 'foldered': [indices], 'folderless': [indices] }
    mapping = {}
    for idx, item in enumerate(items):
        login = item.get("login")
        # Only consider items that have a login object
        if not isinstance(login, dict):
            continue
        # Use exact username/password values (may be None)
        username = login.get("username")
        password = login.get("password")
        key = (username, password)
        entry = mapping.setdefault(key, {"foldered": [], "folderless": []})
        if item.get("folderId") is not None:
            entry["foldered"].append(idx)
        else:
            entry["folderless"].append(idx)

    removal_indices = set()
    for key, groups in mapping.items():
        foldered = groups["foldered"]
        folderless = groups["folderless"]
        if foldered:
            # If any foldered items exist for this key, remove all folderless duplicates
            for i in folderless:
                removal_indices.add(i)
        else:
            # No foldered items: keep first occurrence, remove the rest
            if len(folderless) > 1:
                for i in folderless[1:]:
                    removal_indices.add(i)

    # Safety: ensure we never remove items that actually have folderId
    removal_indices = {i for i in removal_indices if items[i].get("folderId") is None}

    total_before = len(items)
    total_removed = len(removal_indices)

    # Build new items list preserving original order
    new_items = [item for idx, item in enumerate(items) if idx not in removal_indices]
    data["items"] = new_items

    # Write updated JSON back (pretty-printed)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"Backup created: {backup_path}")
    print(f"Total items before: {total_before}")
    print(f"Total items after: {len(new_items)}")
    print(f"Total duplicates removed: {total_removed}")


if __name__ == "__main__":
    main()
