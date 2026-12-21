#!/bin/bash
# acts_policy.sh DIR SEED DAYS PLAYERS RATE ANSWERS [setup options]: a policy game with requests by hand, both engines
G=${ASIM_GAME:-/root/cpp/z76/AirlineSimPy}; D=$1; SEED=$2; DAYS=$3; PL=$4; RATE=$5; ANS=$6; shift 6
mkdir -p $D
python3 tests/policies.py setup $G --seed $SEED --save $D --players "$PL" "$@" | tail -1
python3 tests/acts.py $G --save $D --seed $SEED --days $DAYS --rate $RATE --answers $ANS --out $D/py.txt
./play $G/data $D bench $DAYS $D/cpp.txt --policy-text $D/policy_text.json --script $D/script.json | sed 's/; cash.*//'
python3 $G/tools/day_digest.py --compare $D/py.txt $D/cpp.txt
