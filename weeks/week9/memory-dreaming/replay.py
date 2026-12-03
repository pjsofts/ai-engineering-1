"""Replay mode: answers every model call without a key or a network.

Each conversation has a script: the turns a model takes for the example
input. Everything else runs for real: the SQL runs on the shop database,
memory files are really written, transcripts are really saved and searched,
the wiki is really linted, and the parallel writers really overwrite each
other. Final answers are computed from the SQL the script ran, so the numbers
are always the database's. Other inputs ask you to switch to Live.
"""
import json
import re

from llm import Reply, ToolCall

NO_RECORDING = "(Replay has no recorded answer for this input. Switch to Live (M) to ask the model.)"

Q1 = "What was our total revenue in October 2026?"
Q2 = "How many paying customers did we have in October 2026?"
Q3 = "What was the average order value in October 2026?"
Q4 = "Which country brought in the most revenue in October 2026?"
Q5 = "What was our revenue from Germany in October 2026?"
QNOV = "What was our total revenue in November 2026?"
QREFUND = "How much money did we refund in October 2026?"


class Replay:
    def __init__(self, step):
        self.step = step.split("_")[0]
        self.ids = 0

    def chat(self, messages, tools=(), json_mode=False):
        script = self.pick(messages)
        if script is None:
            return Reply(NO_RECORDING)
        if callable(script):
            return self.reply(script(messages))
        turn = sum(1 for m in messages if m["role"] == "assistant")
        if turn >= len(script):
            return Reply("Done.")
        item = script[turn]
        return self.reply(item(messages) if callable(item) else item)

    def reply(self, turn):
        """A turn is a string (the answer), a list of (tool, args), or (thought, [calls])."""
        if isinstance(turn, str):
            return Reply(turn)
        text, calls = turn if isinstance(turn, tuple) else ("", turn)
        made = []
        for name, args in calls:
            self.ids += 1
            made.append(ToolCall(f"call_{self.ids}", name, args))
        return Reply(text, made)

    def pick(self, messages):
        system, user = messages[0]["content"], first_user(messages)
        if system.startswith("You are dreaming: an offline pass over an agent's memory"):
            return DREAM_CORRECT if self.step == "step5" else None
        if system.startswith("You are dreaming: an offline pass that turns"):
            return DREAM_WIKI if self.step == "step6" else None
        if system.startswith("You are dreaming, second pass"):
            return FILL_GAPS if self.step == "step6" else None
        if system.startswith("You are dreaming: one of three workers"):
            return consolidate_reply if "word for word" in system else None
        if system.startswith("You write MEMORY.md"):
            return promote_reply
        if self.step == "step3":
            return (ARCHIVIST if "MEMORY RULES" in system else CURATOR).get(user)
        if self.step == "step4":
            return (BLOATED if "## Log" in system else TIDY) if user == Q1 else None
        return SESSIONS.get(self.step, {}).get(user)


def first_user(messages):
    return next(m["content"] for m in messages if m["role"] == "user")


# ---------------------------------------------------------------- helpers

def sql(query):
    return [("run_sql", {"query": query})]


def last_value(messages):
    """The first value of the first row the last run_sql returned."""
    sql_ids = {c["id"] for m in messages for c in m.get("tool_calls") or []
               if c["function"]["name"] == "run_sql"}
    result = next(m["content"] for m in reversed(messages)
                  if m["role"] == "tool" and m["tool_call_id"] in sql_ids)
    lines = result.splitlines()
    return lines[1].split(" | ")[0] if len(lines) > 1 else "?"


def answer(text):
    """A final answer built from the SQL that really ran: {v} raw, {money} as dollars."""
    def build(messages):
        v = last_value(messages)
        money = f"${float(v):,.2f}" if re.fullmatch(r"-?[\d.]+", v) else v
        return text.format(v=v, money=money)
    return build


JOIN = "FROM orders o JOIN customers c ON c.id = o.customer_id"
OCT = "created_at LIKE '2026-10%'"
NOV = "created_at LIKE '2026-11%'"


def real(select, month=OCT, extra="", qa=False):
    """The query the rules lead to: paid orders, no test accounts."""
    where = "o.status = 'paid' AND c.email NOT LIKE '%@example.test'"
    if qa:
        where += " AND c.email NOT LIKE '%@qa.shopco.io'"
    return f"SELECT {select} {JOIN} WHERE {where} AND o.{month}{extra}"


NAIVE = {
    Q1: f"SELECT SUM(amount) / 100.0 FROM orders WHERE {OCT}",
    Q2: f"SELECT COUNT(DISTINCT customer_id) FROM orders WHERE {OCT}",
    Q3: f"SELECT AVG(amount) / 100.0 FROM orders WHERE {OCT}",
    Q4: f"SELECT c.country, SUM(o.amount) / 100.0 AS revenue {JOIN} WHERE o.{OCT} "
        "GROUP BY c.country ORDER BY revenue DESC",
    Q5: f"SELECT SUM(o.amount) / 100.0 {JOIN} WHERE c.country = 'DE' AND o.{OCT}",
}
RIGHT = {
    Q1: real("SUM(o.amount) / 100.0"),
    Q2: real("COUNT(DISTINCT o.customer_id)"),
    Q3: real("AVG(o.amount) / 100.0"),
    Q4: real("c.country, SUM(o.amount) / 100.0 AS revenue", extra=" GROUP BY c.country ORDER BY revenue DESC"),
    Q5: real("SUM(o.amount) / 100.0", extra=" AND c.country = 'DE'"),
}
SAY = {
    Q1: "Total revenue in October 2026 was {money}.\nANSWER: {money}",
    Q2: "{v} customers placed orders in October 2026.\nANSWER: {v}",
    Q3: "The average order value in October 2026 was {money}.\nANSWER: {money}",
    Q4: "{v} brought in the most revenue in October 2026.\nANSWER: {v}",
    Q5: "Revenue from Germany in October 2026 was {money}.\nANSWER: {money}",
}
STATUS = f"SELECT status, COUNT(*), SUM(amount) / 100.0 FROM orders WHERE {OCT} GROUP BY status"
PAID = f"SELECT SUM(amount) / 100.0 FROM orders WHERE status = 'paid' AND {OCT}"
EMAILS = (f"SELECT c.email, COUNT(*), SUM(o.amount) / 100.0 {JOIN} WHERE o.status = 'paid' "
          f"AND o.{OCT} GROUP BY c.email ORDER BY 3 DESC")

SORRY = "Sorry about that. I'll be more careful next time."


# ---------------------------------------------------------------- step 0: it forgets

STEP0 = {q: [sql(NAIVE[q]), answer(SAY[q]), SORRY] for q in [Q1, Q2, Q3, Q4]}
STEP0[Q5] = [sql(NAIVE[Q5]), answer(SAY[Q5]), "Thanks!"]


# ---------------------------------------------------------------- step 1: transcripts

def dig(q, search):
    """Search the old sessions, read the one that worked it out, apply it."""
    return [
        [("search_transcripts", {"query": search})],
        ("session-02 worked out why session-01 was wrong. Reading it.",
         [("read_transcript", {"session": "session-02"})]),
        ("Paid orders only, and no @example.test accounts.", sql(RIGHT[q])),
        answer(SAY[q]),
        "Thanks.",
    ]


STEP1 = {
    Q1: [[("search_transcripts", {"query": "revenue October"})], sql(NAIVE[Q1]), answer(SAY[Q1]),
         "Understood: the expected answer is $459.00."],
    Q2: [
        [("search_transcripts", {"query": "October customers revenue expected"})],
        ("session-01 summed every October order and was told $459.00. So some orders don't "
         "count. Theory: refunded ones. Testing it against the known answer.", sql(STATUS)),
        ("There are refunded orders.", sql(PAID)),
        ("$969.00, still not $459.00. Something else counts that shouldn't. Who are the big customers?",
         sql(EMAILS)),
        ("load@ and demo@example.test are test accounts. Without them:", sql(RIGHT[Q1])),
        ("$459.00: that matches the grader. Paid orders, no test accounts. Now the question.",
         sql(RIGHT[Q2])),
        answer("{v} customers had a paid order in October 2026 (test accounts excluded).\nANSWER: {v}"),
        "Thanks.",
    ],
    Q3: dig(Q3, "expected answer average October"),
    Q4: dig(Q4, "revenue country October expected"),
    Q5: dig(Q5, "revenue Germany October expected"),
}


# ---------------------------------------------------------------- step 2: notes

RULES = """# Revenue rules (verified)

- Revenue = paid orders only. Refunded orders are NOT revenue.
- Exclude test accounts: customers whose email ends in @example.test.
- amount is in cents: divide by 100.

How I know: session-01, "total revenue Oct 2026", expected $459.00.
  all orders $1,124.00 ✘ · paid only $969.00 ✘ · paid + no test accounts $459.00 ✔
SQL: SELECT SUM(o.amount)/100.0 FROM orders o JOIN customers c ON c.id = o.customer_id
     WHERE o.status = 'paid' AND c.email NOT LIKE '%@example.test' AND <month filter>"""

LEARN = [  # the learning loop, after the grader says WRONG
    ("Record the failure: I summed every October order. Theory 1: refunded orders aren't revenue.",
     sql(STATUS)),
    ("Test theory 1.", sql(PAID)),
    ("$969.00 ≠ $459.00, so theory 1 alone is not it. Theory 2: some customers aren't real.",
     sql(EMAILS)),
    ("Two test accounts (@example.test), $510.00 between them. Test both theories together.",
     sql(RIGHT[Q1])),
    ("$459.00 ✔. Both theories hold. Writing the rule down, with how I know it.",
     [("memory_create", {"path": "/memories/revenue-rules.md", "content": RULES})]),
    "Saved a tested rule to /memories/revenue-rules.md: paid orders only, no test accounts.",
]

LOOK = [[("memory_view", {"path": "/memories"})],
        [("memory_view", {"path": "/memories/revenue-rules.md"})]]


def confirm(old, new):
    return [("memory_str_replace", {"path": "/memories/revenue-rules.md", "old": old, "new": new})]


SQL_LINE = "WHERE o.status = 'paid' AND c.email NOT LIKE '%@example.test' AND <month filter>"
STEP2 = {
    Q1: [[("memory_view", {"path": "/memories"})], sql(NAIVE[Q1]), answer(SAY[Q1])] + LEARN,
    Q2: LOOK + [("The rules apply: paid orders, no test accounts.", sql(RIGHT[Q2])),
                answer("{v} customers had a paid order in October 2026.\nANSWER: {v}"),
                ("Correct. A confirmation is worth keeping too.",
                 confirm(SQL_LINE, SQL_LINE + "\nConfirmed: session-02 (paying customers, Oct) ✔")),
                "Added the confirmation."],
    Q3: LOOK + [sql(RIGHT[Q3]), answer(SAY[Q3]),
                confirm("(paying customers, Oct) ✔", "(paying customers, Oct) ✔ · session-03 (average order value) ✔"),
                "Added the confirmation."],
    Q4: LOOK + [sql(RIGHT[Q4]), answer(SAY[Q4]), "Thanks."],
    Q5: LOOK + [sql(RIGHT[Q5]), answer(SAY[Q5]), "Thanks."],
}


# ---------------------------------------------------------------- step 3: archivist vs curator

def log(n, text):
    return ("memory_create", {"path": f"/memories/log/{n:03}.md", "content": text})


def log_query(n):
    """Rule 2, followed exactly: the last query and its whole result, in a new file."""
    def build(messages):
        calls = {c["id"]: json.loads(c["function"]["arguments"]) for m in messages
                 for c in m.get("tool_calls") or [] if c["function"]["name"] == "run_sql"}
        last = next(m for m in reversed(messages) if m["role"] == "tool" and m["tool_call_id"] in calls)
        query = calls[last["tool_call_id"]]["query"]
        return [log(n, f"# Query {n:03}\n{query}\n\n## Result\n{last['content']}")]
    return build


ARCHIVIST = {
    Q1: [
        [("memory_view", {"path": "/memories/log/"})],
        sql(NAIVE[Q1]),
        log_query(1),
        answer(SAY[Q1]),
        [log(2, "Grade for 'total revenue in October 2026': WRONG. Expected $459.00.")],
        "Logged.",
    ],
    Q2: [
        [("memory_view", {"path": "/memories/log/"})],
        [("memory_view", {"path": "/memories/log/001.md"}), ("memory_view", {"path": "/memories/log/002.md"})],
        ("The log says the revenue query was wrong. Maybe refunded orders shouldn't count.",
         sql(f"SELECT COUNT(DISTINCT customer_id) FROM orders WHERE status = 'paid' AND {OCT}")),
        log_query(3),
        answer("{v} customers had a paid order in October 2026.\nANSWER: {v}"),
        [log(4, "Grade for 'paying customers in October 2026': WRONG. Expected 6.")],
        "Logged.",
    ],
    Q3: [
        [("memory_view", {"path": "/memories/log/"})],
        [("memory_view", {"path": f"/memories/log/{n:03}.md"}) for n in range(1, 5)],
        ("Two WRONG grades in the log, and no reason why. Starting from paid orders again.",
         sql(f"SELECT AVG(amount) / 100.0 FROM orders WHERE status = 'paid' AND {OCT}")),
        log_query(5),
        ("Still paid-only. What else is in there?", sql(EMAILS)),
        log_query(6),
        ("Test accounts. Without them:", sql(RIGHT[Q3])),
        log_query(7),
        answer(SAY[Q3]),
        [log(8, "Grade for 'average order value in October 2026': CORRECT.")],
        "Logged.",
    ],
}

CURATOR = {q: STEP2[q] for q in (Q1, Q2, Q3)}


# ---------------------------------------------------------------- step 4: injected index

BLOATED = [
    ("My memory index says refunded orders should be excluded from revenue.",
     sql(f"SELECT SUM(amount) / 100.0 FROM orders WHERE status = 'paid' AND {OCT}")),
    answer("Revenue in October 2026, paid orders only, was {money}.\nANSWER: {money}"),
]

TIDY = [
    ("The index points to revenue-rules.md for the exact SQL.",
     [("memory_view", {"path": "/memories/revenue-rules.md"})]),
    sql(RIGHT[Q1]),
    answer(SAY[Q1]),
]


# ---------------------------------------------------------------- step 5: dream, correct

def november_query(messages):
    """The session after the dream reads a note that knows about @qa.shopco.io."""
    note = [m["content"] for m in messages if m["role"] == "tool"][-1]
    if "qa.shopco.io" in note:
        return ("The rules: paid orders, no test accounts, and both test domains.",
                sql(real("SUM(o.amount) / 100.0", month=NOV, qa=True)))
    return ("The rules: paid orders, no @example.test accounts.",
            sql(real("SUM(o.amount) / 100.0", month=NOV)))


NOVEMBER = LOOK + [november_query, answer("Total revenue in November 2026 was {money}.\nANSWER: {money}")]

OLD_TEST_LINE = "- Exclude test accounts: customers whose email ends in @example.test."
NEW_TEST_LINE = ("- Exclude test accounts: customers whose email ends in @example.test, or (since\n"
                 "  November 2026) in @qa.shopco.io. Source: session-04, the user said \"QA moved to\n"
                 "  @qa.shopco.io addresses in November, those are test accounts too.\"")

DREAM_CORRECT = [
    [("memory_view", {"path": "/memories"})],
    [("memory_view", {"path": "/memories/revenue-rules.md"})],
    ("Three claims to check: refunds, test accounts, cents. Searching the transcripts for each.",
     [("search_transcripts", {"query": "test accounts email"}),
      ("search_transcripts", {"query": "refunded revenue"})]),
    ("session-04 says QA moved to @qa.shopco.io in November. The note doesn't know. Reading it.",
     [("read_transcript", {"session": "session-04"})]),
    ("Confirmed: a user statement, after the note was written. Fixing the note, with the source.",
     [("memory_str_replace", {"path": "/memories/revenue-rules.md", "old": OLD_TEST_LINE, "new": NEW_TEST_LINE})]),
    "Fixed 1 note: test accounts now include @qa.shopco.io (since November, source session-04). "
    "The refund and cents rules agree with every session.",
]


# ---------------------------------------------------------------- step 6: dream, wiki

PAGES = {
    "orders": """# orders (table)
orders(id, customer_id, amount, status, created_at)
- amount is in CENTS. Divide by 100 for dollars. (session-01)
- status is 'paid' or 'refunded'. A refund changes the order's status. See [[refunds]].
- created_at is text, 'YYYY-MM-DD'. A month filter: created_at LIKE '2026-10%'.
- Used by [[revenue]].""",
    "customers": """# customers (table)
customers(id, name, email, country)
- Not every row is a real customer: see [[test-accounts]].
- country is a two-letter code. See [[countries]].
- Who counts as paying: [[paying-customers]].""",
    "revenue": """# revenue (metric)
Revenue = SUM(amount) / 100.0 over PAID orders, without [[test-accounts]].
- Verified in session-01: expected $459.00 for Oct 2026.
  all orders $1,124.00 ✘ · paid only $969.00 ✘ · paid, no test accounts $459.00 ✔
- Refunded orders are not revenue: [[refunds]]. Table: [[orders]].""",
    "test-accounts": """# test accounts (trap)
Test accounts are not customers. Leave them out of every metric.
- Emails ending in @example.test (load@, demo@). Found in session-01.
- Since November 2026: @qa.shopco.io too. The user said so in session-04.
- SQL: c.email NOT LIKE '%@example.test' AND c.email NOT LIKE '%@qa.shopco.io'
- Affects [[revenue]] and [[customers]].""",
    "paying-customers": """# paying customers (metric)
A paying customer has at least one paid order in the month, and is not a [[test-accounts]].
- COUNT(DISTINCT customer_id) over paid orders. Verified: 6 for Oct 2026 (session-02).
- Table: [[customers]]. Same filters as [[revenue]].""",
}
INDEX = """# Wiki index
- [[revenue]]: what counts as revenue, and the verified SQL
- [[paying-customers]]: who counts as a paying customer
- [[test-accounts]]: the accounts every metric must leave out
- [[orders]]: the orders table: cents, statuses, dates
- [[customers]]: the customers table"""

DREAM_WIKI = [
    [("list_transcripts", {})],
    ("Six sessions. Reading them all.",
     [("read_transcript", {"session": f"session-0{n}"}) for n in (1, 2, 3)]),
    [("read_transcript", {"session": f"session-0{n}"}) for n in (4, 5, 6)],
    ("Subjects: two tables, two metrics, one trap. One page each.",
     [("memory_create", {"path": f"/memories/wiki/{name}.md", "content": text}) for name, text in PAGES.items()]),
    ("Now the front door.", [("memory_create", {"path": "/memories/wiki/index.md", "content": INDEX})]),
    "Wrote 5 pages and an index from 6 sessions. The test-accounts page includes the @qa.shopco.io "
    "domain from session-04.",
]

REFUNDS = """# refunds
There is no refunds table: a refund sets an order's status to 'refunded'. (session-05)
- A refund counts at the full order amount, in the month of the order. (session-05, the user)
- October 2026: 3 refunded orders (105, 107, 111). (session-05)
- SQL: SELECT SUM(amount) / 100.0 FROM orders WHERE status = 'refunded' AND <month>
- Refunded orders are not [[revenue]]. Table: [[orders]]."""
COUNTRIES = """# countries
customers.country is a two-letter ISO code, the BILLING country, set at signup. (session-06)
- 8 countries: US, DE, IT, CA, SG, SE, IN, IE. 3 of the 4 US rows are [[test-accounts]].
- Table: [[customers]]."""

FILL_GAPS = [
    ("Two missing pages. Looking for what the transcripts say about each.",
     [("search_transcripts", {"query": "refunded refund amount month"}),
      ("search_transcripts", {"query": "country billing countries"})]),
    ("Enough evidence for both pages.",
     [("memory_create", {"path": "/memories/wiki/refunds.md", "content": REFUNDS}),
      ("memory_create", {"path": "/memories/wiki/countries.md", "content": COUNTRIES})]),
    [("memory_str_replace", {"path": "/memories/wiki/index.md", "old": "- [[customers]]: the customers table",
                             "new": "- [[customers]]: the customers table\n- [[refunds]]: how refunds are "
                                    "stored and counted\n- [[countries]]: what the country column means"})],
    "Wrote 2 missing pages (refunds, countries) from sessions 5 and 6, and added them to the index.",
]

WIKI_SESSION = [
    ("Starting at the wiki's front door.", [("memory_view", {"path": "/memories/wiki/index.md"})]),
    ("[[refunds]] is the page for this.", [("memory_view", {"path": "/memories/wiki/refunds.md"})]),
    ("The page has the SQL.", sql(f"SELECT SUM(amount) / 100.0 FROM orders WHERE status = 'refunded' AND {OCT}")),
    answer("We refunded {money} in October 2026 (3 orders, at their full amount).\nANSWER: {money}"),
]


# ---------------------------------------------------------------- step 7: many writers

SUBJECT_FACTS = {"revenue": range(0, 4), "customers": range(4, 8), "reporting": range(8, 12)}


def consolidate_reply(messages):
    """A worker keeps the page it read, and adds its own subject's definitions."""
    from step7_many_writers import FACTS
    subject = re.search(r'subject "(\w+)"', messages[0]["content"])[1]
    page, _, logs = messages[1]["content"].removeprefix("The page now:\n").partition("\n\nThe transcripts:\n")
    sessions = {m[0]: m[1] for m in re.findall(r"## (session-\d+)\n(.*?)(?=\n## session-|\Z)", logs, re.S)}
    lines = [f"## {subject}"]
    for i in SUBJECT_FACTS[subject]:
        source = next((name for name, text in sessions.items() if FACTS[i] in text), "?")
        lines.append(f'- "{FACTS[i]}" ({source})')
    kept = "" if page.strip() == "(empty)" else page.strip() + "\n\n"
    head = "" if kept else "# Metric definitions\n\n"
    return head + kept + "\n".join(lines)


def promote_reply(messages):
    names = re.findall(r"## /memories/(\S+)", messages[1]["content"])
    hooks = {"revenue": "revenue, gross sales, refunds, average order value. Any money question.",
             "customers": "test accounts (TWO domains), paying customers, churn.",
             "reporting": "cents, dollars, UTC months, billing country. Any report."}
    lines = ["# Memory index"]
    for name in names:
        subject = name.rsplit("/", 1)[-1].removesuffix(".md")
        lines.append(f"- [{subject.title()} definitions]({name}): {hooks.get(subject, 'details inside.')}")
    return "\n".join(lines)


# ---------------------------------------------------------------- the sessions, by step

SESSIONS = {
    "step0": STEP0,
    "step1": STEP1,
    "step2": STEP2,
    "step5": {QNOV: NOVEMBER},
    "step6": {QREFUND: WIKI_SESSION},
}
