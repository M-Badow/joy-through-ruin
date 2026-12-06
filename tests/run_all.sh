#!/bin/bash
# Runs every automated check and prints a one-line summary per suite.
cd "$(dirname "$0")"
for t in ${@:-test_p1_stability.py test_p2_single.py test_p3a.py test_p3b.py test_p3c.py test_p3d.py test_p3e.py test_p4.py test_p5.py test_p6.py test_p7_verify.py test_p7_replace.py test_p1_mp.py test_p2_mp.py test_p5_market.py}; do
  out=$(timeout 700 python3 $t 2>&1); last=$(echo "$out" | tail -1)
  echo "$t: $last"; echo "$out" | grep "^FAIL" | head -5
done
