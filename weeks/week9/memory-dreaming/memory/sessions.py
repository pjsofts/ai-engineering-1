# sessions.py — one session = one fresh conversation = one question.
#
# Every session starts with an EMPTY conversation. Whatever the agent knows
# from earlier sessions, it has to get from disk: that is what memory means here.
#
#   run_session(question, system, tools)   ask, answer, get graded, maybe learn
#   questions(task)                        one line of the input = one session
#   report(sessions)                       the scoreboard
from dataclasses import dataclass

import shop
from agent import run_agent
from transcripts import new_transcript

ANALYST = """You are a data analyst for a small online shop.
Answer the question using run_sql. Be brief.
End your reply with one line: ANSWER: <the value>"""


@dataclass
class Session:
    name: str              # session-01, session-02, ...
    question: str
    answer: str
    expected: str | None   # None: a question the grader doesn't know
    correct: bool | None


def run_session(question, system, tools, graded=True):
    transcript = new_transcript()                   # a fresh conversation, saved to disk
    transcript.append({"role": "system", "content": system})
    transcript.append({"role": "user", "content": question})
    answer = run_agent(transcript, tools)

    correct = shop.grade(question, answer)
    if graded and correct is not None:              # the grader speaks: a chance to learn
        transcript.append({"role": "user", "content": feedback(question, correct)})
        run_agent(transcript, tools)
    return Session(transcript.path.stem, question, answer, shop.expected(question), correct)


def feedback(question, correct):
    if correct:
        return "Graded: CORRECT. This session ends after your reply."
    return (f"Graded: WRONG. The expected answer was {shop.expected(question)}. "
            "This session ends after your reply.")


def questions(task):
    return [line.strip() for line in task.splitlines() if line.strip()]


def report(sessions):
    lines = []
    for s in sessions:
        mark = {True: "✔", False: "✘", None: "?"}[s.correct]
        said = s.answer.split("ANSWER:")[-1].strip() if "ANSWER:" in s.answer else "(no answer)"
        lines.append(f"{s.name}  {mark}  {s.question}  said {said} · expected {s.expected}")
    right = sum(s.correct is True for s in sessions)
    lines.append(f"Score: {right} of {len(sessions)}")
    return "\n".join(lines)
