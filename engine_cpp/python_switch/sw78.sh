#!/bin/bash
# switch check on build 78: games /tmp/m78s_1..4 (month memory) and /tmp/m78d_1,2 (day memory)
cd /root/cpp/engine
G=/root/cpp/z78s/AirlineSimPy
one() { d=$1; runs=$2; by=$3; tag=$(basename $d)_$by
  python3 tests/switch_same.py $G --save $d --runs $runs --by $by --out /tmp/sw_$tag.py.txt > /tmp/sw_$tag.py.log 2>&1 &
  python3 tests/switch_same.py $G --save $d --runs $runs --by $by --engine cpp --out /tmp/sw_$tag.cpp.txt > /tmp/sw_$tag.cpp.log 2>&1
  wait
  if cmp -s /tmp/sw_$tag.py.txt /tmp/sw_$tag.cpp.txt; then echo "$tag SAME $(wc -l < /tmp/sw_$tag.py.txt) lines; $(tail -1 /tmp/sw_$tag.py.log | cut -c1-70) | $(tail -1 /tmp/sw_$tag.cpp.log | cut -c1-90)"; else echo "$tag DIFFERENT at line $(cmp /tmp/sw_$tag.py.txt /tmp/sw_$tag.cpp.txt | head -1)"; fi; }
(one /tmp/m78s_1 23 month; one /tmp/m78s_3 60 half) &
(one /tmp/m78s_4 29 month; one /tmp/m78s_2 200 7)
wait
