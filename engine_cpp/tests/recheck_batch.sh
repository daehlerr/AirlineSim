#!/bin/bash
# recheck_batch.sh: compares the files a batch already wrote (engine/batch_games), without playing anything again
cd "$(dirname "$0")/.." || exit 1
same=0; diff=0
for d in batch_games/g*; do
  [ -f "$d/py.txt" ] && [ -f "$d/cpp.txt" ] || { echo "$d: a file is missing"; diff=$((diff+1)); continue; }
  if cmp -s "$d/py.txt" "$d/cpp.txt"; then same=$((same+1)); else diff=$((diff+1)); echo "$d: DIFFERENT, first at line $(cmp "$d/py.txt" "$d/cpp.txt" | sed 's/.*line //') of $(wc -l < "$d/py.txt")"; fi
done
echo "RESULT: $same games the same on every day, $diff different"
