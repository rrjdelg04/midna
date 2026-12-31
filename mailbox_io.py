from pathlib import Path
from datetime import datetime

PROJECT_DIR = Path(__file__).resolve().parent
MAILBOX_DIR = PROJECT_DIR / "mailbox"
CONTEXT_FILE = MAILBOX_DIR / "context.md"
HANDOFF_FILE = MAILBOX_DIR / "handoff.md"


def init_mailbox() -> None:
    """Create the mailbox folder and starter files if they don't exist."""
    MAILBOX_DIR.mkdir(parents=True, exist_ok=True)
    if not CONTEXT_FILE.exists():
        CONTEXT_FILE.write_text(
            "# Master Context\n\n"
            "## Setup\n"
            "- Windows PC (i9-12900HK, 64GB RAM, RTX 3050 Ti 4GB VRAM)\n"
            "- Local LLM: Ollama qwen3:4b via LiteLLM\n\n"
            "## Current Goal\n"
            "- Build a shared local context layer across models before adding tools.\n",
            encoding="utf-8",
        )
    if not HANDOFF_FILE.exists():
        HANDOFF_FILE.write_text("# Model Handoff Log\n", encoding="utf-8")


def read_context() -> str:
    """Read both master context and the handoff log."""
    init_mailbox()
    context = CONTEXT_FILE.read_text(encoding="utf-8").strip()
    handoff = HANDOFF_FILE.read_text(encoding="utf-8").strip()
    return f"{context}\n\n---\n\n{handoff}"


def post_update(sender: str, note: str) -> None:
    """Append a timestamped note to handoff.md."""
    init_mailbox()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = f"\n### [{timestamp}] {sender}\n{note.strip()}\n"
    with HANDOFF_FILE.open("a", encoding="utf-8") as f:
        f.write(entry)
        