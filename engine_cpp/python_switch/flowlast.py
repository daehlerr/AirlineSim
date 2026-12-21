"""plays a Flow game in one tree and prints what the pages read of the last period settled"""
import sys, os, json, hashlib
tree, days, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
period = sys.argv[4] if len(sys.argv) > 4 else "week"
sys.path.insert(0, tree); os.chdir(tree)
from airlinesim import simulation as SIM, data as D, cppengine as ENG
from airlinesim.state import S
from airlinesim.flow import mode as FM, trace as TRC
from airlinesim import flow as FL
import copy
c = copy.deepcopy(D.default_config()); c["PassengersBy"] = "flow"; c["FlowPeriod"] = period
c["StartDate"] = [1977, 1, 1]
if os.environ.get("ESM"): c["Pricing"]["EmptySeatsMemory"] = os.environ["ESM"]
players = [{"Name": "A", "Type": "Computer", "OptimizeEvery": 1}, {"Name": "B", "Type": "Computer", "OptimizeEvery": 1},
           {"Name": "C", "Type": "Computer", "OptimizeEvery": 1}]
SIM.new_game(players=players, config=c, seed=seed)
SIM.advance_with_stops(days)
print("engine:", ENG.status()["plays"], ENG.WHY[0], "date", S.clock["Date"], "flow", FM.on_q(), file=sys.stderr)
out = {"last": FM.last_text().rsplit(",", 1)[0], "ready": TRC.ready_q()}
if out["ready"]:
    L = TRC.src()
    out["period"] = [list(L["From"]), L["Days"], L["Departures"]]
    ch = TRC.leg_choices(); out["choices"] = ch
    out["flows"] = FL.leg_flows("settled")
    homes = sorted({g[2] for g in ch})[:6]
    out["from"] = {h: TRC.sums_from(h) for h in homes}
    out["onleg"] = [TRC.sums_on_leg(r, l) for r, l, a, b in ch[:8]]
    out["paths"] = [TRC.paths_on_leg(r, l) for r, l, a, b in ch[:8]]
    out["sample"] = TRC.sample(30, 7)
from airlinesim.state import STATE_PARTS
for part in STATE_PARTS:
    print(part, hashlib.sha256(json.dumps(S.get_part(part), sort_keys=True).encode()).hexdigest()[:10], file=sys.stderr)
t = json.dumps(out, sort_keys=True, default=str)
open(sys.argv[5] if len(sys.argv) > 5 else "/dev/stdout", "w").write(t)
print(len(t), hashlib.sha256(t.encode()).hexdigest()[:16], file=sys.stderr)
