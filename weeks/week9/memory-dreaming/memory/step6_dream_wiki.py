# Step 6 — Dreaming II: build a wiki, then fill its gaps
# Six sessions of transcripts (seeds/step6), and no notes at all. A dream reads
# them and writes a wiki: one page per subject, linked with [[name]], and an
# index.md as the front door.
#
# One pass leaves holes: pages link to [[refunds]] and [[countries]], which
# nobody wrote. lint() finds them, a second pass fills them in. Then a fresh
# session answers a question by walking the map: index -> one page -> SQL.
import home
from dreaming import dream_wiki, fill_gaps
from notes import memory_view
from sessions import ANALYST, report, run_session
from shop import run_sql
from wiki import lint

SYSTEM = ANALYST + """
Your team keeps a wiki of what it knows about this database, starting at
/memories/wiki/index.md (memory_view). Check it before you query."""


def run(task):
    home.open_home("agent", seed="step6")
    dream_wiki()                                   # pass 1: transcripts -> pages
    check = lint()
    if check.broken:
        fill_gaps(check.broken)                    # pass 2: the pages nobody wrote
        check = lint()
    session = run_session(task, SYSTEM, [run_sql, memory_view], graded=False)
    return f"Wiki: {check.summary()}\n\n{report([session])}"


TASK = "How much money did we refund in October 2026?"

if __name__ == "__main__":
    print(run(TASK))
