"""One-off converter: Wolfram Language data files (data/*.wl of the Wolfram version) -> JSON.

Usage:  python3 tools/wl2json.py <folder with aircraft.wl, airports.wl, config.wl, cpi.wl> [output folder]

Handles the subset of WL used by those files: associations <|k -> v, ...|>, lists {...}, strings,
integers, reals (including 1.*^-9 notation), True/False/None/Automatic/Infinity and comments (* ... *).
Integer keys (cpi.wl) become JSON string keys.  The comments of config.wl are written to docs/CONFIG.md
as a table (key path, default value, comment), because JSON has no comments.
"""
import json
import os
import re
import sys

TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comment>\(\*)
  | (?P<assoc_open><\|)
  | (?P<assoc_close>\|>)
  | (?P<rule>->)
  | (?P<punct>[{},])
  | (?P<string>"(?:[^"\\]|\\.)*")
  | (?P<number>-?\d+(?:\.\d*)?(?:\*\^-?\d+)?|-?\.\d+(?:\*\^-?\d+)?)
  | (?P<symbol>[A-Za-z$][A-Za-z0-9$]*)
""", re.X)


def tokenize(text):
    pos, line, out = 0, 1, []
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise ValueError("cannot parse at line %d: %r" % (line, text[pos:pos + 40]))
        kind = m.lastgroup
        if kind == "comment":
            depth, i = 1, pos + 2
            while depth:
                if text.startswith("(*", i):
                    depth += 1; i += 2
                elif text.startswith("*)", i):
                    depth -= 1; i += 2
                else:
                    i += 1
            body = text[pos + 2:i - 2]
            out.append(("comment", " ".join(body.split()), line))
            line += text.count("\n", pos, i)
            pos = i
            continue
        tok = m.group(kind)
        if kind != "ws":
            out.append((kind, tok, line))
        line += tok.count("\n")
        pos = m.end()
    return out


class Parser:
    def __init__(self, tokens):
        self.all = tokens
        self.toks = [t for t in tokens if t[0] != "comment"]
        self.i = 0
        self.comments = {}          # key path -> comment
        self.pending = []           # comments waiting for the next rule

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None, 0)

    def take(self, kind=None, value=None):
        t = self.peek()
        if (kind and t[0] != kind) or (value and t[1] != value):
            raise ValueError("expected %s %s, got %r at line %d" % (kind, value, t[1], t[2]))
        self.i += 1
        return t

    def value(self, path=()):
        kind, tok, line = self.peek()
        if kind == "assoc_open":
            return self.assoc(path)
        if kind == "punct" and tok == "{":
            self.take()
            out = []
            while not (self.peek()[0] == "punct" and self.peek()[1] == "}"):
                out.append(self.value(path + (str(len(out)),)))
                if self.peek()[1] == ",":
                    self.take()
            self.take("punct", "}")
            return out
        if kind == "string":
            self.take()
            return json.loads(tok)
        if kind == "number":
            self.take()
            if "*^" in tok:
                mant, exp = tok.split("*^")
                return float(mant) * 10 ** int(exp)
            return float(tok) if "." in tok else int(tok)
        if kind == "symbol":
            self.take()
            return {"True": True, "False": False, "None": None, "Null": None,
                    "Automatic": "Automatic", "Infinity": "Infinity"}.get(tok, tok)
        raise ValueError("unexpected %r at line %d" % (tok, line))

    def assoc(self, path):
        self.take("assoc_open")
        out = {}
        while self.peek()[0] != "assoc_close":
            ktok = self.peek()
            key = self.value()
            key = str(key)
            self.take("rule")
            start_line = ktok[2]
            self.attach(path + (key,), lambda c: self.last_end < c[2] < start_line)   # own-line comments before it
            self.last_end = start_line
            out[key] = self.value(path + (key,))
            end_line = self.toks[self.i - 1][2]
            self.attach(path + (key,), lambda c: start_line <= c[2] <= end_line)      # comments on its own lines
            self.last_end = end_line
            if self.peek()[1] == ",":
                self.take()
        self.take("assoc_close")
        return out

    def attach(self, path, test):
        for c in self.all:
            if c[0] == "comment" and id(c) not in self.used and test(c):
                self.comments[".".join(path)] = (self.comments.get(".".join(path), "") + " " + c[1]).strip()
                self.used.add(id(c))

    used = set()
    last_end = 0


def parse_file(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    p = Parser(tokenize(text))
    p.used = set()
    # the file's header comment (before the first token) is not attached to a key
    first_line = p.toks[0][2]
    header = [c[1] for c in p.all if c[0] == "comment" and c[2] < first_line]
    for c in p.all:
        if c[0] == "comment" and c[2] < first_line:
            p.used.add(id(c))
    p.last_end = first_line
    v = p.value()
    return v, p.comments, header


def config_markdown(cfg, comments, header):
    lines = ["# Configuration (data/config.json)", "",
             "Generated by `tools/wl2json.py` from `data/config.wl` of the Wolfram version; the comments of that file are kept here, because JSON has no comments.",
             "Every new game copies `data/config.json`, and each saved game keeps its own copy, so edits affect new games only.", ""]
    for h in header:
        if "::Package::" not in h:
            lines += ["> " + h, ""]
    lines += ["| Key | Default | Comment |", "|---|---|---|"]

    def walk(v, path):
        if isinstance(v, dict) and not (path and path[-1].isdigit()):
            if path:
                c = comments.get(".".join(path), "")
                if c:
                    lines.append("| `%s` | (group) | %s |" % (".".join(path), c.replace("|", "\\|")))
            for k, x in v.items():
                walk(x, path + [k])
        else:
            c = comments.get(".".join(path), "")
            lines.append("| `%s` | `%s` | %s |" % (".".join(path), json.dumps(v).replace("|", "\\|"), c.replace("|", "\\|")))
    walk(cfg, [])
    return "\n".join(lines) + "\n"


def main():
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    os.makedirs(out, exist_ok=True)
    for name in ("aircraft", "airports", "cpi", "config"):
        v, comments, header = parse_file(os.path.join(src, name + ".wl"))
        with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as f:
            if name == "airports" or name == "aircraft":
                f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in v) + "\n]\n")
            else:
                json.dump(v, f, indent=1, ensure_ascii=False)
                f.write("\n")
        if name == "config":
            docs = os.path.join(out, "..", "docs")
            os.makedirs(docs, exist_ok=True)
            with open(os.path.join(docs, "CONFIG.md"), "w", encoding="utf-8") as f:
                f.write(config_markdown(v, comments, header))
        print("wrote", name + ".json", "(%d entries)" % len(v))


if __name__ == "__main__":
    main()
