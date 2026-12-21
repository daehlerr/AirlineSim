"""to-do 442 (Richard 23 Nov 2026: "Please fix the data. I suggest we use historical data."): rebuild the airports' people and
income series in data/airports.json from historical data, and write data/us_income.json.

  people:  UN World Urbanization Prospects 2018, file F12 (cities of 300,000 or more in 2018), thousands, every 5 years
           1950-2035 (2020-2035 the UN's projections). An airport with no UN city (small islands, fuel stops) keeps its
           series as before.
  income:  Maddison Project Database 2023, real GDP per head (2011 international dollars), every year 1946-2022, the
           country's, divided by the USA's of the same year (the game's Income series is relative to the USA of the same
           year; data.us_growth gives the USA's own growth). A year Maddison leaves blank takes the nearest year's ratio. A
           country Maddison lacks keeps its series as before.

Usage: python3 tools/city_data_442.py DATA442_DIR   (reads city_pop_wup2018.csv and country_gdppc_maddison2023.csv there;
writes data/airports.json and data/us_income.json in this repository)"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YEARS = list(range(1946, 2023))


def main(src):
    with open(os.path.join(HERE, "data", "airports.json"), encoding="utf-8") as f:
        aps = json.load(f)
    lst = aps if isinstance(aps, list) else list(aps.values())
    pops = {r["Code"]: r for r in csv.DictReader(open(os.path.join(src, "city_pop_wup2018.csv"), encoding="utf-8"))}
    rows = list(csv.DictReader(open(os.path.join(src, "country_gdppc_maddison2023.csv"), encoding="utf-8")))

    def val(r, y):
        v = r.get(str(y), "")
        return float(v) if v not in ("", None) else None

    # a game country's GDP per head by year (composites: the first row up to its "use to" year, the second after)
    gdp = {}
    for r in rows:
        g = r["GameCountry"]
        note = r.get("Note", "")
        lo, hi = 0, 9999
        if "use to " in note:
            hi = int(note.split("use to ")[1][:4])
        if "use from " in note:
            lo = int(note.split("use from ")[1][:4])
        d = gdp.setdefault(g, {})
        for y in YEARS:
            if lo <= y <= hi and val(r, y) is not None:
                d[y] = val(r, y)
    us = gdp["United States"]
    report = {"pop_un": 0, "pop_kept": [], "income_maddison": 0, "income_kept": []}
    for a in lst:
        p = pops.get(a["Code"])
        if p and p.get("Match") in ("exact", "alias") and p.get("Pop1950_k"):
            a["Pop"] = [[y, float(p["Pop%d_k" % y])] for y in range(1950, 2036, 5) if p.get("Pop%d_k" % y)]
            a["PopSource"] = "UN WUP 2018: %s, %s" % (p["UN_City"], p["UN_Country"])
            report["pop_un"] += 1
        else:
            a["PopSource"] = "as before build 76 (no UN city of 300,000 or more)"
            report["pop_kept"].append(a["Code"])
        d = gdp.get(a["Country"]) or {}
        ratio = {y: d[y] / us[y] for y in YEARS if y in d and y in us}
        if ratio:
            known = sorted(ratio)
            series = []
            for y in YEARS:
                k = y if y in ratio else min(known, key=lambda z: (abs(z - y), z))
                series.append([y, round(ratio[k], 4)])
            a["Income"] = series
            a["IncomeSource"] = "Maddison 2023: %s, relative to the USA of the same year%s" % (
                a["Country"], "" if len(known) == len(YEARS) else " (years %s blank there: the nearest year's ratio)" % gaps(known))
            report["income_maddison"] += 1
        else:
            a["IncomeSource"] = "as before build 76 (country not in Maddison 2023)"
            report["income_kept"].append(a["Code"])
    with open(os.path.join(HERE, "data", "airports.json"), "w", encoding="utf-8") as f:
        # one airport per line, as the file has always been
        f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in lst) + "\n]\n")
    base = us[1946]
    with open(os.path.join(HERE, "data", "us_income.json"), "w", encoding="utf-8") as f:
        json.dump({"Source": "Maddison Project Database 2023, USA real GDP per head (2011 international dollars), divided by "
                             "1946's; to-do 442 (build 76)",
                   "Index": {str(y): round(us[y] / base, 4) for y in YEARS if y in us}}, f, indent=1)
        f.write("\n")
    print(json.dumps(report))


def gaps(known):
    miss = [y for y in YEARS if y not in set(known)]
    out, run = [], []
    for y in miss:
        if run and y != run[-1] + 1:
            out.append(run)
            run = []
        run.append(y)
    if run:
        out.append(run)
    return ", ".join(("%d" % r[0]) if len(r) == 1 else "%d-%d" % (r[0], r[-1]) for r in out)


if __name__ == "__main__":
    main(sys.argv[1])
