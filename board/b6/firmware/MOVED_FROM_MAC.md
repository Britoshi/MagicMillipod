# Firmware: finished on the Mac, copied here 2026-12-18

`b6/firmware/` is now yours to use. The Mac no longer writes to it.

**Changed:** the lowest dim step is 2 counts (`DUTY_MIN`), and each light's fade starts where it first shows (UV 13 counts, fridge 2). Files: `MagicMillipod/Config.hpp`, `Hal.cpp`, `DimmedLight.hpp`, plus tests 50-52.

| Check, on the Mac | Result | Who ran it |
|---|---|---|
| Host tests (`bash tests/run_tests.sh`) | 117 of 117 pass | the helper, then rerun by the main agent |
| Planted faults (`tests/mutants/RESULTS.md`) | 48 of 48 caught | the helper; the main agent read the log, did not rerun it |
| Mega build, 4 variants | all build, no warnings in our code; default 15154 bytes flash, 622 bytes RAM | the helper, then rebuilt by the main agent: same sizes |

Still to do here once g++ is installed (see `INSTALL_TOOLS.md`): rerun `tests/run_tests.sh` and `tests/run_mutants.sh`.

Not tested: a real Mega. The first-light counts come from the simulation's assumed cable, so check them at the bench.

"Counts" means pulse length: 2 counts = 125 ns, and the register holds one less (OCR = 1).
Raising `DUTY_MIN` above 2 will not compile until the fridge's first-light count is raised too. That is deliberate.

`_handoff_scratch/part_sizes/` holds what the Mac's part-size helper had when it was stopped: `drawings.py` (pad and hole numbers typed in from makers' drawings) and its working files. **Nobody checked it.** Use it only to compare against, never as the source.
