"""tools/companion.py -- writes docs/AI_COMPANION.md (build 56, to-do 158, Richard): the file a player gives an AI assistant
so it can answer questions about AirlineSim. It is put together from three parts, so it stays up to date with every build:

    Part 1  docs/AI_COMPANION_CORE.md   the briefing for the assistant (kept by hand, checked every build)
    Part 2  docs/BUILD_HISTORY.md       its latest entries (the last LATEST builds)
    Part 3  docs/HOW_IT_WORKS.md        the whole manual, its index and notes included

    python3 tools/companion.py            write docs/AI_COMPANION.md
    python3 tools/companion.py --check    exit 1 if docs/AI_COMPANION.md is not what it would write (the tests run this)

The PDF (docs/AI_COMPANION.pdf) is made from the .md with the other documents' PDFs.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, "docs")
OUT = os.path.join(DOCS, "AI_COMPANION.md")
LATEST = 6


def read(name):
    with open(os.path.join(DOCS, name), encoding="utf-8") as f:
        return f.read()


def build_label():
    sys.path.insert(0, ROOT)
    from airlinesim import BUILD
    return BUILD


def demote(text, by=1):
    """headings one level down (## -> ###), so a document fits under a part heading"""
    return re.sub(r"(?m)^(#{1,5}) ", lambda m: "#" * (len(m.group(1)) + by) + " ", text)


def history_part():
    t = read("BUILD_HISTORY.md")
    blocks = re.split(r"(?m)^(?=## Build )", t)
    entries = [b.strip() for b in blocks[1:]][:LATEST]
    return "\n\n".join(demote(e, 1) for e in entries)


def manual_part():
    t = read("HOW_IT_WORKS.md")
    lines = t.splitlines()
    # drop the manual's own title and byline (its first lines up to the first ## heading); the part heading replaces them
    k = next((i for i, x in enumerate(lines) if x.startswith("## ")), 0)
    return demote("\n".join(lines[k:]).strip(), 1)


def companion_text():
    b = build_label()
    core = read("AI_COMPANION_CORE.md").strip()
    head, _, rest = core.partition("\n")
    core = head + "\n\n*Build %s.*\n" % b + rest
    return (core + "\n\n## Part 2. What the latest builds changed\n\n*From docs/BUILD_HISTORY.md: the latest %d builds, newest "
            "first. Earlier builds are in that file.*\n\n" % LATEST + history_part()
            + "\n\n## Part 3. How the game works (the game's manual)\n\n*The whole text of docs/HOW_IT_WORKS.md for this build. "
            "Its section numbers (1.2, 11.4 ...) are the ones to quote; its links point within this part.*\n\n"
            + manual_part() + "\n")


def main():
    text = companion_text()
    if "--check" in sys.argv:
        try:
            with open(OUT, encoding="utf-8") as f:
                ok = f.read() == text
        except OSError:
            ok = False
        print("docs/AI_COMPANION.md is up to date" if ok else "docs/AI_COMPANION.md is out of date: run python3 tools/companion.py")
        sys.exit(0 if ok else 1)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    words = len(text.split())
    print("wrote %s: %d characters, %d words, about %d thousand tokens" % (OUT, len(text), words, round(len(text) / 4000)))


if __name__ == "__main__":
    main()
