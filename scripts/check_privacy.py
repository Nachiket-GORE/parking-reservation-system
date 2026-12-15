"""Inspect the Git index without printing sensitive file contents."""

import re
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args])


def paths(*args):
    return set(git("ls-files", "-z", *args).decode().split("\0")) - {""}


blocked = paths("--cached", "--ignored", "--exclude-per-directory=.gitignore")
password = re.compile(
    rb"""(?i)\b(?:MAIL|SMTP)_PASSWORD\b["']?\s*\]?\s*[:=]\s*(?!os\.(?:getenv|environ))(?:[rubf]{0,2}["'][^"'\r\n]+["']|[^\s"'#]+)"""
)
for name in paths("--cached"):
    content = git("show", ":" + name)
    if content.startswith((b"SQLite format 3\0", b"%PDF-")):
        blocked.add(name)
    for line in content.splitlines():
        if password.search(line):
            blocked.add(name)

if blocked:
    for name in sorted(blocked):
        print(f"Review private data in {name}", file=sys.stderr)
    sys.exit(1)
