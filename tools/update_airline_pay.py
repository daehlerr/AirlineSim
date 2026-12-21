"""tools/update_airline_pay.py -- bring data/labor_cost.json up to date from FRED (US Bureau of Economic Analysis
series; to-do 460, build 80), as the Settings page's Update airline pay button does.

    python3 tools/update_airline_pay.py            check the three links, then update if all work
    python3 tools/update_airline_pay.py --check    only check the links

The links are in data/data_sources.json (LaborCost, Links); change them there or on the Settings page when FRED moves a
series. The old table is kept as data/labor_cost.previous.json.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from airlinesim import data as D          # noqa: E402
from airlinesim import datafeeds as DF    # noqa: E402


def main():
    D.load_static_data()
    ok = True
    for r in DF.check_links(which="LaborCost"):
        print("%-9s %s  %s" % (r["name"], ("works, %d years, %d to %d" % (r["years"], r["first"], r["last"])) if r["ok"]
                               else "DOES NOT WORK: " + r["why"], r["url"]))
        ok = ok and r["ok"]
    if "--check" in sys.argv:
        return 0 if ok else 1
    if not ok:
        print("Not updated: change the links that do not work (data/data_sources.json or the Settings page).")
        return 1
    print(DF.update_labor_cost())
    return 0


if __name__ == "__main__":
    sys.exit(main())
