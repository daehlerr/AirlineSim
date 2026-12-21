"""gen_policy_tables.py GAME -- writes src/policy_tables.inc: the policy orders, their settings and defaults, the words a
setting takes, the names conditions test and the Regional defaults, read out of the Python game (airlinesim/policy.py and
regional.py), so the C++ engine has the same tables without retyping them."""
import json
import os
import sys

game = os.path.abspath(sys.argv[1])
sys.path.insert(0, game)
from airlinesim import policy as POL, regional as RG, policyrights as POLR, routeplan as RPL    # noqa: E402

t = {
    "Orders": [{"Key": o["Key"], "Title": o["Title"], "Rules": bool(o.get("Rules")),
                "Settings": [[k, v] for k, v, _ in o["Settings"]]} for o in POL.ORDERS],
    "OldKeys": [o["Key"] for o in POL.OLD_ORDERS],
    "Choices": {"%s|%s" % k: list(v) for k, v in POL.CHOICES.items()},
    "Variables": [k for k, _ in POL.VARIABLES],
    "Renamed": POL.RENAMED,
    "Obsolete": {k: list(v) for k, v in POL.OBSOLETE.items()},
    "Regional": RG.DEFAULTS,
    "Varied": [list(x) for x in POL.VARIED],
}
text = json.dumps(t, ensure_ascii=False, separators=(",", ":"))
here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "..", "src", "policy_tables.inc")
chunks = [text[i:i + 8000] for i in range(0, len(text), 8000)]
with open(out, "w", encoding="utf-8") as f:
    f.write("// made by tools/gen_policy_tables.py from the Python game; do not edit\n")
    for c in chunks:
        f.write('R"ASIMTAB(' + c + ')ASIMTAB"\n')
print("wrote", out, len(text), "bytes")
print({k: getattr(POL, k) for k in ("LOG_KEPT", "SUGGESTION_DAYS", "DISMISSED_KEPT", "DISMISS_DAYS", "NOTHING_PAYS_DAYS",
                                    "IMPROVE_MEMORY_DAYS", "KEEP_OFF_DAYS", "DROP_KEEP_DAYS", "SERVE_MAX_LINE", "SERVE_PAUSE_DAYS",
                                    "EXTEND_RETRY_DAYS", "PROFIT_GUARD_MIN_MONTHS")})
