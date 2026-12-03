# wiki.py — layer 2: a wiki is pages plus [[links]]. lint() checks the map.
#
# One page per subject (a table, a metric, a trap), written by a dream.
# Links turn a pile of notes into something you can walk: start at index,
# follow a link, land on exactly the page you need.
import re
from dataclasses import dataclass, field

import home

LINK = re.compile(r"\[\[([\w-]+)\]\]")


@dataclass
class Lint:
    pages: dict = field(default_factory=dict)    # page -> the pages it links to
    broken: list = field(default_factory=list)   # (page, link) where the link goes nowhere
    orphans: list = field(default_factory=list)  # pages nothing links to

    def summary(self):
        links = sum(len(to) for to in self.pages.values())
        return (f"{len(self.pages)} pages · {links} links · "
                f"{len(self.broken)} broken · {len(self.orphans)} orphans")


def lint(folder="wiki"):
    root = home.memories() / folder
    pages = {p.stem: LINK.findall(p.read_text()) for p in sorted(root.glob("*.md"))}
    broken = [(page, link) for page, links in pages.items() for link in links if link not in pages]
    linked = {link for links in pages.values() for link in links}
    orphans = [page for page in pages if page not in linked and page != "index"]
    return Lint(pages, broken, orphans)
