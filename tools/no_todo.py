"""Richard 7 Dec 2026: the game's documents (all but the build history and the planning documents) and the game's own
help texts name no to-do numbers. scrub(text) takes them out of a text; python3 tools/no_todo.py FILE... cleans files in
place; --check lists what is left."""
import re
import sys

T = r"[Tt]o-dos? \d+[a-z]?(?:\.\d+)?(?: part \d+)?(?:(?:, | and |-)\d+[a-z]?)*"
RULES = [
    # a whole parenthetical that is only history: (build 56, to-do 155), (to-do 239), (to-do 165, Richard), (to-dos 58, 76)
    (re.compile(r"\s*\((?:[Ss]ince )?(?:[Bb]uild \w+,? )?" + T + r"(?:, (?:Richard|on by default)[^()]*?)?(?:[;,][^()]*)?\)"), ""),
    # a table cell or sentence that starts with it: "Build 103 (to-do 506): ", "To-do 467: ", "to-do 274: "
    (re.compile(r"(?<=\| )(?:[Bb]uild \w+ )?" + T + r"(?: \([^)]*\))?: "), ""),
    (re.compile(r"(?<=\| )[Bb]uild \w+ (?=\|)"), ""),
    (re.compile(r"(?<=\| )[Bb]uild \w+(?: \([^)]*\))?: "), ""),
    # inside a parenthetical: "(..., to-do 239)", "(...; to-do 239)"
    (re.compile(r"[,;] " + T + r"(?=\))"), ""),
    (re.compile(r"the (rule|formula) before " + T), r"the older \1"),
    (re.compile(r"\b(?:since|before) " + T), "earlier"),
    (re.compile(r"\b[Ss]ince " + T + r" also\b"), "There is also"),
    (re.compile(r"\(" + T + r" first\)\s*"), ""),
    (re.compile(r" ?\b" + T + r"\b"), ""),
]


# the punctuation a number taken out of the middle of a sentence leaves behind
TIDY = [(re.compile(r"\(\s*[,;:]\s*"), "("), (re.compile(r"\s*[,;:]\s*\)"), ")"), (re.compile(r"\s*\(\s*\)"), ""),
        (re.compile(r",\s*,"), ","), (re.compile(r"\.\s*,\s*"), ". "), (re.compile(r"(?m)^(\s*[-*]?\s*): "), r"\1"),
        (re.compile(r"\s's\b"), ""), (re.compile(r":\s+and\b"), ":"), (re.compile(r"\(\s+"), "(")]


def scrub(text):
    for rx, new in RULES:
        text = rx.sub(new, text)
    for rx, new in TIDY:
        text = rx.sub(new, text)
    return text


def left(text):
    return re.findall(r".{0,40}[Tt]o-dos? \d+.{0,20}", text)


if __name__ == "__main__":
    check = "--check" in sys.argv
    for f in [a for a in sys.argv[1:] if not a.startswith("--")]:
        s = open(f, encoding="utf-8").read()
        if check:
            for x in left(s):
                print(f, x)
            continue
        t = scrub(s)
        if t != s:
            open(f, "w", encoding="utf-8").write(t)
