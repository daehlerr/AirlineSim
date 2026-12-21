#!/usr/bin/env python3
"""function_ref.py -- writes docs/FUNCTIONS.md, the function reference (to-do 256, Richard 12 Nov 2026).

    python3 tools/function_ref.py            # write docs/FUNCTIONS.md
    python3 tools/function_ref.py --check    # exit 1 if docs/FUNCTIONS.md is not what the code and the notes give now
    python3 tools/function_ref.py --missing  # list the arguments that have no description yet, by module

Every public function and method of the airlinesim package (a name that does not start with an underscore), module by
module: its signature, what it does (the first paragraph of its docstring), each argument with its type and meaning, and
what it returns. The code has no type hints, so the types and meanings come from docs/function_ref_args.json:

    "functions": {"module.function": {"args": {"name": ["type", "meaning"]}, "returns": "..."}}   # one function
    "modules":   {"module": {"name": ["type", "meaning"]}}                                         # a name in one module
    "glossary":  {"name": ["type", "meaning"]}                                                    # a name everywhere

The most particular one wins. A default value is shown with the argument. When no note gives the return value, it is read
from the function's return statements (marked "from the code"). Standard library only.
"""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(HERE, "airlinesim")
OUT = os.path.join(HERE, "docs", "FUNCTIONS.md")
NOTES = os.path.join(HERE, "docs", "function_ref_args.json")


def modules():
    """(dotted module name, path) of every module of the package, in order"""
    out = []
    for root, dirs, files in os.walk(PKG):
        dirs[:] = sorted(d for d in dirs if not d.startswith("__"))
        for f in sorted(files):
            if f.endswith(".py"):
                rel = os.path.relpath(os.path.join(root, f), HERE)[:-3].replace(os.sep, ".")
                out.append((rel[len("airlinesim."):] if rel != "airlinesim.__init__" else "__init__", os.path.join(root, f)))
    return sorted(out, key=lambda x: (x[0].count("."), x[0]))


def first_paragraph(doc):
    if not doc:
        return ""
    return " ".join(doc.strip().split("\n\n")[0].split())


def default_text(node):
    try:
        s = ast.unparse(node)
    except Exception:
        s = "..."
    return s if len(s) <= 40 else s[:37] + "..."


def default_type(node):
    if isinstance(node, ast.Constant):
        v = node.value
        return {bool: "bool", int: "int", float: "float", str: "str", type(None): ""}.get(type(v), "")
    return {ast.List: "list", ast.Dict: "dict", ast.Tuple: "tuple", ast.Set: "set"}.get(type(node), "")


def returns_from_code(fn):
    """what the return statements give, read from the code: '' when the function returns nothing"""
    kinds = []
    for n in ast.walk(fn):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and n is not fn:
            continue
        if isinstance(n, ast.Return) and n.value is not None:
            v = n.value
            if isinstance(v, ast.Constant):
                k = {bool: "bool", int: "int", float: "float", str: "str", type(None): "None"}.get(type(v.value), "value")
            elif isinstance(v, (ast.Compare, ast.BoolOp)) or (isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.Not)):
                k = "bool"
            elif isinstance(v, (ast.JoinedStr,)) or (isinstance(v, ast.BinOp) and isinstance(v.op, ast.Mod)
                                                      and isinstance(v.left, ast.Constant) and isinstance(v.left.value, str)):
                k = "str"
            elif isinstance(v, (ast.Dict, ast.DictComp)):
                k = "dict"
            elif isinstance(v, (ast.List, ast.ListComp)):
                k = "list"
            elif isinstance(v, ast.Tuple):
                k = "tuple of %d" % len(v.elts)
            elif isinstance(v, (ast.Set, ast.SetComp)):
                k = "set"
            else:
                k = "value"
            if k not in kinds:
                kinds.append(k)
    # a generator yields instead
    if any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(fn)):
        return "a generator"
    if not kinds:
        return ""
    words = {"bool": "true or false", "str": "text (str)", "int": "a whole number (int)", "float": "a number (float)",
             "dict": "a dictionary", "list": "a list", "set": "a set", "None": "None", "value": "a value"}
    parts = [words.get(k, "a " + k) for k in kinds]
    return " or ".join(parts) + " (from the code)"


def functions_of(tree):
    """(qualified name, node) of each public function and method, in source order"""
    out = []
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_"):
            out.append((n.name, n))
        elif isinstance(n, ast.ClassDef) and not n.name.startswith("_"):
            for m in n.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and (not m.name.startswith("_") or m.name == "__init__"):
                    out.append(("%s.%s" % (n.name, m.name), m))
    return out


def arguments(fn):
    """[(name, default node or None, star)] without self / cls"""
    a = fn.args
    pos = a.posonlyargs + a.args
    defs = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    out = [(x.arg, d, "") for x, d in zip(pos, defs)]
    if a.vararg:
        out.append((a.vararg.arg, None, "*"))
    out += [(x.arg, d, "") for x, d in zip(a.kwonlyargs, a.kw_defaults)]
    if a.kwarg:
        out.append((a.kwarg.arg, None, "**"))
    return [x for x in out if x[0] not in ("self", "cls")]


def load_notes():
    if os.path.exists(NOTES):
        with open(NOTES, encoding="utf-8") as f:
            return json.load(f)
    return {"glossary": {}, "modules": {}, "functions": {}}


def describe(notes, mod, qual, name):
    f = notes.get("functions", {}).get("%s.%s" % (mod, qual), {})
    for src in (f.get("args", {}), notes.get("modules", {}).get(mod, {}), notes.get("glossary", {})):
        if name in src:
            return src[name]
    return None


def esc(s):
    return s.replace("|", "\\|")


def build(notes):
    lines, missing, nfun, narg, ndesc = [], [], 0, 0, 0
    body = []
    for mod, path in modules():
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        fns = functions_of(tree)
        if not fns:
            continue
        body.append("## %s\n" % mod)
        md = first_paragraph(ast.get_docstring(tree))
        if md:
            body.append(md + "\n")
        for qual, fn in fns:
            nfun += 1
            args = arguments(fn)
            sig = ", ".join(("%s%s" % (star, name)) + ("=%s" % default_text(d) if d is not None else "") for name, d, star in args)
            body.append("### %s.%s(%s)\n" % (mod, qual, sig))
            doc = first_paragraph(ast.get_docstring(fn))
            if doc:
                body.append(doc + "\n")
            if args:
                body.append("| Argument | In words | Type | Meaning, values allowed, default |\n|---|---|---|---|")
                for name, d, star in args:
                    narg += 1
                    got = describe(notes, mod, qual, name)
                    if got:
                        ndesc += 1
                        typ, meaning = got[0], got[1]
                    else:
                        missing.append((mod, qual, name))
                        typ, meaning = default_type(d) if d is not None else "", "(not yet described)"
                    if star == "*":
                        typ = "any number of " + (typ or "values")
                    elif star == "**":
                        typ = "named values" + (" (%s)" % typ if typ else "")
                    words, _, rest = meaning.partition(": ")
                    dflt = ("default %s" % default_text(d)) if d is not None else ""
                    rest = "; ".join(x for x in (rest, dflt) if x)
                    body.append("| %s%s | %s | %s | %s |" % (star, name, esc(words), esc(typ), esc(rest)))
                body.append("")
            ret = notes.get("functions", {}).get("%s.%s" % (mod, qual), {}).get("returns")
            if ret is None:
                ret = returns_from_code(fn) or "nothing (None)"
            body.append("Returns: %s\n" % ret)
    head = ["# AirlineSim function reference",
            "",
            "Generated by `tools/function_ref.py` from the code and the notes in `docs/function_ref_args.json` (to-do 256). "
            "Do not edit this file by hand: change the code's docstrings or the notes and run "
            "`python3 tools/function_ref.py` again. The test suite fails when this file is out of date.",
            "",
            "Every public function and method of the `airlinesim` package (names without a leading underscore), module by "
            "module. The game state's records (Player, Aircraft, Route and the others in ARCHITECTURE.md section 2) are "
            "Python dictionaries, not classes, so they have no methods or getters and setters of their own: the functions "
            "below create, read and change them, and `state.WRITERS` names the module allowed to change each field. "
            "Section 2 of ARCHITECTURE.md lists, for each record, the functions that create and change it.",
            "",
            "For each function: its signature as written in the code (a default value after =), what it does (the first "
            "paragraph of its docstring), a table of its arguments, and what it returns. The code keeps its short argument "
            "names (p for an airline, rid for a route, q for a page's query); the table gives each its name in words, its "
            "type, its meaning with the values it may take, and its default. "
            "Types are Python's: str, int, float, bool, list, dict, tuple; \"airline id\" and the other ids are str. A "
            "return value marked \"from the code\" is read from the function's return statements.",
            "",
            "%d functions and methods in %d modules; %d arguments, %d of them described." % (
                nfun, sum(1 for b in body if b.startswith("## ")), narg, ndesc),
            ""]
    # the documents name no to-do numbers (the code's comments keep them)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from no_todo import scrub
    return scrub("\n".join(head + body) + "\n"), missing


def main():
    notes = load_notes()
    text, missing = build(notes)
    if "--missing" in sys.argv:
        by = {}
        for mod, qual, name in missing:
            by.setdefault(mod, []).append("%s.%s" % (qual, name))
        for mod in sorted(by, key=lambda m: -len(by[m])):
            print("%-24s %4d  %s" % (mod, len(by[mod]), " ".join(by[mod][:12])))
        print("missing %d" % len(missing))
        return 0
    if "--check" in sys.argv:
        old = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if old != text:
            print("docs/FUNCTIONS.md is out of date: run python3 tools/function_ref.py")
            return 1
        print("docs/FUNCTIONS.md is up to date")
        return 0
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote %s (%d arguments not yet described)" % (OUT, len(missing)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
