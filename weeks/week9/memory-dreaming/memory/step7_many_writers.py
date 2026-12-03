# Step 7 — Dreaming III: many writers, then promote to the top
# Big memory jobs run as several dream workers in parallel. Each owns one
# subject and reads all six transcripts (seeds/step7), where the team lead
# gave twelve definitions, word for word.
#
#   shared page    every worker: read definitions.md, think, write it back.
#                  They all read it while it was empty, so the last write wins.
#   one per owner  the SAME function, but each worker writes its own page.
#
# count_survivors() checks which of the twelve definitions are still in memory,
# verbatim. Then promote() writes MEMORY.md: one line per page, under budget.
from concurrent.futures import ThreadPoolExecutor

import home
from injected import MAX_LINES, load_index
from llm import chat
from notes import memory_stats
from transcripts import list_transcripts, read_transcript

WORKERS = {  # subject -> what belongs on its page
    "revenue": "what counts as revenue, gross sales, refunds, average order value",
    "customers": "who counts as a customer: test accounts, paying customers, churn",
    "reporting": "units, currency, dates and countries in reports",
}

CONSOLIDATE = """You are dreaming: one of three workers consolidating memory in parallel.
You own the subject "{subject}": {about}.
Goal: {goal}
You get a memory page as it is now, and the transcripts. Return the WHOLE updated
page: keep what is on it, and add every definition about your subject."""

PROMOTE = """You write MEMORY.md, the index loaded into every future session.
Budget: {lines} lines. One line per page: - [title](path): when to open it.
No details: those stay in the pages."""

FACTS = [  # the twelve definitions, as the team lead said them
    "Revenue counts paid orders only; refunded orders are not revenue.",
    "Gross sales include refunded orders; revenue does not.",
    "Average order value is revenue divided by the number of paid orders.",
    "Refund rate is refunded amount divided by gross sales.",
    "Test accounts use @example.test emails.",
    "Since November, QA uses @qa.shopco.io emails; those are test accounts too.",
    "A paying customer has at least one paid order in the month.",
    "Churned means no paid order for 60 days.",
    "Amounts are stored in cents.",
    "Report money in dollars with two decimals.",
    "Months are calendar months in UTC.",
    "Country is the customer's billing country, not the shipping country.",
]


def run(task):
    home.open_home("shared", seed="step7")
    in_parallel(lambda subject: "definitions.md", task)          # one page, three writers
    shared = count_survivors()

    home.open_home("owned", seed="step7")
    in_parallel(lambda subject: f"definitions/{subject}.md", task)   # one writer per page
    owned = count_survivors()
    promote()

    return (f"Shared page:   {sum(shared)} of {len(FACTS)} definitions survived\n"
            f"One per owner: {sum(owned)} of {len(FACTS)} definitions survived\n\n"
            f"MEMORY.md:\n{load_index()}")


def in_parallel(page_for, goal):
    with ThreadPoolExecutor() as pool:
        jobs = [pool.submit(consolidate, subject, page_for(subject), goal) for subject in WORKERS]
    for job in jobs:
        job.result()                                  # re-raise a worker's error, if any


def consolidate(subject, page, goal):
    path = home.memories() / page
    old = path.read_text() if path.exists() else "(empty)"         # 1. read the page
    sessions = [line.split(":")[0] for line in list_transcripts().splitlines()]
    logs = "\n\n".join(f"## {s}\n{read_transcript(s)}" for s in sessions)
    reply = chat([                                                  # 2. think: takes seconds
        {"role": "system", "content": CONSOLIDATE.format(subject=subject, about=WORKERS[subject], goal=goal)},
        {"role": "user", "content": f"The page now:\n{old}\n\nThe transcripts:\n{logs}"},
    ])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(reply.text.strip() + "\n")                      # 3. write it back
    return reply.text


def count_survivors():
    """Which definitions are still somewhere in memory, word for word?"""
    text = "\n".join((home.memories() / name).read_text() for name, _ in memory_stats())
    return [fact in text for fact in FACTS]


def promote():
    pages = "\n\n".join(f"## /memories/{name}\n{(home.memories() / name).read_text()}"
                        for name, _ in memory_stats())
    reply = chat([
        {"role": "system", "content": PROMOTE.format(lines=MAX_LINES)},
        {"role": "user", "content": pages},
    ])
    (home.memories() / "MEMORY.md").write_text(reply.text.strip() + "\n")


TASK = ("The team asks about metric definitions. Keep every definition word for word, "
        "with the session it came from.")

if __name__ == "__main__":
    print(run(TASK))
