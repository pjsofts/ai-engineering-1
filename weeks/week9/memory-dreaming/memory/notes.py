# notes.py — layer 1: notes the agent writes for itself, through a memory tool.
#
# The model sees a folder called /memories. Four commands, the same shape as
# Anthropic's memory tool: view, create, str_replace, delete. Every path is
# checked, so the model can never touch anything outside the folder.
#
# What goes IN the notes is the model's judgment. That is the whole lesson:
# a note is a prediction about what a future session will need.
import home


def memory_view(path: str) -> str:
    """Look at your memory. path="/memories" lists every file with its size;
    a file path shows that file with line numbers."""
    target = real_path(path)
    if target.is_dir():
        files = sorted(p for p in target.rglob("*") if p.is_file())
        listing = [f"{size(p):>6}  /memories/{p.relative_to(home.memories())}" for p in files]
        return "\n".join(listing) or "(empty: nothing saved yet)"
    if not target.exists():
        return f"No file at {path}."
    lines = target.read_text().splitlines()
    return "\n".join(f"{i:>3}  {line}" for i, line in enumerate(lines, 1))


def memory_create(path: str, content: str) -> str:
    """Create a file in /memories, or replace a file completely."""
    target = real_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content.rstrip() + "\n")
    return f"Saved {path} ({size(target)})."


def memory_str_replace(path: str, old: str, new: str) -> str:
    """Replace one exact piece of text in a memory file. `old` must appear exactly once."""
    target = real_path(path)
    text = target.read_text() if target.exists() else ""
    if text.count(old) != 1:
        return f"Error: that text appears {text.count(old)} times in {path}, not once."
    target.write_text(text.replace(old, new))
    return f"Edited {path}."


def memory_delete(path: str) -> str:
    """Delete a file from /memories."""
    target = real_path(path)
    if not target.is_file():
        return f"No file at {path}."
    target.unlink()
    return f"Deleted {path}."


MEMORY_TOOLS = [memory_view, memory_create, memory_str_replace, memory_delete]


def real_path(path):
    """/memories/x.md -> home/<name>/memories/x.md. Anything else is refused."""
    root = home.memories().resolve()
    inside = path.strip().removeprefix("/memories").lstrip("/")
    target = (root / inside).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"{path} is outside /memories")
    return target


def size(path):
    return f"{len(path.read_text())} ch"


def memory_stats():
    """Every file in memory and how big it is. Not a tool: for us, to compare."""
    files = sorted(p for p in home.memories().rglob("*") if p.is_file())
    return [(str(p.relative_to(home.memories())), len(p.read_text())) for p in files]
