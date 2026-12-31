from pathlib import Path
import re

MAILBOX_DIR = Path(__file__).resolve().parent / "mailbox"
LISTS_FILE = MAILBOX_DIR / "lists.md"
EXAMPLE_FILE = MAILBOX_DIR / "lists.example.md"

DEFAULT_TEMPLATE = """# Midna Lists

## Alerts
- [ ] Example: Check release schedule for tracked series

## Manga & Anime
- [ ] Example: Add titles you are currently reading or watching

## General Lists
- [ ] Example: Weekend tasks or hardware upgrade notes
"""

SECTION_ALIASES = {
    "alerts": "Alerts",
    "alert": "Alerts",
    "media alerts": "Alerts",
    "manga": "Manga & Anime",
    "anime": "Manga & Anime",
    "manga & anime": "Manga & Anime",
    "manga and anime": "Manga & Anime",
    "general": "General Lists",
    "general lists": "General Lists",
    "todo": "General Lists",
}


def init_lists() -> None:
    """Create mailbox/lists.md from lists.example.md (or default) if missing."""
    MAILBOX_DIR.mkdir(parents=True, exist_ok=True)
    if not LISTS_FILE.exists():
        if EXAMPLE_FILE.exists():
            LISTS_FILE.write_text(EXAMPLE_FILE.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            LISTS_FILE.write_text(DEFAULT_TEMPLATE, encoding="utf-8")


def _normalize_section(section: str) -> str:
    key = section.strip().lower()
    return SECTION_ALIASES.get(key, "General Lists")


def read_lists(section: str = "") -> str:
    """Return all lists or a single section from mailbox/lists.md."""
    init_lists()
    text = LISTS_FILE.read_text(encoding="utf-8")
    if not section.strip():
        return text

    target = _normalize_section(section)
    pattern = rf"(## {re.escape(target)}\n.*?)(?=\n## |\Z)"
    match = re.search(pattern, text, flags=re.DOTALL)
    return match.group(1).strip() if match else f"No items found under {target}."


def add_list_item(section: str, item: str) -> str:
    """Append a new checklist item under the chosen section."""
    init_lists()
    target = _normalize_section(section)
    clean_item = item.strip().lstrip("- ").removeprefix("[ ] ").strip()
    if not clean_item:
        return "Item text was empty; nothing added."

    text = LISTS_FILE.read_text(encoding="utf-8")
    header = f"## {target}"
    new_line = f"- [ ] {clean_item}"

    if header not in text:
        updated = f"{text.rstrip()}\n\n{header}\n{new_line}\n"
    else:
        pattern = rf"(## {re.escape(target)}\n.*?)(?=\n## |\Z)"
        updated = re.sub(
            pattern,
            lambda m: f"{m.group(1).rstrip()}\n{new_line}\n",
            text,
            count=1,
            flags=re.DOTALL,
        )

    LISTS_FILE.write_text(updated, encoding="utf-8")
    return f"Added to {target}: {clean_item}"


def remove_list_item(section: str, keyword: str) -> str:
    """Remove the first line in a section matching a keyword (case-insensitive)."""
    init_lists()
    target = _normalize_section(section)
    needle = keyword.strip().lower()
    if not needle:
        return "Provide a keyword to remove."

    lines = LISTS_FILE.read_text(encoding="utf-8").splitlines()
    in_section = False
    removed_line = ""
    new_lines: list[str] = []

    for line in lines:
        if line.startswith("## "):
            in_section = line.strip() == f"## {target}"
            new_lines.append(line)
            continue

        if in_section and not removed_line and needle in line.lower():
            removed_line = line.strip()
            continue

        new_lines.append(line)

    if not removed_line:
        return f"No matching item for '{keyword}' in {target}."

    LISTS_FILE.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")
    return f"Removed from {target}: {removed_line}"
