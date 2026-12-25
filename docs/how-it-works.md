# How RattleSAT works

RattleSAT is a CDCL solver. It guesses values for variables, follows what they imply, and learns a new clause from each conflict. This page describes how the code is organised and what differs from other solvers. [techniques.md](techniques.md) lists the papers behind each technique.

| Folder | Contents |
|---|---|
| [`formula`](../formula) | Reads DIMACS files and checks assignments |
| [`kernel`](../kernel) | Stores the clauses and performs every reasoning step |
| [`engine`](../engine) | Propagation, decisions, conflict analysis and backtracking |
| [`solver`](../solver) | Heuristics, simplification, symmetries, parity constraints and threads |
| [`rattlesat`](../rattlesat) | The command line program |

Each folder has the code in `src/`, the specification in `specs/` and the proofs in `proofs/`.

## The kernel

Only the kernel can declare a formula unsatisfiable. It owns the clauses and offers a small set of operations on them, such as resolving two clauses or removing one that follows from another. Each operation is proved sound, and the rest of the solver can change clauses only through them. A mistake in a heuristic can therefore make the solver slower, but it can't lead to a wrong answer. Proof assistants of the HOL family are built the same way.

Other verified approaches let an ordinary solver write a certificate and check it afterwards. Here the proof is about the solver, so there is nothing to check after a run. A new technique needs a proof once, but no certificate format.

## Termination

The engine is proved never to get stuck. Every conflict leads to a new clause or shows that the formula is unsatisfiable. Once all variables have a value, the clauses are checked, and one that isn't satisfied counts as a conflict, so the search continues.

To show that the search ends, `potential` in [`solver/specs/Lib.antt`](../solver/specs/Lib.antt) defines a number that decreases with every step. The search runs in rounds. A round ends after a certain number of conflicts, when old clauses may be deleted, and the next round is longer. Each conflict adds a clause, and the memory for clauses is bounded, so the rounds can't grow forever. Between two conflicts, the search goes back at most twice, and each decision leaves fewer variables without a value.

With several threads, the same argument holds for each of them. In theory, all threads could stop without an answer. In that case the first one continues alone.

## Simplification

The solver simplifies the formula before the search and again while it runs. The files are in [`solver/src`](../solver/src):

| File | Technique |
|---|---|
| `substitute.rt` | Replaces equivalent literals |
| `congruence.rt` | Finds gates that compute the same function |
| `subsume.rt` | Subsumption and strengthening |
| `eliminate.rt` | Bounded variable elimination, using gate definitions |
| `factor.rt` | Bounded variable addition |
| `probe.rt` | Failed literal probing |
| `vivify.rt` | Shortens clauses by propagation |

Some of these steps change the set of satisfying assignments, so an assignment for the simplified formula has to be translated back. The kernel marks each clause as needed or redundant. It gives up a needed clause only if the clause follows from other needed ones, or if one of its variables is being eliminated together with all clauses that contain it. In the second case it records what `back.rt` needs to restore the variable's value. This translation is proved to always succeed.

## Symmetries

Some formulas stay the same when certain variables trade places, such as the pigeons in the pigeonhole problem. Before the first simplification, the solver turns the formula into a graph (`graph.rt`), searches for symmetries of that graph (`partition.rt`, `symmetry.rt`) and chooses which ones to break (`leaders.rt`). For each symmetry, the kernel checks that it maps every clause to another clause, and then adds short clauses that exclude some of the symmetric assignments. If the formula was satisfiable, it stays satisfiable.

## Parity constraints

A group of clauses can say that an odd or even number of certain variables is true. Clause learning handles such constraints badly, but they can be added like linear equations. `parity.rt` finds them after the symmetries and applies Gaussian elimination. The kernel checks that the clauses imply each constraint and repeats the useful sums. It then adds the result if that is a contradiction, a fixed variable, or two variables that are always equal or always different. Longer results aren't used.

## Threads

The first thread starts alone. It breaks symmetries, solves parity constraints and simplifies, so easy formulas are finished before other threads are started. The others then continue from its simplified formula, each with its own kernel. They differ in how often they restart and which values they try first.

The threads exchange fixed literals and their best learned clauses. A kernel can't recheck a clause from another thread, so its interface asks for a proof that the clause follows from the shared formula. The type `Batch` in `exchange.rt` carries that proof, and only clauses from a kernel can be put into one. A batch is written once and only read afterwards, so no thread waits for a lock.

## Working on the code

`bazel run //solver:solver.dev` checks one folder's proofs quickly and prints the open goals. It is meant for development and gives no guarantee. Only `bazel build //rattlesat` checks everything. The compiler optimizes with a profile, `rattlesat/profile.txt`, which `bench/profile.sh` measures. An outdated profile makes the program a little slower, but it can't make it wrong. [`CLAUDE.md`](../CLAUDE.md) has the project's rules.
