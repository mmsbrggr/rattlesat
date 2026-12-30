# Benchmarks

This folder compares RattleSAT with other solvers and tests it on random formulas. You need GCC, make, git, curl, xz, zlib, Python 3.11 and about 1 GB of disk space, or 15 GB more for the 100 instances of the comparison.

```sh
bench/bench.py check      # small instances with known answers, takes seconds
bench/bench.py setup      # builds the other solvers and the proof checkers
bench/fuzz.py             # 2000 random formulas
bench/bench.py run        # times the development instances, takes an hour
bench/bench.py baseline   # the other solvers on all instances, takes hours
```

RattleSAT itself has to be built first, with `bazel build //rattlesat`. `check` only looks at the answers, so other programs may run at the same time. It ends with status 1 if an answer is wrong.

`bench.py` downloads the instances and verifies their checksums. If you stop it, the same command continues where it was. The results of a changed solver need a new file, which you name with `--out`. Everything it downloads or builds goes to `bench/work/`, which git ignores. If a script needs something that isn't there yet, it names the command that makes it.

## Results

[comparison.md](comparison.md) compares RattleSAT with Kissat, CaDiCaL and IsaSAT on 100 instances that it was never tuned on. RattleSAT 0.3.0 solves 55 of them within 300 seconds (29 SAT, 26 UNSAT, PAR-2 299.2), Kissat 48, CaDiCaL 44 and IsaSAT 19. The leads over CaDiCaL (p = 0.035), CaDiCaL with proof checking (p = 0.0072), and IsaSAT are statistically significant; the lead over Kissat (p = 0.25) could still be chance.

The table has the results of version 0.3.0 on the 40 development instances with a limit of 300 seconds. RattleSAT 0.3.0 was timed on 30 December 2026 (0.2.0 on 26 December, and the other solvers on 23 and 24 December). PAR-2 is the mean time in seconds, where an unsolved instance counts as 600.

| Solver | Solved | PAR-2 | easy (11) | medium (8) | structure (8) | old (13) |
|---|--:|--:|--:|--:|--:|--:|
| MiniSat 2.2 | 19 | 333.0 | 5 | 1 | 0 | 13 |
| CaDiCaL 3.1.1 | 22 | 289.9 | 7 | 3 | 0 | 12 |
| Kissat 4.0.5 | 29 | 201.8 | 11 | 4 | 1 | 13 |
| RattleSAT 0.2.0 | 31 | 155.3 | 11 | 3 | 4 | 13 |
| RattleSAT 0.3.0 | 31 | 159.2 | 10 | 4 | 4 | 13 |
| RattleSAT 0.2.0, 6 threads | 34 | 112.7 | 11 | 6 | 4 | 13 |
| RattleSAT 0.3.0, 6 threads | 36 | 93.2 | 11 | 7 | 5 | 13 |

With 6 threads, the wall time counts instead of the CPU time. This isn't a fair comparison with the others, since it uses 4.1 times as much CPU time as one thread in total.

No solver gave a wrong answer. The raw data is in `results/`, and `bench.py report FILE` prints the tables for a file. [experiments.md](experiments.md) has the measurements made during development.

### How to read them

RattleSAT was tuned on these 40 instances, so [the comparison on new ones](comparison.md) says more. The 20 held-out instances haven't been run with it yet.

Its lead over Kissat comes from eight instances that are settled by symmetries or parity constraints. RattleSAT solves each of them in at most 0.1 seconds, and Kissat solves three. On the other 32, Kissat solves 26 with a PAR-2 of 158.2, and RattleSAT 0.3.0 solves 23 with 199.0. On the 25 development instances that both solve, Kissat needs 595 seconds and RattleSAT 0.3.0 needs 719.

The choice of instances matters too. The group "structure" was chosen because Kissat is bad at it. Instances that MiniSat solves within a minute are left out of the competition, so the group "old" adds some back.

A limit of 300 seconds is much shorter than the competition's 5000, which hides techniques that pay off late. And 40 instances are few: Kissat needed 297 seconds for one of its solves, so a difference of one or two means nothing.

On satisfiable formulas, the gain from more threads is mostly luck. On the unsatisfiable ones that take one thread at least 5 seconds, 6 threads are 2.2 times as fast in the median (and solve three more hard UNSAT instances that one thread times out on: `algorithm-equivalence-checking`, `gray_codes`, and `ramsey`, plus `boxfolding` and `hamiltonian` on SAT).

### Compared with version 0.1.0

Version 0.1.0 solved 32 of the 40 instances, one more than version 0.2.0, with a PAR-2 of 150.9. With 6 threads, it solved 34 with a PAR-2 of 119.9. It was timed on another day, and in a build slightly older than the release.

The two released programs were therefore also compared side by side, with both runs of a pair on the same core, one after the other. [The file](results/2026-12-26-side-by-side.csv) has copy 0 for an instance as it is, and the others for renumbered copies. On three renumbered copies of 20 instances used during development, each solves 56 of 60 within 300 seconds. On eight development instances that take long and on copies of them, 23 formulas in total, 0.1.0 solves 18 within 450 seconds and 0.2.0 solves 17. Where both solve one of these, 0.2.0 needs 0.95 times as long, with a range from 0.85 to 1.06. So with one thread, the two versions are about equally fast.

## Instances

`instances.csv` lists every instance with its checksum, its known answer and its set.

| Set | Contents | Purpose |
|---|---|---|
| `smoke` | 30 small instances, including 9 edge cases of our own | Quick check after a change |
| `dev` | 40 competition instances | Tuning |
| `heldout` | 20 competition instances | Reporting only, never tuning |

The 60 competition instances in `instances.csv` were drawn at random with a fixed seed from four groups. The first three groups are from SAT Competition 2026 and are defined by its official results. No family appears twice, so the held-out set shares no family with the development set.

| Group | dev + heldout | Definition |
|---|---|---|
| easy | 11 + 5 | Kissat needed at most 100 s |
| medium | 8 + 4 | Kissat needed 100 to 1000 s |
| structure | 8 + 4 | Kissat needed over 1000 s or failed, and a solver with special reasoning needed at most 100 s |
| old | 13 + 7 | From the main tracks of 2018 to 2025, solved by MiniSat within a minute |

The 100 instances of the [comparison](comparison.md) are in `instances-2025.csv`.

## Method

This is how the 40 development instances were timed. The comparison has [its own rules](comparison.md#runs).

Each run is pinned to its own physical core and limited to 300 seconds of CPU time and 8 GiB of memory. With several threads, each thread gets a physical core and the limit is on the wall time.

Every answer is compared with the known one, and `check_model.c` checks each assignment against the input. A wrong answer counts as unsolved and is listed.

The machine is a laptop with an Intel i7-10750H, so expect a few percent of noise. The column `other_cpu` in the raw data shows how many CPU threads other programs kept busy during a run. Runs above 0.5 were repeated, except for those of at most 0.01 seconds, where it says nothing. The harness refuses to run while Rattle builds.

Runs are done one at a time, because they slow each other down. With two at once, Kissat and MiniSat ran at 0.88 to 0.95 of their speed, and with four at 0.77 to 0.87.

## Solvers

`solvers.json` pins each solver to a commit. `minisat` has a one-line patch so that current versions of GCC accept it. `cadical-core` is CaDiCaL without simplification. `rattlesat` is the result of `bazel build //rattlesat`, and `rattlesat-6` is the same with 6 threads. `cadical-lrat` is CaDiCaL writing a proof for each unsatisfiable formula, which [cake_lpr](https://github.com/tanyongkiam/cake_lpr) then checks. `isasat` is the version of [IsaSAT](https://github.com/IsaFoL/IsaFoL) from SAT Competition 2026. It needs clang, and it crashes on `no-variables`, a formula without clauses.

## Fuzzing

`fuzz.py` runs RattleSAT and CaDiCaL on small random formulas and compares the answers. It checks each assignment against the formula, and checks CaDiCaL's proof with cake_lpr when the formula is unsatisfiable. Use `--seed` and `--count` to choose the formulas, and `--threads` for several threads.

With `--proofs`, RattleSAT also writes a proof for each unsatisfiable formula. [drat-trim](https://github.com/marijnheule/drat-trim) checks it and adds hints, and cake_lpr checks the result. As a control, drat-trim has to refuse the same proof for those clauses that a random assignment satisfies.

Each run of the solver may use 2 GiB of memory, or another amount with `--memory`, since none of these small formulas should need more. CaDiCaL and cake_lpr have no such limit.

## Comparing versions

To see what a change does to the speed, compare test binaries. `//solver/try` is built without proofs in seconds, can stop after a fixed amount of work, and prints counts.

```sh
bazel build //solver/try
cp bazel-bin/solver/try/try before
# change something, build again, and copy the result to `after`
bench/compare.py before after
```

`compare.py` runs both on the 29 development instances that MiniSat, CaDiCaL or Kissat solved, and on three renumbered copies of each, which show how much is luck. It checks each answer. At the end, it says what each version solves, and how many times the work of the first one it needs, with a range. If 1 is in the range, the difference may be luck.

By default, it counts steps of work. Their number is the same however busy the machine is, but it says nothing about how long a step takes. For that, use `--seconds 60`, on a machine that does nothing else. `--copies` and `--only` make a comparison shorter.

## Other scripts

| Script | Purpose |
|---|---|
| `verify.py` | Rechecks all proofs from scratch with `antt-core --kernel both` (main + proved kernel) |
| `test_bench.py` | Tests the harness with fake solvers that lie, crash or never stop |
| `profile.sh` | Remakes `rattlesat/profile.txt`, which tells the compiler which parts of the program run most |
| `select_instances.py`, `freeze_instances.py` | Rebuild `instances.csv` |
