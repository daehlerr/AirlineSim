"""datafeeds.py -- historical data the Game Admin can bring up to date from online sources (to-do 459, build 79;
airline pay, to-do 460, build 80).

Fuel prices (to-do 458): data/fuel_price.json holds the airlines' price of jet fuel by year. It is built from three
yearly series of the US Energy Information Administration (EIA), whose web pages are listed in data/data_sources.json:

  jet_wholesale  kerosene-type jet fuel, wholesale/resale price by refiners (from 1978)
  crude          US crude oil first purchase price (from 1859), for the years before jet_wholesale begins
  jet_spot       US Gulf Coast kerosene-type jet fuel spot price, for the years after jet_wholesale ends

Before jet_wholesale's first year the price is crude's times the ratio of the two in that first year (per gallon,
42 gallons a barrel); after its last year it is jet_spot's times SpotMargin (1.03). The Game Admin may change the
links on the Settings page (Utilities) when EIA moves a page; every link is checked before it is used, and nothing is
written unless all three give a usable table.

Airline pay (to-do 460, build 80): data/labor_cost.json holds the US air transportation industry's wages and salaries
per full-time equivalent employee by year, from the US Bureau of Economic Analysis's national accounts, read as CSV
files from FRED (Federal Reserve Bank of St. Louis). Three series cover 1948-1987 and 1987-2000 (by the old industry
codes, SIC) and 1998 on (NAICS); each later one is joined to the one before at the first year they share.

Interest rates (federation stage F1): data/interest_rates.json holds five United States series by year, each the
average of the year's monthly (or weekly) figures, read as CSV files from FRED: the three-month Treasury bill (short),
the bank prime loan rate (prime), Moody's seasoned Aaa and Baa corporate bond yields (corporate_aaa, corporate_baa) and
the Bond Buyer index of 20 municipal bonds (municipal). In stage F1 they are used for one thing only: valuing deals.
"""
import json
import os
import re
import shutil
import urllib.request

from .state import S

FUEL_FILE = "fuel_price.json"
SOURCES_FILE = "data_sources.json"
DEFAULT_LINKS = {
    "jet_wholesale": "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EMA_EPJK_PWG_NUS_DPG&f=A",
    "crude": "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=F000000__3&f=A",
    "jet_spot": "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EER_EPJK_PF4_RGC_DPG&f=A",
}
LINK_WORDS = {
    "jet_wholesale": "Jet fuel, wholesale price by refiners (dollars per gallon, yearly)",
    "crude": "Crude oil, first purchase price (dollars per barrel, yearly), for the years before",
    "jet_spot": "Jet fuel, Gulf Coast spot price (dollars per gallon, yearly), for the years after",
}
FIRST_YEAR = 1946

LABOR_FILE = "labor_cost.json"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
LABOR_LINKS = {
    "pay_1948": FRED + "J4443C0A052NBEA",
    "pay_1987": FRED + "B4443C0A052NBEA",
    "pay_1998": FRED + "N4444C0A052NBEA",
}
LABOR_WORDS = {
    "pay_1948": "Wages and salaries per full-time employee, air transportation, 1948-1987 (dollars, yearly)",
    "pay_1987": "Wages and salaries per full-time employee, air transportation, 1987-2000 (dollars, yearly)",
    "pay_1998": "Wages and salaries per full-time employee, air transportation, 1998 on (dollars, yearly)",
}
RATE_FILE = "interest_rates.json"
RATE_LINKS = {
    "short": FRED + "TB3MS",
    "prime": FRED + "MPRIME",
    "corporate_aaa": FRED + "AAA",
    "corporate_baa": FRED + "BAA",
    "municipal": FRED + "WSLB20",
}
RATE_WORDS = {
    "short": "Three-month Treasury bill, secondary market rate (percent per year, monthly)",
    "prime": "Bank prime loan rate (percent per year, monthly)",
    "corporate_aaa": "Moody's seasoned Aaa corporate bond yield (percent per year, monthly)",
    "corporate_baa": "Moody's seasoned Baa corporate bond yield (percent per year, monthly)",
    "municipal": "Bond Buyer index of 20 municipal bonds (percent per year, weekly)",
}
# the data sets the Settings page offers: {key: (title, links, words, file)}
SETS = {"FuelPrices": ("fuel prices", DEFAULT_LINKS, LINK_WORDS, FUEL_FILE),
        "LaborCost": ("airline pay", LABOR_LINKS, LABOR_WORDS, LABOR_FILE),
        "InterestRates": ("interest rates", RATE_LINKS, RATE_WORDS, RATE_FILE)}


def _data_dir():
    from .data import data_directory
    return data_directory()


# the sources file in use: None is data/data_sources.json (the tests point it at a copy of their own, so that test
# processes running side by side never change the file another one is reading)
SOURCES_PATH = [None]


def _sources_path():
    return SOURCES_PATH[0] or os.path.join(_data_dir(), SOURCES_FILE)


def write_json(p, d):
    """writes d to file p in one step: a reader sees the old file or the new one, never a half-written one"""
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(d, indent=1) + "\n")
    os.replace(tmp, p)


def _read_sources(p):
    """the sources file as written, or {} when there is none; one more try after a moment if it cannot be read (it was
    being replaced on a slow disk), then an error that names the file"""
    import time
    for k in range(2):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
        except ValueError:
            if k:
                raise ValueError("%s cannot be read: it is not a whole JSON file" % p)
            time.sleep(0.2)
    return {}


def sources():
    """{"FuelPrices": {"Links": {name: url}, "SpotMargin": 1.03, "Checked": {...}}} from data/data_sources.json, with
    the default links for any missing"""
    d = _read_sources(_sources_path())
    fp = d.setdefault("FuelPrices", {})
    links = fp.setdefault("Links", {})
    for k, v in DEFAULT_LINKS.items():
        links.setdefault(k, v)
    fp.setdefault("SpotMargin", 1.03)
    fp.setdefault("Checked", {})
    lc = d.setdefault("LaborCost", {})
    ll = lc.setdefault("Links", {})
    for k, v in LABOR_LINKS.items():
        ll.setdefault(k, v)
    lc.setdefault("Checked", {})
    ir = d.setdefault("InterestRates", {})
    il = ir.setdefault("Links", {})
    for k, v in RATE_LINKS.items():
        il.setdefault(k, v)
    ir.setdefault("Checked", {})
    return d


def save_sources(d):
    write_json(_sources_path(), d)


def valid_url(u):
    """an http(s) address with a host and no spaces"""
    return bool(re.match(r"^https?://[A-Za-z0-9.-]+(:\d+)?(/\S*)?$", (u or "").strip()))


def set_link(name, url, which="FuelPrices"):
    """the Game Admin changes one link of a data set; returns a message"""
    if which not in SETS:
        return "Rejected: there is no data set called %s." % which
    _t, links, words, _f = SETS[which]
    if name not in links:
        return "Rejected: there is no source called %s." % name
    url = (url or "").strip()
    if not url:
        url = links[name]
    if not valid_url(url):
        return "Rejected: %s is not a web address (it must start with https:// or http://)." % url
    d = sources()
    d[which]["Links"][name] = url
    d[which]["Checked"].pop(name, None)
    save_sources(d)
    return "OK: the link for %s is now %s%s. Check the links before updating." % (
        words[name].split(" (")[0], url, " (the original)" if url == links[name] else "")


def parse_eia_annual(text):
    """{year: value} from an EIA "LeafHandler" yearly page: one row per decade ("1970's") with ten cells Year-0 to
    Year-9; empty cells and NA are left out"""
    out = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, flags=re.S | re.I):
        cells = [re.sub(r"<[^>]+>|&nbsp;", " ", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S | re.I)]
        if len(cells) != 11:
            continue
        m = re.match(r"^(\d{3})0's$", cells[0])
        if not m:
            continue
        dec = int(m.group(1)) * 10
        for i, c in enumerate(cells[1:]):
            c = c.replace(",", "")
            if re.match(r"^-?\d+(\.\d+)?$", c):
                out[dec + i] = float(c)
    return out


def fetch(url, timeout=30):
    """(text, None) or (None, why)"""
    from . import BUILD
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AirlineSim/%s (historical data update)" % BUILD})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status != 200:
                return None, "the site answered %d" % r.status
            return r.read().decode("utf-8", errors="replace"), None
    except Exception as e:      # no network, a moved page, a refusal: said in words, never a crash
        return None, str(getattr(e, "reason", None) or e)


def parse_fred_csv(text):
    """{year: value} from a FRED CSV download (a header line, then "date,value" lines; "." for a missing value)"""
    out = {}
    for line in text.splitlines()[1:]:
        parts = line.strip().split(",")
        if len(parts) >= 2 and re.match(r"^\d{4}-", parts[0]):
            try:
                out[int(parts[0][:4])] = float(parts[1])
            except ValueError:
                pass
    return out


def parse_fred_mean(text):
    """{year: the average of the year's values} from a FRED CSV download of a monthly or weekly series ("." for a
    missing value is left out)"""
    by = {}
    for line in text.splitlines()[1:]:
        parts = line.strip().split(",")
        if len(parts) >= 2 and re.match(r"^\d{4}-", parts[0]):
            try:
                by.setdefault(int(parts[0][:4]), []).append(float(parts[1]))
            except ValueError:
                pass
    return {y: sum(v) / len(v) for y, v in by.items()}


def parser(which):
    return {"LaborCost": parse_fred_csv, "InterestRates": parse_fred_mean}.get(which, parse_eia_annual)


def check_links(timeout=30, which="FuelPrices"):
    """[{"name", "url", "ok", "years", "first", "last", "why"}] for every source of a data set: the page must answer and
    hold a yearly table of at least 10 years. Kept in data/data_sources.json (Checked) for the page."""
    import time
    d = sources()
    out = []
    parse = parser(which)
    for name, url in d[which]["Links"].items():
        r = {"name": name, "url": url, "ok": False, "years": 0, "first": None, "last": None, "why": ""}
        if not valid_url(url):
            r["why"] = "not a web address"
        else:
            text, why = fetch(url, timeout)
            if text is None:
                r["why"] = why
            else:
                tbl = parse(text)
                r["years"] = len(tbl)
                if tbl:
                    r["first"], r["last"] = min(tbl), max(tbl)
                r["ok"] = len(tbl) >= 10
                r["why"] = "" if r["ok"] else "the page has no yearly table the game can read"
        r["when"] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
        d[which]["Checked"][name] = r
        out.append(r)
    save_sources(d)
    return out


def build_fuel_table(jet, crude, spot, spot_margin=1.03):
    """{year: US cents per gallon} from the three series (see the module's note), from 1946 to the last year any of
    them reaches; None when jet or crude has nothing to link them"""
    if not jet or not crude:
        return None
    y0, y1 = min(jet), max(jet)
    if y0 not in crude:
        return None
    k = jet[y0] * 42.0 / crude[y0]
    out = {}
    for y in range(FIRST_YEAR, y0):
        if y in crude:
            out[y] = round(100.0 * crude[y] * k / 42.0, 1)
    for y in range(y0, max([y1] + list(spot or {})) + 1):
        if y in jet:
            out[y] = round(100.0 * jet[y], 1)
        elif y > y1 and spot and y in spot:
            out[y] = round(100.0 * spot[y] * spot_margin, 1)
    return out


def update_fuel_prices(timeout=30):
    """fetch the three sources, build the table and write data/fuel_price.json (the old one kept as
    fuel_price.previous.json); returns a message. Nothing is written unless every source gives a table."""
    d = sources()
    fp = d["FuelPrices"]
    got = {}
    for name in DEFAULT_LINKS:
        url = fp["Links"][name]
        if not valid_url(url):
            return "Not updated: the link for %s is not a web address. Change it on this page." % LINK_WORDS[name]
        text, why = fetch(url, timeout)
        if text is None:
            return "Not updated: %s could not be read (%s). Check the links, or change it on this page." % (url, why)
        tbl = parse_eia_annual(text)
        if len(tbl) < 10:
            return "Not updated: %s has no yearly table the game can read. EIA may have moved it; change the link." % url
        got[name] = tbl
    new = build_fuel_table(got["jet_wholesale"], got["crude"], got["jet_spot"], float(fp.get("SpotMargin", 1.03)))
    if not new:
        return "Not updated: the wholesale series's first year is missing from the crude oil series, so they cannot be joined."
    p = os.path.join(_data_dir(), FUEL_FILE)
    old = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            od = json.load(f)
        old = {int(k): v for k, v in (od.get("Prices") or {}).items()}
        shutil.copyfile(p, os.path.join(_data_dir(), "fuel_price.previous.json"))
    else:
        od = {}
    od["Prices"] = {str(y): new[y] for y in sorted(new)}
    import time
    od["Updated"] = time.strftime("%Y-%m-%d", time.gmtime()) + " (Settings, Update fuel prices)"
    write_json(p, od)
    if S.data is not None:
        S.data["Fuel"] = {int(k): float(v) for k, v in od["Prices"].items()}
    added = sorted(set(new) - set(old))
    changed = [y for y in new if y in old and abs(new[y] - old[y]) > 0.05]
    return "OK: fuel prices updated, %d to %d (%s%s). The old table is kept as data/fuel_price.previous.json." % (
        min(new), max(new), ("years added: %s" % ", ".join(map(str, added))) if added else "no years added",
        ("; years changed: %s" % ", ".join(map(str, changed))) if changed else "; no year changed")


def chain(parts):
    """one series from several that overlap: each later one scaled to the one before at the first year they share;
    None when two parts share no year"""
    out = dict(parts[0])
    for p in parts[1:]:
        common = sorted(set(out) & set(p))
        if not common:
            return None
        y = common[0]
        k = out[y] / p[y] if p[y] else 1.0
        for yy, v in p.items():
            if yy > max(out) or yy not in out:
                out[yy] = v * k
    return out


def build_labor_table(got):
    """{year: dollars of wages and salaries per full-time employee} from the three series (see the module's note),
    joined at the years they share, in the 1948-1987 series's dollars; None when two have no year in common"""
    per = [got["pay_" + era] for era in ("1948", "1987", "1998")]
    if not all(per):
        return None
    t = chain(per)
    return {y: round(v, 1) for y, v in sorted(t.items())} if t else None


def update_labor_cost(timeout=30):
    """fetch the three FRED series, build the table and write data/labor_cost.json (the old one kept as
    labor_cost.previous.json); returns a message. Nothing is written unless every source gives a table."""
    d = sources()
    got = {}
    for name in LABOR_LINKS:
        url = d["LaborCost"]["Links"][name]
        if not valid_url(url):
            return "Not updated: the link for %s is not a web address. Change it on this page." % LABOR_WORDS[name]
        text, why = fetch(url, timeout)
        if text is None:
            return "Not updated: %s could not be read (%s). Check the links, or change it on this page." % (url, why)
        tbl = parse_fred_csv(text)
        if len(tbl) < 10:
            return "Not updated: %s has no yearly table the game can read. FRED may have moved it; change the link." % url
        got[name] = tbl
    new = build_labor_table(got)
    if not new:
        return "Not updated: the three periods of the series share no year, so they cannot be joined."
    p = os.path.join(_data_dir(), LABOR_FILE)
    old = {}
    od = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            od = json.load(f)
        old = {int(k): v for k, v in (od.get("PerEmployee") or {}).items()}
        shutil.copyfile(p, os.path.join(_data_dir(), "labor_cost.previous.json"))
    od["PerEmployee"] = {str(y): new[y] for y in sorted(new)}
    import time
    od["Updated"] = time.strftime("%Y-%m-%d", time.gmtime()) + " (Settings, Update airline pay)"
    write_json(p, od)
    if S.data is not None:
        S.data["Labor"] = {int(k): float(v) for k, v in od["PerEmployee"].items()}
    added = sorted(set(new) - set(old))
    changed = [y for y in new if y in old and abs(new[y] - old[y]) > 0.5]
    return "OK: airline pay updated, %d to %d (%s%s). The old table is kept as data/labor_cost.previous.json." % (
        min(new), max(new), ("years added: %s" % ", ".join(map(str, added))) if added else "no years added",
        ("; years changed: %s" % ", ".join(map(str, changed))) if changed else "; no year changed")


def update_interest_rates(timeout=30):
    """fetch the five FRED series and write data/interest_rates.json (the old one kept as interest_rates.previous.json);
    returns a message. Nothing is written unless every source gives a table."""
    d = sources()
    got = {}
    for name in RATE_LINKS:
        url = d["InterestRates"]["Links"][name]
        if not valid_url(url):
            return "Not updated: the link for %s is not a web address. Change it on this page." % RATE_WORDS[name]
        text, why = fetch(url, timeout)
        if text is None:
            return "Not updated: %s could not be read (%s). Check the links, or change it on this page." % (url, why)
        tbl = parse_fred_mean(text)
        if len(tbl) < 10:
            return "Not updated: %s has no table the game can read. FRED may have moved it; change the link." % url
        got[name] = {y: round(v, 3) for y, v in sorted(tbl.items())}
    p = os.path.join(_data_dir(), RATE_FILE)
    od = {}
    old = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            od = json.load(f)
        old = od.get("PercentPerYear") or {}
        shutil.copyfile(p, os.path.join(_data_dir(), "interest_rates.previous.json"))
    od["PercentPerYear"] = {name: {str(y): v for y, v in tbl.items()} for name, tbl in got.items()}
    import time
    od["Updated"] = time.strftime("%Y-%m-%d", time.gmtime()) + " (Settings, Update interest rates)"
    write_json(p, od)
    from . import rates as RT
    RT.forget()
    added = sum(1 for name, tbl in got.items() for y in tbl if str(y) not in (old.get(name) or {}))
    changed = sum(1 for name, tbl in got.items() for y, v in tbl.items()
                  if str(y) in (old.get(name) or {}) and abs(v - old[name][str(y)]) > 0.0005)
    return "OK: interest rates updated, %s (%d yearly figures added, %d changed; the current year's figure changes until the year is over). The old table is kept as data/interest_rates.previous.json." % (
        "; ".join("%s %d to %d" % (name, min(tbl), max(tbl)) for name, tbl in got.items()), added, changed)
