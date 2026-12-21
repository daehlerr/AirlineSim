"""tools/update_fuel_prices.py -- bring data/fuel_price.json up to date from the US Energy Information Administration
(to-dos 458 and 459, build 79), as the Settings page's Update fuel prices button does.

    python3 tools/update_fuel_prices.py            check the three links, then update if all work
    python3 tools/update_fuel_prices.py --check    only check the links

The links are in data/data_sources.json (FuelPrices, Links); change them there or on the Settings page when EIA moves a
page. The old table is kept as data/fuel_price.previous.json.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from airlinesim import data as D          # noqa: E402
from airlinesim import datafeeds as DF    # noqa: E402


def main():
    D.load_static_data()
    ok = True
    for r in DF.check_links():
        print("%-14s %s  %s" % (r["name"], ("works, %d years, %d to %d" % (r["years"], r["first"], r["last"])) if r["ok"]
                                else "DOES NOT WORK: " + r["why"], r["url"]))
        ok = ok and r["ok"]
    if "--check" in sys.argv:
        return 0 if ok else 1
    if not ok:
        print("Not updated: change the links that do not work (data/data_sources.json or the Settings page).")
        return 1
    print(DF.update_fuel_prices())
    return 0


if __name__ == "__main__":
    sys.exit(main())
