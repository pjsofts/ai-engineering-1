# injected.py — layer 3: MEMORY.md, loaded into the system prompt of EVERY session.
#
# The agent doesn't have to look for it: it is already in the context. That
# makes it the most useful layer, and the most expensive one when it is wrong
# or bloated. So it has a hard budget, and whatever is past the budget is
# simply never seen.
#
# Claude Code's auto memory loads the first 200 lines or 25 KB of MEMORY.md.
# Ours is ten times smaller, so you can watch the budget bite.
import home

MAX_LINES = 20
MAX_CHARS = 2_000


def load_index():
    """The first MAX_LINES lines (at most MAX_CHARS) of MEMORY.md."""
    path = home.memories() / "MEMORY.md"
    if not path.exists():
        return "(no MEMORY.md yet)"
    kept, chars = [], 0
    for line in path.read_text().splitlines():
        if len(kept) == MAX_LINES or chars + len(line) + 1 > MAX_CHARS:
            break                                    # over budget: the rest is invisible
        kept.append(line)
        chars += len(line) + 1
    return "\n".join(kept)
