# dreaming.py — consolidation: offline passes over memory, between sessions.
#
# During a session the agent is busy with the task, and it only sees that one
# conversation. A dream runs later, with nobody waiting. It sees EVERY
# transcript, and it has one job: make memory more true and easier to use.
#
#   dream_correct()       check each note against the transcripts, fix what drifted  (step 5)
#   dream_wiki()          turn the transcripts into linked pages, one per subject    (step 6)
#   fill_gaps(broken)     write the pages that links point to but nobody wrote       (step 6)
#   snapshot() / diff()   what the dream changed, line by line
import difflib

import home
from agent import run_agent
from notes import memory_create, memory_str_replace, memory_view
from transcripts import list_transcripts, read_transcript, search_transcripts

READ_TRANSCRIPTS = [list_transcripts, read_transcript, search_transcripts]

CORRECT = """You are dreaming: an offline pass over an agent's memory, between sessions.
Transcripts are the ground truth: what was really said and what the tools returned.
Notes in /memories are claims about it, written in a hurry.
For each rule in the notes, search the transcripts for evidence on its topic.
If a later session contradicts or extends a note, fix the note with memory_str_replace,
and say which session the evidence comes from. Don't add new topics.
End with a one-line report of what you changed."""

WIKI = """You are dreaming: an offline pass that turns raw transcripts into a wiki.
Read the transcripts. Write one page per subject (a table, a metric, a trap) in
/memories/wiki/<name>.md. On each page: what is true, how it was verified, and the
session it came from. Link related pages with [[name]]. Write /memories/wiki/index.md
last: one line per page, with its link. End with a one-line report."""

GAPS = """You are dreaming, second pass. A lint of the wiki in /memories/wiki found links
that point to pages nobody wrote:
{broken}
For each one, read the transcripts and write the missing page, or change the link to
point at a page that exists. Add new pages to index.md. End with a one-line report."""


def dream_correct():
    before = snapshot()
    run_agent([{"role": "system", "content": CORRECT},
               {"role": "user", "content": "Dream over the memory folder now."}],
              [memory_view, memory_str_replace] + READ_TRANSCRIPTS)
    return diff(before, snapshot())


def dream_wiki():
    run_agent([{"role": "system", "content": WIKI},
               {"role": "user", "content": "Build the wiki from the transcripts."}],
              [memory_view, memory_create] + READ_TRANSCRIPTS)


def fill_gaps(broken):
    listing = "\n".join(f"- [[{link}]] on page {page}" for page, link in broken)
    run_agent([{"role": "system", "content": GAPS.format(broken=listing)},
               {"role": "user", "content": "Fill the gaps."}],
              [memory_view, memory_create, memory_str_replace] + READ_TRANSCRIPTS)


def snapshot():
    """Every memory file and its text, right now."""
    root = home.memories()
    return {str(p.relative_to(root)): p.read_text() for p in sorted(root.rglob("*")) if p.is_file()}


def diff(before, after):
    """A unified diff, file by file: - lines the dream removed, + lines it wrote."""
    lines = []
    for name in sorted(set(before) | set(after)):
        old, new = before.get(name, ""), after.get(name, "")
        if old != new:
            lines += difflib.unified_diff(old.splitlines(), new.splitlines(),
                                          f"before/{name}", f"after/{name}", lineterm="")
    return "\n".join(lines) or "(the dream changed nothing)"
