"""rates.py -- interest rates from history (federation stage F1).

data/interest_rates.json holds five United States series by year, in percent per year, each the average of the year's
published figures (datafeeds.py brings them up to date from FRED; How It Works says how to do it by hand):

  short           three-month Treasury bill                       from 1934
  prime           bank prime loan rate                            from 1949
  corporate_aaa   Moody's seasoned Aaa corporate bond yield       from 1919
  corporate_baa   Moody's seasoned Baa corporate bond yield       from 1919
  municipal       Bond Buyer index of 20 municipal bonds          1953 to 2016

Stage F1 uses them for one thing only: valuing deals (valuation.py). No interest is charged or paid by them. A rate
is asked for a year; where the series has no figure for that year the answer says so in words: before the series
begins there is no rate (None), and after its last year the last figure is held.
"""
import json
import os

KINDS = ("short", "prime", "corporate_aaa", "corporate_baa", "municipal")
WORDS = {"short": "the three-month Treasury bill rate", "prime": "the bank prime loan rate",
         "corporate_aaa": "Moody's Aaa corporate bond yield", "corporate_baa": "Moody's Baa corporate bond yield",
         "municipal": "the Bond Buyer index of 20 municipal bonds"}
VALUING = "corporate_baa"      # the rate an airline values a deal at in stage F1: what a company of its kind paid for long money
_T = {"tables": None}


def forget():
    """the file has changed (an update): read it again when next asked"""
    _T["tables"] = None


def tables():
    """{kind: {year: percent per year}}; {} for a kind the file does not hold, and for every kind when there is no file"""
    if _T["tables"] is None:
        from .data import data_directory
        p = os.path.join(data_directory(), "interest_rates.json")
        t = {}
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            t = {k: {int(y): float(v) for y, v in (d.get("PercentPerYear") or {}).get(k, {}).items()} for k in KINDS}
        _T["tables"] = {k: t.get(k, {}) for k in KINDS}
    return _T["tables"]


def rate(kind, year):
    """(percent per year or None, words): the rate of that kind for the year. None when it is not known (no table, or
    a year before the series begins), with the reason in words; after the series's last year its last figure, said so"""
    t = tables().get(kind) or {}
    name = WORDS.get(kind, kind)
    if not t:
        return None, "not calculated: the game has no table of %s (data/interest_rates.json)" % name
    if year in t:
        return t[year], "%s, %d average: %.2f%%" % (name, year, t[year])
    first, last = min(t), max(t)
    if year < first:
        return None, "not calculated: %s begins in %d" % (name, first)
    if year > last:
        return t[last], "%s: its last figure (%d, %.2f%%), since the table ends there" % (name, last, t[last])
    near = max(y for y in t if y < year)
    return t[near], "%s: no figure for %d; the figure of %d (%.2f%%)" % (name, year, near, t[near])


def published(year):
    """what the bank's yearly terms say of the rates: {kind: percent or None}"""
    return {k: rate(k, year)[0] for k in KINDS}
