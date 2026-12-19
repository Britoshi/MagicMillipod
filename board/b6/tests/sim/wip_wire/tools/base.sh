cd SCRATCH/simwire
for c in 0 1 2 3 4 5 6 7 8 9; do python3 -I tools/job.py old runs/old_c$c.json $c > runs/old_c$c.log 2>&1 & done
wait; echo done > runs/old_done
