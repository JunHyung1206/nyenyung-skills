#!/usr/bin/env python3
"""Measure the knowledge records against their size limits so compaction does not depend on judgment.

Prints, for pitfalls.md and decisions.md, the entry count, the total characters, and each entry
over the per-entry limit. Ends with "압축 필요" when any limit is exceeded, otherwise "기준 안".
"""

import argparse
from pathlib import Path

LIMITS = {"pitfalls.md": (20, 400), "decisions.md": (25, 300)}  # (entries, characters per entry)


def entries(text):
    """Lines starting with `- ` are entries; continuation lines join the entry above."""
    found = []
    for line in text.splitlines():
        if line.startswith("- "):
            found.append(line)
        elif found and line.strip():
            found[-1] += "\n" + line
    return found


def report(knowledge):
    lines, over = [], False
    for name, (max_entries, max_chars) in LIMITS.items():
        path = knowledge / name
        items = entries(path.read_text(encoding="utf-8")) if path.is_file() else []
        long_items = [(number, item) for number, item in enumerate(items, 1) if len(item) > max_chars]
        too_many = len(items) > max_entries
        over = over or too_many or bool(long_items)
        lines.append("{}: {}개 항목(상한 {}{}), {}자, {}자 넘는 항목 {}개".format(
            name, len(items), max_entries, ", 초과" if too_many else "",
            sum(len(item) for item in items), max_chars, len(long_items)))
        for number, item in long_items:
            lines.append("  {}번 {}자: {}".format(number, len(item), item[2:42]))
    lines.append("압축 필요" if over else "기준 안")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("knowledge_dir", help="memory_dir/knowledge from resolve_project.py")
    print(report(Path(parser.parse_args().knowledge_dir)))


if __name__ == "__main__":
    main()
