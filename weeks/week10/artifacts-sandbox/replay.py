"""Replay mode: answers every model call without a key or a network.

Each step has a script: the replies a model gives for the example input,
one per turn of the loop. The tools still run for real: artifacts are
really written and served, the dev server really starts, and run_code
really runs in the sandbox. Other inputs ask you to switch to Live.
"""
import re

from llm import Reply, ToolCall

NO_RECORDING = "(Replay has no recorded answer for this input. Switch to Live (M) to ask the model.)"

WEEKLY = [116, 131, 148, 164, 190, 237, 292, 350]           # data/signups.csv
BY_SOURCE = {                                                # data/log/*.csv
    "search":   [66, 74, 77, 74, 77, 85, 97, 102],
    "social":   [26, 33, 46, 62, 84, 112, 151, 202],
    "referral": [24, 24, 25, 28, 29, 40, 44, 46],
}


class Replay:
    def __init__(self, step):
        self.step = step.split("_")[0]
        self.ids = 0

    def chat(self, messages, tools):
        system = messages[0]["content"]
        user = last_user_message(messages)
        turn = turns_since_user(messages)
        if self.step == "step3":
            return self.reply(dev_server(messages)) if "dev server" in user else Reply(NO_RECORDING)
        script = pick_script(self.step, system, user, first_user_message(messages))
        if script is None:
            return Reply(NO_RECORDING)
        if turn >= len(script):
            return Reply("Done.")
        return self.reply(script[turn])

    def reply(self, turn):
        """A script turn is a string (the answer) or a list of (tool, args)."""
        if isinstance(turn, str):
            return Reply(turn)
        calls = []
        for name, args in turn:
            self.ids += 1
            calls.append(ToolCall(f"call_{self.ids}", name, args))
        return Reply("", calls)


def first_user_message(messages):
    return next(m["content"] for m in messages if m["role"] == "user")


def last_user_message(messages):
    return [m for m in messages if m["role"] == "user"][-1]["content"]


def turns_since_user(messages):
    start = max(i for i, m in enumerate(messages) if m["role"] == "user")
    return sum(1 for m in messages[start:] if m["role"] == "assistant")


def pick_script(step, system, user, first):
    """The script for this conversation, or None when this input has no recording."""
    if step in ("step0", "step1", "step2") and "weekly signups" not in first.lower():
        return None
    if step == "step0":
        return WALL
    if step == "step1":
        return ARTIFACT
    if step == "step2":
        if user.startswith("Make the bars blue"):
            return BLUE
        if user.startswith("Write the number"):
            return LABELS
        return FIRST_PAGE
    if step == "step5":
        if "grew fastest" not in first:
            return None
        return CODE_MODE if "run_code" in system else TOOL_CHAIN
    return None


# ---------------------------------------------------------------- charts the "model" writes

def bar_chart(color="#9aa3b2", numbers=False):
    """An SVG bar chart of the weekly totals, like a model would write it."""
    width, height, left, bottom, bar = 640, 360, 56, 310, 52
    top = max(WEEKLY)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
             f'font-family="system-ui, sans-serif">',
             f'  <rect width="{width}" height="{height}" fill="#ffffff"/>',
             f'  <text x="{left}" y="34" font-size="20" font-weight="700" fill="#1d2a44">'
             f'Weekly signups</text>',
             f'  <line x1="{left}" y1="{bottom}" x2="{width - 20}" y2="{bottom}" stroke="#c9ced6"/>']
    for i, value in enumerate(WEEKLY):
        h = round(value / top * 240)
        x = left + 12 + i * 70
        parts.append(f'  <rect x="{x}" y="{bottom - h}" width="{bar}" height="{h}" rx="4" fill="{color}"/>')
        parts.append(f'  <text x="{x + bar / 2}" y="{bottom + 22}" font-size="13" '
                     f'text-anchor="middle" fill="#4b5568">W{i + 1}</text>')
        if numbers:
            parts.append(f'  <text x="{x + bar / 2}" y="{bottom - h - 8}" font-size="14" font-weight="600" '
                         f'text-anchor="middle" fill="#1d2a44">{value}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def chart_page(svg, note):
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Weekly signups</title>
<style>
  body {{ margin: 0; padding: 24px; font-family: system-ui, sans-serif; background: #f5f6f3; color: #1d2a44; }}
  .card {{ max-width: 680px; margin: auto; background: #fff; border-radius: 12px; padding: 16px;
           box-shadow: 0 6px 20px rgba(29,42,68,.12); }}
  p {{ color: #4b5568; margin: 8px 8px 0; }}
</style>
</head>
<body>
<div class="card">
{svg}
<p>{note}</p>
</div>
</body>
</html>
"""


def line_chart():
    """An SVG line chart: weekly signups per source."""
    width, height, left, bottom = 640, 360, 56, 300
    colors = {"search": "#2a6fdb", "social": "#d42f26", "referral": "#0f8f80"}
    top = 210
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
             f'font-family="system-ui, sans-serif">',
             f'  <rect width="{width}" height="{height}" fill="#ffffff"/>',
             f'  <text x="{left}" y="34" font-size="20" font-weight="700" fill="#1d2a44">'
             f'Signups per week, by source</text>',
             f'  <line x1="{left}" y1="{bottom}" x2="{width - 90}" y2="{bottom}" stroke="#c9ced6"/>']
    for i in range(8):
        parts.append(f'  <text x="{left + 10 + i * 64}" y="{bottom + 22}" font-size="13" '
                     f'text-anchor="middle" fill="#4b5568">W{i + 1}</text>')
    for source, values in BY_SOURCE.items():
        points = " ".join(f"{left + 10 + i * 64},{bottom - round(v / top * 230)}" for i, v in enumerate(values))
        parts.append(f'  <polyline points="{points}" fill="none" stroke="{colors[source]}" stroke-width="3"/>')
        y = bottom - round(values[-1] / top * 230)
        parts.append(f'  <text x="{left + 10 + 7 * 64 + 10}" y="{y + 5}" font-size="14" font-weight="600" '
                     f'fill="{colors[source]}">{source}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


# ---------------------------------------------------------------- step 0: the wall of text

WALL = [
    [("read_file", {"path": "data/signups.csv"})],
    "Here is a bar chart of your weekly signups, as SVG:\n\n```svg\n" + bar_chart() + "\n```\n\n"
    "Save it as chart.svg and open it in a browser to see it.",
]

# ---------------------------------------------------------------- step 1: artifacts

ARTIFACT = [
    [("read_file", {"path": "data/signups.csv"})],
    [("write_artifact", {"name": "weekly signups", "kind": "svg", "content": bar_chart()})],
    "Your chart is ready: http://localhost:4610/weekly-signups.svg\n"
    "Signups tripled in 8 weeks, from 116 to 350.",
]

# ---------------------------------------------------------------- step 2: live preview

NOTE = "Signups tripled in 8 weeks: from 116 in week 1 to 350 in week 8."


def page_turn(color, numbers):
    return [("write_artifact", {"name": "signups", "kind": "html",
                                "content": chart_page(bar_chart(color, numbers), NOTE)})]


FIRST_PAGE = [
    [("read_file", {"path": "data/signups.csv"})],
    page_turn("#9aa3b2", False),
    "The chart is live at http://localhost:4610/signups.html",
]

BLUE = [
    page_turn("#2a6fdb", False),
    "Done: the bars are blue.",
]

LABELS = [
    page_turn("#2a6fdb", True),
    "Done: each bar shows its number.",
]

# ---------------------------------------------------------------- step 3: background tasks
# The task id is only known when run_background answers, so this script
# looks at the conversation instead of using a fixed list.


def dev_server(messages):
    results = [m["content"] for m in messages if m["role"] == "tool"]
    started = [re.search(r"Started (t_\w+)", r) for r in results]
    task_id = next((m.group(1) for m in started if m), None)
    if not results:
        return [("run_command", {"command": "python devserver.py"})]
    if task_id is None:
        return [("run_background", {"command": "python devserver.py"})]
    if "Ready" not in results[-1]:
        return [("task_output", {"task_id": task_id})]
    return (f"The dev server is ready on http://localhost:8000 (task {task_id}). "
            "It keeps running in the background, so I can keep working.")


# ---------------------------------------------------------------- step 5: code mode

# The tool chain answer below is what gpt-4o-mini really said (recorded 2026-12-05):
# it read all 8 files in ONE turn, then counted 1,628 rows in its head. The real
# week 8 social count is 202, not 35. The winner is right; every number is wrong.
TOOL_CHAIN_ANSWER = "To find the fastest-growing signup source over the 8 weeks, I will aggregate the weekly totals for each source. Here's the breakdown:\n\n### Weekly signups by source:\n\n1. **Week 1:**\n   - Search: 61\n   - Social: 20\n   - Referral: 17\n\n2. **Week 2:**\n   - Search: 72\n   - Social: 32\n   - Referral: 27\n\n3. **Week 3:**\n   - Search: 68\n   - Social: 30\n   - Referral: 20\n\n4. **Week 4:**\n   - Search: 74\n   - Social: 36\n   - Referral: 22\n\n5. **Week 5:**\n   - Search: 65\n   - Social: 29\n   - Referral: 28\n\n6. **Week 6:**\n   - Search: 77\n   - Social: 45\n   - Referral: 30\n\n7. **Week 7:**\n   - Search: 72\n   - Social: 39\n   - Referral: 33\n\n8. **Week 8:**\n   - Search: 74\n   - Social: 35\n   - Referral: 36\n\n### Summary of totals:\n\n- **Search**:  x =  74 (total signups)         Growth Rate: 22%\n- **Social**:  y =  35 (total signups)        Growth Rate: 75%\n- **Referral**:  z =  36 (total signups)      Growth Rate: 22%\n\n### Growth:\n- **Social** saw the most significant increase, showcasing consistent growth over the 8 weeks.\n\n### Conclusion:\n**Social** was the fastest-growing signup source over the 8-week period."

TOOL_CHAIN = [
    [("list_files", {})],
    [("read_file", {"path": f"data/log/week{n:02d}.csv"}) for n in range(1, 9)],
    TOOL_CHAIN_ANSWER,
]

PROGRAM = '''import csv
import glob
from collections import Counter

SOURCES = ["search", "social", "referral"]
weeks = []
for path in sorted(glob.glob("data/log/*.csv")):
    totals = Counter()
    for row in csv.DictReader(open(path)):
        totals[row["source"]] += 1          # one row = one signup
    weeks.append(totals)

print("week", *SOURCES, sep="\t")
for number, totals in enumerate(weeks, start=1):
    print(number, *[totals[source] for source in SOURCES], sep="\t")

for source in SOURCES:
    print(f"{source}: {weeks[-1][source] / weeks[0][source]:.1f}x")
'''

CODE_MODE = [
    [("list_files", {})],
    [("run_code", {"code": PROGRAM})],
    [("write_artifact", {"name": "signups by source", "kind": "svg", "content": line_chart()})],
    "Social grew fastest: 26 signups in week 1, 202 in week 8 (7.8x). "
    "Search grew 1.5x and referral 1.9x. "
    "Chart: http://localhost:4610/signups-by-source.svg",
]
