#!/bin/bash
# Runs every automated check and prints a one-line summary per suite.
cd "$(dirname "$0")"
for t in ${@:-test_p1_stability.py test_p2_single.py test_p3a.py test_p3b.py test_p3c.py test_p3d.py test_p3e.py test_p4.py test_p5.py test_p6.py test_p7_verify.py test_p7_replace.py test_p8_ashford.py test_p8_saves.py test_p9_fixes.py test_p10_world.py test_p11_npcwalk.py test_p12_bag.py test_p13_ui.py test_p14_bagmove.py test_p15_audit.py test_p17_phase1.py test_p1_mp.py test_p2_mp.py test_p5_market.py test_p16_tx.py test_p18_credit.py test_p19_instances.py test_p20_threat.py test_p21_support.py test_p22_party.py test_p23_finder.py test_p24_items.py test_p25_classes.py test_p26_items_mp.py test_p27_skills.py test_p28_feast_mp.py test_p29_bank.py test_p30_inbox_mp.py test_p31_temple.py test_p32_temple_mp.py test_p33_depths.py test_p34_stronghold.py test_p35_fortress.py test_p36_goblin.py test_p37_heroic.py test_p38_raid.py test_p39_raid_mp.py test_p40_worldboss.py test_p41_worldboss_mp.py test_p42_pit.py test_p43_pit_mp.py test_p44_bg.py test_p45_bg_mp.py test_p46_quests.py test_p47_class_prof.py test_p48_story.py test_p49_ui.py test_p50_chars.py test_p51_world.py}; do
  out=$(timeout 2400 python3 $t 2>&1); last=$(echo "$out" | tail -1)
  echo "$t: $last"; echo "$out" | grep "^FAIL" | head -5
done
