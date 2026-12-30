# Experiments during development

These are the measurements that decided how the solver was built, in the order in which they were made. Each one describes the solver as it was at that time. Except for the baselines, all of them use development instances. [README.md](README.md) has the results of the finished solver. `solve.py`, `copies.py` and `speed.py`, which some of them name, were replaced by `compare.py` and are only in the history of the repository.

## Baselines

Timed on 23 and 24 December 2026, with a limit of 300 s. The raw data is in `results/`, and `bench/bench.py report bench/results/2026-12-24-baseline.csv` prints the full tables. No solver gave a wrong answer.

| Solver | Smoke, solved of 29 | Dev, solved of 40 | Dev PAR-2 (s) | Held-out, solved of 20 | Held-out PAR-2 (s) |
|---|---|---|---|---|---|
| MiniSat | 29 | 19 | 333.0 | 10 | 322.8 |
| CaDiCaL | 29 | 22 | 289.9 | 14 | 214.8 |
| Kissat | 29 | 29 | 201.8 | 16 | 178.3 |

Solved by group, dev and held-out together:

| Solver | easy, of 16 | medium, of 12 | structure, of 12 | old, of 20 |
|---|---|---|---|---|
| MiniSat | 8 | 1 | 0 | 20 |
| CaDiCaL | 12 | 4 | 1 | 19 |
| Kissat | 16 | 7 | 2 | 20 |

- Close calls: two of Kissat's solves took 297 and 298 s, so its count could change by two from run to run.
- Too easy to compare speed: all three solvers finish 8 of the 60 instances in under 3 s.
- 73 of the runs were repeated, because other work on the machine had slowed them down by 10 to 37%. The CSV has only the repeated ones.
- `other_cpu` and `mem_mb` are empty in some rows. Those are from before the harness recorded them correctly. We only spot-checked the load then: it was low at first, but about one more thread may have been busy near the end. That can slow a run by up to 10%.

UNSAT answers: CaDiCaL's LRAT proofs for all 15 UNSAT smoke instances and 7 from dev were accepted by `cake_lpr`. It refused a proof with its last step missing, one with a flipped literal, and one for another formula.

## Speed gate

Before we proved the fast core, it had to make at least half as many propagations per CPU second as `cadical-core`.

`cadical-core` on dev, with a limit of 60 s, makes 2.7 million propagations per CPU second in the median. But that ranges from 0.007 to 15 million between instances. So compare speeds instance by instance, with the same 60 s limit, and take the median of the ratios. The data is in `results/2026-12-24-cadical-core.csv`.

Result of `speed.py --all --seconds 60 --together`: the median ratio is 1.16, and the lowest is 0.64. This is the first proved version of the search, built with `solver/try`, on 39 instances. On `bitvector`, `cadical-core` got stuck and gave no number. Other work ran on the machine, so both solvers ran at the same moment and only CPU time counts. The data is in `results/2026-12-24-speed-gate.csv`.

Memory layout: two ideas didn't help, so the clauses stay in one plain block. Each test compared the CPU time for exactly the same search on 8 development instances.

- Pages of 2 MiB: 1.02 times as fast in the median, between 0.96 and 1.08. A test tool turned them on from outside.
- Loading the next watch list early: between 0.84 and 1.05 times as fast, and 1.01 in the median. This was an ordinary read in place of a prefetch, which only an `asm fn` could do and which can't be inlined.

## Adding new variables

Solved within 60 s, of the 29 development instances that a baseline solved within 300 s. An unsolved one counts as 120 s in the average.

| Solver | Solved | Average (s) |
|---|---|---|
| MiniSat | 14 | 70.1 |
| CaDiCaL | 18 | 52.6 |
| Kissat | 22 | 36.1 |
| RattleSAT without new variables | 17 | 53.6 |
| RattleSAT with new variables | 20 | 40.9 |

- The three that new variables add are `or_randxor` (22 s), `register-allocation` (1.2 s) and `clique-formulas` (0.1 s). Kissat doesn't solve them within 25 s without its version of the technique.
- They cost up to 3 s on instances where they don't help, such as `multiplier-circuits` (0.2 to 3.4 s) and `stable-semantics` (1.7 to 3.4 s). On the first, much of that is chance: renumbered copies vary by a factor of 20 either way.
- These aren't final numbers. The search was developed on these instances, and each number is from a single run. RattleSAT ran three at a time next to other work, and the baselines ran alone. RattleSAT's numbers are from `solve.py --seconds 60 --jobs 3` with `solver/try`, whose code is the same but built without the proofs.
- Renumbered copies: with ties broken by structure, RattleSAT solved 2 of 3 copies of `register-allocation` with shuffled variables and clauses within 150 million steps. Kissat solved none of 3 copies with only the clauses shuffled within 600,000 conflicts, but the original with each of 4 seeds in under 100,000.

### Next to Kissat

Not on these instances, once both run under the same load and get more than one try. This is `copies.py --seconds 60 --jobs 5 --copies 2` with the version that adds new variables:

| Solved, and the average (s) | Kissat | RattleSAT |
|---|---|---|
| The 29 instances | 21, 40.6 | 20, 41.4 |
| First renumbered copy | 19, 49.7 | 21, 44.4 |
| Second renumbered copy | 18, 52.4 | 18, 51.6 |
| All 87 | 58, 47.6 | 59, 45.8 |

- Where both find the answer, Kissat is still faster: 452 s against 561 s for those 53 together, and 1.2 times as fast in the median of those that take over a second.
- We tuned on these instances, and Kissat's authors didn't. Only the held-out set can say who is ahead.
- The one clear loss is `cardinality-constraints`. Kissat and `cadical-core` need 1.2 to 1.4 million conflicts on each copy, and we need 2.0 million on the original.

Three ideas came out of a comparison with Kissat's code. None is in the solver, since none solved more. They are counted with `--work`, over 87 runs with 1,200 million steps, and over runs on harder instances with 4,000 million:

| Idea | 87 runs | Harder ones |
|---|---|---|
| As it is | 53 | |
| Remove more learned clauses: more often, also those with little glue, and those that others imply | 52 | 7 of 18, not 12 |
| Never allow more clauses when a variable is eliminated | 52 | 10 of 15, not 12 |
| Allow more, but later | 50 | 10 of 15, not 12 |

- Removing more gives 33 to 41% more conflicts in the same time on two instances, but the search then needs more of them. We keep two to three times as many learned clauses as Kissat.
- Never allowing more makes `cardinality-constraints` 1.8 times as fast on all three forms, and nothing else for sure.

## Symmetry breaking

Counted in steps of work, so the load on the machine doesn't matter. "Before" is the version without symmetry breaking, and "after" is the one with it.

- Settled without a single conflict: `count`, `exam-scheduling`, `fpga-routing`, `graph-coloring`, `clique-formulas`, `register-allocation` and `tseitin-formulas`, each on the original and five renumbered copies, in at most a second. None of the baselines solves the first four in 300 s.
- 18 others stay as they were, on the original and three renumbered copies, with a limit of 1,500 million steps for the 7 hardest and 600 million for the rest. Both versions solve the same 54 of 72.
- What it costs: looking for symmetries takes up to about 40 million steps where it doesn't help, which is about a second.
- Textbook formulas: of 16, with 20 s each, RattleSAT solves 14 and Kissat 8. We didn't tune on them, but we did look at them along the way. The six that only RattleSAT solves are clique colourings, colourings of complete graphs, a parity graph and a Latin rectangle. `two-per-hole-12` and `ramsey-4-4-18` stay open for both.

Next to Kissat, on all 40 instances and one renumbered copy of each, under the same load. This is `copies.py --all --seconds 60 --jobs 4 --copies 1` with the version that breaks symmetries:

| Solved | Kissat | RattleSAT |
|---|---|---|
| The seven above, of 14 runs | 4 | 14 |
| The 33 others, of 66 runs | 36 | 34 |
| All 80 | 40 | 48 |
| Average (s), with 120 s for no answer | 65.3 | 52.6 |

- The whole lead comes from symmetry. On the 33 others, Kissat solves two more. Where both find the answer there, it takes 246 s and RattleSAT 314 s, over 32 runs.
- Each number is a single run, and we tuned on these instances.

What we learned on the way:

- Only symmetries that fix literals are worth breaking. Breaking all of them solved `or_randxor` on one form of four instead of three, and took `coloring` from 40 to 492 million steps. The second is a single run.
- Among equal leaders, the one with the fewest images is best, since it leaves the most symmetry for later. This decides `graph-coloring`. With the largest first, four of the seven above need a search or stay open after a million steps, and three of the textbook formulas aren't solved.
- We tried about ten rules on the same 20 symmetric instances, so some of this may be chance. The renumbered copies and the textbook formulas make that less likely.

## Parity constraints

"Before" is the version without parity constraints, and "after" is the one with them.

- `binary-tree-parity` is solved in about a million steps, on the original and two renumbered copies. None of the baselines solves it in 300 s.
- The others stay open or solved as they were: 14 more instances with parity constraints, in three forms each, with a limit of 300 million steps. `multiplier-circuits` takes fewer steps on two forms and more on the third, which may be chance.
- What it costs: at most 5 million steps on these 40 instances.
- Textbook formulas, 15 of them with 20 s each: random parity constraints, constraints on graphs, and the same sum in two orders. After solves all 15, before solves 12 (with 15 s), and Kissat 8. Of the seven that Kissat leaves open, symmetry breaking or the search already solved four. These weren't used for tuning, except that one showed a slow loop.

## Hot-loop and preprocessing tuning

All kept changes preserve the single-threaded search trajectory (identical conflicts and work on development instances), except for fixing large formulas skipping parity solving and keeping imported binary clauses at `BEST_GLUE`.

- `watch::find` bounds-check removal (`kernel/src/watch.rt`, `kernel/src/lib.rt`): checking `values.len() < self.is_fixed.len()` once in `Kernel::watch` and propagating `below (length values.now) clause.old` into `watch_other` and `find` removes the per-literal bounds check and stack spill in propagation. **1.038×** faster in the geometric mean across 10 development instances at 150 million steps (up to **1.08×** on `rbsat`), with identical search.
- BVA signature pre-filter (`solver/src/factor.rt`, `solver/src/occurrences.rt`): filtering `find_matches` with a 64-bit `rest_sign` mask after counting `work` avoids `Kernel::clause` and `marks` reads without altering which variables BVA adds. Combined with the other search-preserving changes below, **1.093×** faster in the geometric mean across 10 development instances at 60 million steps (up to **1.24×** on `subgraph-isomorphism` and **1.15×** on `prime-factoring`).
- Other kept changes: `Order::set_mode` updating only the active decision structure in `Order::release` (1–2.6% faster on large-variable formulas), `Table::new` resetting gate counts instead of re-collecting occurrence lists twice per variable, `kernel::symmetry` reusing one `marks` buffer across leaders and jumping `HEAD + clause.len()` over live clauses in `collect_uses`, `LiteralSet::take` using `Vec::with_capacity`, startup `tidy.rt`/`parity.rt` fixes (skipping redundant `clean_thoroughly` and eager `Engine::begin` when already settled, bounding `parity::find`'s count loop, and not skipping parity solving when symmetry breaking finds nothing), and `foreign_note(len)` keeping imported binary clauses at `BEST_GLUE` (`or_randxor` with 6 threads: 7.28 s to 6.12 s).
- Cumulative check (`bench/compare.py --seconds 30 --copies 1`, 58 runs on `dev`, `//solver/try` without PGO): **38 of 58 solved** vs 38 of 58, **0.96 times** the CPU seconds (**0.94 to 0.99** two-SE range across the 22 runs taking over 1 s). Regenerating `rattlesat/profile.txt` via `bench/profile.sh` further reduced `clustered-random-0bbdb9c1` from 12.09 s to 4.44 s and `quasigroup-completion-18206ac7` from 2.00 s to 1.21 s on `bench/bench.py check`.

Ideas tried on `dev` and dropped:

- **In-place `Engine::reduce` with threshold compaction:** 35/58 vs 35/58 (`0.98×`, CI 0.82 to 1.18), regressing `or_randxor` (+16% time/conflicts from unshortened clauses bloating vivification) and `prime-factoring` (>2× slower from stale watches and un-promoted binary watches).
- **Deleting `Watches::detach`:** not dead code—called from `Engine::replace` during vivification. Leaving stale watches inflated `watches.work` and cut vivification shortenings on `unknown-262a226a` by 27% (4584 to 3326).
- **Sharing one `Vivifier` literal count across `Kind::Learned` and `Kind::Original`:** stale counts after learned-clause vivification shifted the search trajectory and hurt `dev` solved count.
- **Skipping `work += 1` before BVA's `rest_sign` check / breaking `'columns` at `limit`:** lowered BVA's work counter ~10–20×, causing over-factoring (e.g. 20 to 82 added variables on `prime-factoring`) and losing 4 solves on 58 runs.
- **Congruence pass-limit increase and constant/unary gate collapse:** 0 diffs across 40 `dev` instances from raising the pass limit alone; adding ~175 LOC for constant/unary collapse only changed 2 `dev` instances and slowed `miter-9d20bb1b` by 100 ms.
- **Deleting `self.clear()` in `Record::improve` (`phases.rt`):** 33/58 vs 33/58 (`0.96×`, CI 0.75 to 1.23), mixing incompatible partial assignments and slowing `coloring-0b8d274c` ~10× on both copies.
- **Read-only prefix scan in `propagate::visit` and ternary fast path in `watch_other`:** prefix scan was noise (`1.003×` geomean); ternary fast path regressed across every instance (`0.970×` geomean) from extra code/branches in the inlined loop.
- **`#[inline]` on `Clauses::push`:** emitted identical machine code (LLVM declined to inline it).

## Multi-thread clause trading, portfolio diversity, and search ablations

- **Non-level-0 frequent clause trading + early launch + portfolio diversity (`engine/src/lib.rt`, `engine/src/trail.rt`, `engine/src/heap.rt`, `engine/src/order.rt`, `solver/src/restarts.rt`, `solver/src/search.rt`, `solver/src/worker.rt`, `solver/src/lib.rt`):**
  - `Engine::accept` places the two highest-priority watched literals (true at lowest level, then unset, then false at highest level) and backtracks only as far as needed instead of unconditionally calling `undo(0)`. `Trail::fixed()` exposes the level-0 prefix for sharing.
  - Workers initialize `Search::told` at startup (fixing a bug where all workers re-broadcast every initial level-0 unit on their first trade), launch after the first tidy round (`ALONE = 1`), trade with `ROOM = 1000` and size-scaled interval `max(300_000, 8 * variables)` (preventing thrashing on 590k-variable `bitvector`), and diversify VSIDS decay (`0.92`, `0.95`, `0.97`), focused restart margin (`1.05`, `1.1`, `1.20`, `1.25`), and Luby scale (`256`, `512`, `1024`, `2048`) matched to each worker's mode.
  - Confirmed on unseen seeds 31 and 32 (6 threads, 3 interleaved repeats, wall seconds): **16 of 16 wins** on non-bitvector UNSAT (`0.804×`, CI `0.730 to 0.887`), **0.863×** across all 18 UNSAT runs including `bitvector` (CI `0.757 to 0.983`), and **0.83×** across 10 fast `dev` formulas (10 of 10 solved, zero early-launch overhead). Size-scaling the trade interval restored 6/6 solves on `bitvector` + `hardware-model-checking` (`1.16×` → `1.07×`).

Ideas tried and dropped:

- **Clause protection (`rounds = 0` for tier 3) and dynamic glue tiers (`notes.rt`, `analyze.rt`, `clauses.rt`):** all four `rounds = 0` variants regressed on `dev` (`prime-factoring`, `hamiltonian`, `or_randxor`, `unknown`, `coloring`). Keeping tier-3's 1-round survival with a 31-round Tier-1 cap and per-mode dynamic 50%/90% quantiles was `1.03×` (CI `0.85 to 1.25`, 10/12 solved) on 60 s long UNSAT runs.
- **Late single-pass binary-graph transitive reduction (`implications.rt`, `simplify.rt`):** regressed on `dev` (`35/58` vs `38/58`, `+1 -4`, `1.12×`, CI `0.96 to 1.31`), likely because removing direct binary shortcuts weakens RattleSAT's 1-hop binary-reason minimization (`origin.other`).
- **ProbSAT local-search rephasing (`walk.rt`):** on 1 thread, all three schedule variants (`W1`–`W3`) were `1.05×–1.14×` slower even on a 16-instance SAT suite (`22/32`, `+4 -4` best). As a 6-thread specialist on 2 calm workers, unseen seeds 31+32 finished `22/26` vs `20/26` (`+4 -2`, `0.98×`, CI `0.83 to 1.16`) while slowing UNSAT spot checks by ~12%; dropped for failing the confirmation gate.
- **SAT sweeping (`sweep.rt` / `tiny.rt`):** existing Kissat `--sweep=0` ablation (`bench/work/notes/sweep/kissat.txt`) and `real2` runs (`r-c.txt`) showed Kissat itself only gains on 3 of 38 real circuits while RattleSAT's prior 1,589-LOC sweeping branch lost solves on both real circuits (`37/64` vs `38/64`) and general `dev` (`51/60` vs `55/60`, `1.17×`); not ported.

## Closing the SAT gap (rephasing, target phases, search maintenance, and lucky search)

On SC 2025 (`comparison.md`), RattleSAT led Kissat overall (51 vs 48) and on UNSAT (26 vs 18), but trailed on SAT (25 vs 30). To diagnose the SAT gap without touching `heldout` or `instances-2025.csv`, we built a leak-free 37-instance SAT diagnostic pool (`dev` + `bench/work/tune/tuning.csv`, disjoint from `heldout` sources and families) and ablated Kissat 4.0.5 across all 37 instances (35 s CPU):

- Kissat default: **18/37** (PAR-2 42.4 s); `--rephase=0`: **11/37** (50.7 s, `+2 -9`); `--target=0`: **12/37** (49.2 s, `+2 -8`); `--chrono=0`: **16/37** (44.2 s); `--walkeffort=0 --warmup=0`: **16/37** (42.6 s); `--walkeffort=0`: **17/37** (42.1 s); `--stable=2`: **17/37** (41.3 s). Target phases and rephasing accounted for nearly the entire SAT advantage.

Inspecting RattleSAT's search loop against Kissat exposed seven root causes, fixed via a clean modular refactor (`engine/src/phases.rt`, `engine/src/lib.rt`, new `solver/src/mode.rt`, slimmed `solver/src/restarts.rt`, `solver/src/search.rt`, new `solver/src/lucky.rt`, `solver/src/tidy.rt`):

1. **Rephase-order bug:** `Engine::count_conflict` previously overwrote `last` *before* `undo(0)`, so the next backtrack immediately clobbered the rephase with stale trail phases. Rephasing now runs only when settled inside `Search::maintain` (`mode → restart → rephase`) *after* `record_consistent()` and `undo(0)`.
2. **Calm-only target/best & BVE-safe sizing:** `Phases::record` records only in calm mode and adds the count of eliminated variables (`Phases::fit`), keeping trail-size thresholds reachable after BVE. Consistent trails are also recorded before restarts, mode switches, rephases, and round boundaries.
3. **Target seeding & Kissat overlay:** `Record::improve` overlays assigned literals onto `target`/`best` without calling `clear()`, and `apply_rephase` seeds `target` from the freshly rephased `last` (`Record::seed_from`) instead of wiping it to `UNSET`. (Unlike the earlier standalone removal of `clear()`, combining overlay with calm-only recording and `seed_from` avoids mixing focused-mode trails and sped `coloring-0b8d274c` up from 0.83 s to 0.11 s.)
4. **Mode/restart separation:** extracted `Mode` (`solver/src/mode.rt`) from `Restarts`, calling `restarts.reset_mode()` on mode transitions while keeping `Search::maintain`'s potential-decrease proof intact without changing `solver/specs/Lib.antt`.
5. **Work-capped lucky-assignment search (`solver/src/lucky.rt`):** extracted from `probe.rt`, adding zero-watch pure-polarity detection (`check_pure`), 1-level conflict flipping, and optional level-1 failed-literal learning. Runs non-learning before symmetry/parity/BVE (`EARLY_WORK = 5_000_000`, cutting `miter-9d20bb1b` from 2.10 s to 0.17 s while preserving symmetry breaking) and with learning after simplification (`LATE_WORK = 20_000_000`).

Multi-seed ablation on the 27 active leak-free SAT instances (`seeds 0, 1, 2` = 81 runs, 30 s CPU, `//solver/try` without PGO):

| Variant | Solved / 81 | PAR-2 (s) | vs Base (`+ -`, geo) |
|---|---|---|---|
| Baseline (`try_sat_base`) | 41 | 33.81 | — |
| Kissat 4.0.5 | 42 | 33.31 | `+13 -12`, 1.236× |
| `A0` (rephase after `undo(0)` only) | 40 | 34.15 | `+6 -7`, 0.978× |
| `A1a` (calm-only + BVE offset + overlay + `seed_from`) | 46 | 30.88 | `+14 -9`, 0.839× |
| `A1b` (same with `Record::clear()`) | 44 | 31.47 | `+11 -8`, 0.884× |
| `A2s_ovly` (`A1a` + `mode.rt` + settled `maintain`) | 43 | 31.81 | `+7 -5`, **0.740×** (0.575–0.952) |
| `C_lucky` (`A2s_ovly` + `lucky.rt`, uncapped) | 46 | 30.75 | `+13 -8`, 0.785× |
| **Kept (`A2s_ovly` + work-capped `lucky.rt`)** | **45** | **31.19** | **`+13 -9`, 0.792×** |

Verified PGO confirmation (`bazel build //rattlesat` with regenerated `profile.txt`, `antt-core --kernel both` passing with `axioms: none`), evaluated on brand-new unseen scrambled seeds never used during tuning:

- **Unseen SAT (108 runs: `sat27 × seeds 71–74`, 30 s CPU):** **56/108** (PAR-2 **33.16 s**) vs verified baseline **51/108** (35.01 s, `+13 -8`) and Kissat 4.0.5 **51/108** (35.58 s, `+17 -12`, `0.690×` geomean).
- **Unseen UNSAT (66 runs: `unsat22 × seeds 81–83`, 30 s CPU):** **39/66** (PAR-2 **26.28 s**) vs verified baseline **38/66** (26.53 s, `+1 -0`, `1.022×`, CI `0.986–1.060`).
- **Full 37 leak-free SAT pool (seed 0, 45 s CPU):** **22/37** (PAR-2 **44.34 s**) vs verified baseline **15/37** (56.72 s, `+8 -1`, `0.638×`, CI `0.425–0.958`) and Kissat 4.0.5 **18/37** (52.39 s, `+5 -1`, `0.572×`), solving 5 of the 6 previously Kissat-only instances plus 3 solved by neither before.
- **6-thread unseen seed 93 (35 `dev` formulas, 25 s wall, interleaved):** **25/35** (PAR-2 **16.14 s**) vs verified baseline **25/35** (16.69 s, `+2 -2`, `0.884×` geomean, CI `0.648–1.205`, including `circuit-multiplier` timeout→12.49 s, `hamiltonian-7d311f62` timeout→2.97 s, and `rbsat-3ed56242` 7.43 s→0.51 s).

Ideas tried and dropped:

- **Forced polarity phase on focused-only workers (`ForcedPhase`):** disabling phase saving on single-mode focused workers caused `prime-factoring` to regress to 0/2 in 6-thread runs (`seeds 91–92`); removing it restored 2/2 (`0.47×`) with zero effect on 1 thread.
- **`Engine::warmup` + `walk.rt` local-search rephasing:** `B1_warm` (`40/81`, PAR-2 33.68 s) and `B2_walk` (`42/81`, PAR-2 32.68 s) both underperformed the simpler `A2s_ovly` + `lucky.rt` core while adding propagation/memory-proof complexity; dropped.
- **Kissat `NLOG4N` mode schedule (`D_mode`) and global `NLOG3N` rephase schedule (`A2_nlog3`):** regressed on the 81-run SAT suite (`39/81`, 34.39 s and `38/81`, 35.05 s); dropped.
- **Keeping `Record::clear()` inside settled `maintain` (`A2s_setl`):** regressed sharply (`35/81`, 36.47 s vs `43/81`, 31.81 s without `clear()`); dropped.
