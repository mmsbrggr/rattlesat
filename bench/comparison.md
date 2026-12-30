# Comparison on the instances of SAT Competition 2025

RattleSAT 0.3.0 against RattleSAT 0.2.0, Kissat, CaDiCaL and IsaSAT on 100 instances that it was never tuned on. The [rules](#rules) were fixed before any solver ran on these instances.

## Results

Instances solved within 300 seconds and 6 GiB of memory, on one thread:

| Solver | Solved, of 100 | Satisfiable | Unsatisfiable |
|---|--:|--:|--:|
| RattleSAT 0.3.0 | 55 | 29 | 26 |
| RattleSAT 0.2.0 | 51 | 25 | 26 |
| Kissat 4.0.5 | 48 | 30 | 18 |
| CaDiCaL 3.1.1 | 44 | 28 | 16 |
| CaDiCaL, writing proofs | 44 | 28 | 16 |
| CaDiCaL, with the time to check them | 42 | 28 | 14 |
| IsaSAT | 19 | 11 | 8 |

PAR-2 is the mean time in seconds, where an unsolved instance counts as 600. 44 instances are known to be satisfiable and 49 to be unsatisfiable. The other 7 are open:

| Solver | PAR-2 | Satisfiable | Unsatisfiable |
|---|--:|--:|--:|
| RattleSAT 0.3.0 | 299.2 | 232.0 | 316.7 |
| RattleSAT 0.2.0 | 327.7 | 293.9 | 319.0 |
| Kissat 4.0.5 | 355.9 | 242.5 | 422.9 |
| CaDiCaL 3.1.1 | 365.7 | 258.7 | 428.4 |
| CaDiCaL, writing proofs | 368.4 | 261.7 | 431.1 |
| CaDiCaL, with the time to check them | 378.3 | 261.7 | 451.3 |
| IsaSAT | 495.1 | 465.4 | 506.7 |

No solver gave a wrong answer. The raw data is in [`results/2026-12-30-rattlesat-2025.csv`](results/2026-12-30-rattlesat-2025.csv) (RattleSAT 0.3.0) and [`results/2026-12-26-comparison.csv`](results/2026-12-26-comparison.csv) (0.2.0 and the other solvers).

The differences to CaDiCaL, CaDiCaL with proof checking, and IsaSAT are clear (p < 0.05). The difference to Kissat could still be chance:

| Solvers | Only the first solves | Only the second solves | p-value |
|---|--:|--:|--:|
| RattleSAT 0.3.0 and Kissat | 17 | 10 | 0.25 |
| RattleSAT 0.3.0 and CaDiCaL | 17 | 6 | 0.035 |
| RattleSAT 0.3.0 and CaDiCaL with checking | 17 | 4 | 0.0072 |
| RattleSAT 0.3.0 and IsaSAT | 37 | 1 | < 0.0001 |
| RattleSAT 0.3.0 and RattleSAT 0.2.0 | 5 | 1 | 0.22 |
| Kissat and CaDiCaL | 13 | 9 | 0.52 |
| Kissat and CaDiCaL with checking | 14 | 8 | 0.29 |
| Kissat and IsaSAT | 29 | 0 | < 0.0001 |
| CaDiCaL and IsaSAT | 26 | 1 | < 0.0001 |
| CaDiCaL with checking and IsaSAT | 24 | 1 | < 0.0001 |

CaDiCaL solves the same instances with and without writing proofs.

### Where RattleSAT is ahead

- RattleSAT 0.3.0 solves 11 instances in less than 4 seconds each that none of the others solves (five from `scheduling`) by breaking symmetries and solving parity constraints, plus `at-least-two-sol-cdf559a1` in 140 s. When 0.2.0 ran those 11 fast instances while writing a proof file (which disables symmetries and parity), it solved four in 37 to 75 seconds and not the other seven.
- 38 instances are solved by both RattleSAT 0.3.0 and Kissat. RattleSAT needs 2169 seconds for them in total and Kissat 2703, and each is faster on 19 of them.
- On satisfiable instances, RattleSAT 0.3.0 improves by +4 solves over 0.2.0 (`+5 -1`: gaining `argumentation-9754fc1a`, `md5-equivalence-checking-753757e8`, `polynomial-multiplication-7e58b502`, `pythagorean-triples-4c7e09f0`, and `stedman-triples-cdd89d1b`; losing `graceful-production-42fdd4f4`), lowering its SAT PAR-2 from 293.9 to 232.0 (ahead of Kissat's 242.5).
- On the 50 instances solved by both 0.3.0 and 0.2.0, total CPU time fell 23% (2569 seconds vs 3344).

### Where it is behind

- Kissat still solves one more satisfiable instance (30 vs 29), and is better at long searches: it solves 9 instances after more than 100 seconds that RattleSAT doesn't solve. The other way round, there are 4.
- 38 instances are solved by both RattleSAT 0.3.0 and CaDiCaL. RattleSAT needs 2269 seconds for them in total and CaDiCaL 2042, and each is faster on 19 of them (with proof checking, CaDiCaL takes 2438 seconds and RattleSAT is faster on 22 of 38).
- Of the 10 instances that Kissat solves and RattleSAT 0.3.0 doesn't, five are about circuits: `circuit-equivalence-checking`, `miter` and three of `hardware-model-checking`.
- RattleSAT 0.3.0 needs more memory than Kissat on 18 of the 22 formulas over 50 MB, though less than CaDiCaL on all of them.

### With more memory

20 of the 500 runs, on six instances, ended because 6 GiB weren't enough: 2 of RattleSAT, 3 each of Kissat and IsaSAT, and 12 of CaDiCaL, half of them with proofs. They count as unsolved. We ran them again with 16 GiB:

| Solver | Solved with 6 GiB | Solved with 16 GiB |
|---|--:|--:|
| RattleSAT | 51 | 51 |
| Kissat | 48 | 50 |
| CaDiCaL | 44 | 46 |
| CaDiCaL, with the time to check the proofs | 42 | 44 |
| IsaSAT | 19 | 20 |

All of the additional instances are satisfiable. Kissat's two are from `md5-equivalence-checking`, with formulas of more than 3 GB. For RattleSAT, CaDiCaL and IsaSAT, 16 GiB weren't enough for them either. The raw data is in [`results/2026-12-26-comparison-16gib.csv`](results/2026-12-26-comparison-16gib.csv).

### Is IsaSAT set up correctly?

It solves few instances, so we checked. We ran it on the 14 development instances that it solved in SAT Competition 2026, with a limit of 900 seconds. It solved the 11 for which it had needed up to 576 seconds there, each in 0.75 to 0.99 times that time. It didn't solve the other three, for which it had needed over 2200 seconds. The competition's limit is 5000 seconds.

## Rules

The results were to be published whatever they are.

### Instances

The main track of 2025 has 400 instances. Three of them are left out because they are in `instances.csv`. The other 397 are in a random order that depends only on a fixed seed and their identifiers. `instances-2025.csv` has the first 100. They are sorted by the SHA-256 checksum of `rattlesat-2025:` and the identifier.

RattleSAT wasn't tuned on any of these instances. Its techniques were chosen with the results of 2026 in mind, which is why this comparison uses 2025. About a quarter of the 100 instances are from families that also occur among the 40 development instances, such as `scheduling`.

### Solvers

| Solver | Version | What is verified |
|---|---|---|
| RattleSAT 0.3.0 | 0.3.0 (solver code at commit 7de1f4b before the version-string bump) | The whole program |
| RattleSAT 0.2.0 | 0.2.0, built from commit f954f4c | The whole program |
| IsaSAT | SAT Competition 2026 | The solver, but not its parser and output |
| CaDiCaL with cake_lpr | 3.1.1 | The checker, which reads the formula and CaDiCaL's proof |
| CaDiCaL | 3.1.1 | Nothing |
| Kissat | 4.0.5 | Nothing |

Each one runs with its default options and one thread. CaDiCaL with cake_lpr is reported twice: with only the time to solve and write the proof, and with the time to check it as well.

### Runs

Each run gets 300 seconds of CPU time and 6 GiB of address space, which can run out before that much memory is in use. Four runs share the machine, each pinned to a physical core. They slow each other down, but this affects all solvers alike. The three instances of more than 1 GB run two at a time, so that the memory suffices. A run of at least 5 seconds during which programs other than these four used more than half a CPU thread is repeated once at the end. The kernel's own threads, which write the proofs to the disk, don't count as other programs.

This command repeats the runs in about 7 hours on the same machine. The formulas take 14 GB of disk space.

```sh
bench/bench.py run --instances bench/instances-2025.csv --set 2025 --solvers rattlesat,isasat,cadical-lrat,cadical,kissat --jobs 4 --memory 6 --out FILE
```

We ran the three largest instances separately, with `--jobs 2`. The `.json` file describes this last call. In the raw data, `other_cpu` also counts the runs at the same time.

A model is checked against the formula. An answer that contradicts the known result or another solver's checked answer counts as wrong. cake_lpr gets a heap of 6 GiB instead of its usual 4, so that it has as much memory as the solvers. A proof that it doesn't accept within 3000 seconds counts as unsolved.

### What is reported

The main result is the number of solved instances and the PAR-2 score, for all instances and separately for satisfiable and unsatisfiable ones. For each pair of solvers, the instances that only one of them solves are counted, with an exact sign test. A difference counts as clear if its p-value is below 0.05.

RattleSAT isn't changed or tuned in response to these results before they are published.

## What happened during the runs

At first, the rules said that the next 100 instances follow if the result isn't clear. We stopped at 100. At the same rate, even all 397 wouldn't settle the difference to Kissat.

The comparison was paused for a little over an hour on 26 December 2026, after 176 of its 500 runs. RattleSAT had missed a circuit formula that Kissat solved, and we wanted to know whether SAT sweeping should be in the release. On our own practice instances it cost more than it gained, so it was left out. The comparison then went on with the same executable, the same instances and the results so far.

26 runs were disturbed by other programs and repeated, as the rules say. All of them ended as before. [`results/2026-12-26-comparison-disturbed.csv`](results/2026-12-26-comparison-disturbed.csv) has the first attempts.
