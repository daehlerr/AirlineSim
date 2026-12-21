"""to-do 446 (Richard 23 Nov 2026, choice A of the build 76 report): fit the border factors of data/border_factors.json.

The game's demand (demand.compute_market, a gravity model) treats an ocean or a border like any other distance, so between
continents it came out 10 to 20 times the world's actual traffic (build 76 report, section 2). A border factor scales the
demand of every city pair of a flow (otherair.flow_of: NA-EU, NA-AS, EU-EU, ...) so the game's demand on that flow stands
to history as North American domestic demand does (the reference, factor 1):

    factor(flow, year) = [history(flow, year) / game(flow, year)] / [history(NA, year) / game(NA, year)]

game(...) is the game's passenger-miles at the reference fare in July of the year over the real world's cities, with no
border factors (otherair.flow_totals); history(...) is otherair.hist_rpm (data/other_airlines.json: 1950-1978) and, for later
years, the rows of DATA446_DIR/flows_later.csv (year, flow, billions of revenue passenger-miles), when given. Between the
fitted years the game interpolates (log-linear); before the first and after the last it holds the end values.

flows_later.csv is written here from the World Bank's passengers carried by region (indicator IS.AIR.PSGR, ICAO's Civil
Aviation Statistics, in DATA446_DIR/raw/wb_IS.AIR.PSGR_1970-2019.json) when that file is there: a flow's 1978 traffic times
the growth since 1978 of the passengers of its two regions' airlines (the geometric mean of the two), as the game already
carries 1970 to 1978 forward. Passengers, not passenger-miles: where trips grew longer (as between continents) this
understates the growth. A better source (traffic by ICAO route group, in passenger-kilometres) can be put in the same
file by hand instead; the tool then leaves it as it is if WB_LATER below is set to False.

Usage: python3 tools/border_factors_446.py [DATA446_DIR]   (writes data/border_factors_income.json in this repository, or with
INCOME_THRESHOLD=0 data/border_factors.json; to-do 467)"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from airlinesim.state import S                      # noqa: E402
from airlinesim import data as D, otherair as OA     # noqa: E402

YEARS = (1950, 1960, 1970, 1978)
LATER = (1985, 1990, 2000, 2010, 2018)
WB_LATER = True
# the World Bank's regional aggregates for the game's regions in each flow (EUU, the European Union, has the longest series
# for Europe; East Asia & Pacific with South Asia stands for Asia and Oceania)
WB_REGIONS = {"NA": ("NAC",), "EU": ("EUU",), "AS": ("EAS", "SAS"), "LA": ("LCN",), "AF": ("SSF", "MEA"), "OC": ("EAS",)}
FLOW_ENDS = {"NA": ("NA", "NA"), "NA-LA": ("NA", "LA"), "NA-EU": ("NA", "EU"), "NA-AS": ("NA", "AS"), "EU-EU": ("EU", "EU"),
             "EU-LA": ("EU", "LA"), "EU-AF": ("EU", "AF"), "EU-AS": ("EU", "AS"), "AF": ("AF", "AF"), "AS": ("AS", "AS"),
             "OC": ("OC", "OC"), "LA": ("LA", "LA")}


def write_later(src):
    """flows_later.csv from the World Bank's passengers carried by region (see the notes above)"""
    rows = json.load(open(os.path.join(src, "raw", "wb_IS.AIR.PSGR_1970-2019.json"), encoding="utf-8"))[1]
    wb = {}
    for r in rows:
        if r.get("value") is not None:
            wb.setdefault(r["countryiso3code"], {})[int(r["date"])] = float(r["value"])
    idx = lambda reg, y: sum(wb[c][y] for c in WB_REGIONS[reg]) / sum(wb[c][1978] for c in WB_REGIONS[reg])
    with open(os.path.join(src, "flows_later.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "flow", "rpm_billions", "how"])
        for y in LATER:
            for fl, (a, b) in sorted(FLOW_ENDS.items()):
                g = (idx(a, y) * idx(b, y)) ** 0.5
                w.writerow([y, fl, round(OA.hist_rpm(fl, 1978.5) * g, 3),
                            "1978 x World Bank passengers %s/%s since 1978 (%.2f)" % ("+".join(WB_REGIONS[a]), "+".join(WB_REGIONS[b]), g)])


def main(src=None):
    D.load_static_data()
    S.data["BorderFactors"] = {}                     # the game's demand without border factors
    S.data["BorderFactorsIncome"] = {}
    S.config = D.default_config()
    # to-do 467: with Demand "IncomeThreshold" on (the default) the fit goes to data/border_factors_income.json, and with it
    # off (INCOME_THRESHOLD=0 in the environment) to data/border_factors.json, the factors of the formula before to-do 467
    if os.environ.get("INCOME_THRESHOLD") == "0":
        S.config["Demand"]["IncomeThreshold"] = False
    name = "border_factors_income.json" if D.income_threshold_on() else "border_factors.json"
    S.config.setdefault("OtherAirlines", {})["Strength"] = 1.0
    later = {}
    if src and WB_LATER and os.path.exists(os.path.join(src, "raw", "wb_IS.AIR.PSGR_1970-2019.json")):
        write_later(src)
    if src and os.path.exists(os.path.join(src, "flows_later.csv")):
        for r in csv.DictReader(open(os.path.join(src, "flows_later.csv"), encoding="utf-8")):
            later.setdefault(int(r["year"]), {})[r["flow"]] = float(r["rpm_billions"])
    out, notes = {}, {}
    for y in list(YEARS) + sorted(later):
        game = {f: v * 12 / 1e9 for f, v in OA.flow_totals(y, real=True).items()}
        hist = later.get(y) or {f: OA.hist_rpm(f, y + 0.5) for f in game}
        if "NA" not in hist or not game.get("NA"):
            continue
        ref = hist["NA"] / game["NA"]
        for f in sorted(game):
            if f in ("NA", "OT") or f not in hist or game[f] <= 0 or hist[f] <= 0:
                continue
            out.setdefault(f, {})[str(y)] = round(hist[f] / game[f] / ref, 5)
        notes[str(y)] = {"NA history / game": round(ref, 4), "source": "flows_later.csv" if y in later else "otherair.hist_rpm"}
    with open(os.path.join(HERE, "data", name), "w", encoding="utf-8") as f:
        json.dump({"About": "to-do 446 (build 76): the factor demand between regions is scaled by, by flow and year, so the "
                            "game's demand on each flow stands to history as North American domestic demand does "
                            "(tools/border_factors_446.py; see How It Works, Real-world data)",
                   "Flows": out, "Fit": notes}, f, indent=1)
        f.write("\n")
    for fl in sorted(out):
        print(fl, out[fl])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
