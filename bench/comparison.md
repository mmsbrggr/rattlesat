# Comparison on the instances of SAT Competition 2025

These rules were fixed before any solver ran on these instances. The results will be published whatever they are.

## Instances

The main track of 2025 has 400 instances. Three of them are left out because they are in `instances.csv`. The other 397 are in a random order that depends only on a fixed seed and their identifiers. `instances-2025.csv` has the first 100. If that isn't enough for a clear result, the next 100 follow, and so on.

RattleSAT wasn't tuned on any of these instances. Its techniques were chosen with the results of 2026 in mind, which is why this comparison uses 2025.

## Solvers

| Solver | Version | What is verified |
|---|---|---|
| RattleSAT | the commit is noted here before the first run | The whole program |
| IsaSAT | SAT Competition 2026 | The solver, but not its parser and output |
| CaDiCaL with cake_lpr | 3.1.1 | The checker, which reads the formula and CaDiCaL's proof |
| CaDiCaL | 3.1.1 | Nothing |
| Kissat | 4.0.5 | Nothing |

Each one runs with its default options and one thread. CaDiCaL with cake_lpr is reported twice: with only the time to solve and write the proof, and with the time to check it as well.

## Runs

Each run gets 300 seconds of CPU time and 6 GiB of memory. Four runs share the machine, each pinned to a physical core. They slow each other down, but this affects all solvers alike. Runs during which programs other than these four used more than half a CPU thread are repeated once at the end.

A model is checked against the formula. An answer that contradicts the known result or another solver's checked answer counts as wrong. A proof that cake_lpr doesn't accept within 3000 seconds counts as unsolved.

## What is reported

The main result is the number of solved instances and the PAR-2 score, for all instances and separately for satisfiable and unsatisfiable ones. For each pair of solvers, the instances that only one of them solves are counted, with an exact sign test. A difference counts as clear if its p-value is below 0.05.

RattleSAT isn't changed or tuned in response to these results before they are published.
