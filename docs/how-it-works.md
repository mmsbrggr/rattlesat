# How RattleSAT works

RattleSAT is a CDCL solver. It guesses values for variables, follows what they imply, and learns a new clause from each conflict. This page describes how the code is organised and what differs from other solvers. [techniques.md](techniques.md) lists the papers behind each technique.

| Folder | Contents |
|---|---|
| [`formula`](../formula) | Reads DIMACS files and checks assignments |
| [`kernel`](../kernel) | Stores the clauses and performs every reasoning step |
| [`engine`](../engine) | Propagation, decisions, conflict analysis and backtracking |
| [`solver`](../solver) | Heuristics, simplification, symmetries, parity constraints and threads |
| [`rattlesat`](../rattlesat) | The command line program |

Each folder has the code in `src/`, the specification in `specs/` and the proofs in `proofs/`. `formula` and `kernel` also have `lemmas/`, which the proofs of other folders use.

## Reading the code

Four files give the outline, from the outside to the inside:

1. [`solver/src/lib.rt`](../solver/src/lib.rt) has `solve`. Its contract says what each answer means, and its code how one thread starts and the others join.
2. [`solver/src/search.rt`](../solver/src/search.rt) has the main loop in `advance`: propagate, decide, learn from a conflict, and tidy up between two rounds.
3. [`engine/src/lib.rt`](../engine/src/lib.rt) has the type `Engine` with these steps. It joins the kernel with the trail and the watches.
4. [`kernel/src/lib.rt`](../kernel/src/lib.rt) has the type `Kernel`. Read the comments on its invariants first. Every method keeps them, and the answers rest on them.

Some habits come up everywhere:

- In a heuristic, `None` means that it gives up, because it reached a limit or found something that doesn't make sense. The search goes on without it, since each step so far was one of the kernel's. In an `Option<Option<...>>`, the outer `None` says that, and the inner one is an answer. The kernel gives `None` for a step that it refuses, and a `?` hands that on.
- A label such as `'columns` names the invariant of a loop. The invariant and the number that decreases are in the folder's `proofs/Invariants.antt`, under the name of the function. For a `for` loop without a label, the name is `loop-` and the variable. In a heuristic, most invariants say nothing (`⊤`), since nothing has to be proved about it. `proofs/Lib.antt` proves what remains to be shown. Both files follow the order of the source files.
- `steps_left` starts at `u64::MAX` and makes sure that a loop ends when the real reason would need a longer proof. No run comes near that number.
- `facts()` does nothing when the program runs. A type's invariants are only known where its fields are read, and this call makes them known to the caller's proof.

## The kernel

Only the kernel can declare a formula unsatisfiable. It owns the clauses and offers a small set of operations on them, such as resolving two clauses or removing one that follows from another. Each operation is proved sound, and the rest of the solver can change clauses only through them. A mistake in a heuristic can therefore make the solver slower, but it can't lead to a wrong answer. Proof assistants of the HOL family are built the same way.

Other verified approaches let an ordinary solver write a certificate and check it afterwards. Here the proof is about the solver, so there is nothing that has to be checked after a run. RattleSAT can still write a proof file for others to check.

## Termination

The engine is proved never to get stuck. Every conflict leads to a new clause or shows that the formula is unsatisfiable. Once all variables have a value, the clauses are checked, and one that isn't satisfied counts as a conflict, so the search continues.

To show that the search ends, `potential` in [`solver/specs/Lib.antt`](../solver/specs/Lib.antt) defines a number that decreases with every step. The search runs in rounds. A round ends after a certain number of conflicts, when old clauses may be deleted, and the next round is longer. Each conflict adds a clause, and the memory for clauses is bounded, so the rounds can't grow forever. Between two conflicts, the search goes back at most twice, and each decision leaves fewer variables without a value.

With several threads, the same argument holds for each of them. In theory, all threads could stop without an answer. In that case the first one continues alone.

## Simplification

The solver simplifies the formula before the search and again while it runs, always between two rounds. [`tidy.rt`](../solver/src/tidy.rt) says what happens there and in which order, and [`simplify.rt`](../solver/src/simplify.rt) does the same for the first six of these techniques. All of them are in [`solver/src`](../solver/src):

| File | Technique |
|---|---|
| `substitute.rt` | Replaces equivalent literals |
| `gates.rt` | Finds gates, which are clauses that define a variable by others |
| `congruence.rt` | Finds gates that compute the same function |
| `subsume.rt` | Subsumption and strengthening |
| `eliminate.rt` | Bounded variable elimination, using gate definitions |
| `factor.rt` | Bounded variable addition |
| `lucky.rt` | Lucky-assignment search |
| `probe.rt` | Failed literal probing |
| `vivify.rt` | Shortens clauses by propagation |

Some of these steps change the set of satisfying assignments, so an assignment for the simplified formula has to be translated back. The kernel marks each clause as needed or redundant. It gives up a needed clause only if the clause follows from other needed ones, or if one of its variables is being eliminated together with all clauses that contain it. In the second case it records what `back.rt` needs to restore the variable's value. This translation is proved to always succeed.

## Symmetries

Some formulas stay the same when certain variables trade places, such as the pigeons in the pigeonhole problem. Before the first simplification, the solver removes clauses that come twice (`doubles.rt`) and gives the literals colours, which are equal for literals that a symmetry joins (`colours.rt`). If all colours differ, there is no symmetry. Otherwise, it turns the formula into a graph (`graph.rt`), searches for symmetries of that graph (`partition.rt`, `symmetry.rt`, with guesses from `signatures.rt`) and chooses which ones to break (`leaders.rt`). It starts with clauses that exclude each other, such as those for the vertices of a clique in a graph colouring (`cliques.rt`). For each symmetry, the kernel checks that it maps every clause to another clause, and then adds short clauses that exclude some of the symmetric assignments. If the formula was satisfiable, it stays satisfiable.

The new clauses and what follows from them can bring out further symmetries. Unless the formula is large, the solver repeats this until it finds none or reaches a limit. Each time, the kernel checks the symmetries against all clauses that it has at that point, including those it added before.

## Parity constraints

A group of clauses can say that an odd or even number of certain variables is true. Clause learning handles such constraints badly, but they can be added like linear equations. `parity.rt` finds them after the symmetries and applies Gaussian elimination. The kernel checks that the clauses imply each constraint and repeats the useful sums. It then adds the result if that is a contradiction, a fixed variable, or two variables that are always equal or always different. Longer results aren't used.

## Threads

The first thread starts alone. It breaks symmetries, solves parity constraints and simplifies, so easy formulas are finished before other threads are started. The others then continue from its simplified formula, each with its own kernel ([`worker.rt`](../solver/src/worker.rt)). They differ in search mode, initial phase, VSIDS decay, restart margin and Luby scale.

The threads exchange fixed literals and their best learned clauses frequently without resetting the trail to level 0 when accepting clauses. A kernel can't recheck a clause from another thread, so its interface asks for a proof that the clause follows from the shared formula. The type `Batch` in `exchange.rt` carries that proof, and only clauses from a kernel can be put into one. A batch is written once and only read afterwards, so no thread waits for a lock.

## Memory

The program reads the formula in pieces, so the text is never in memory as a whole. The clauses go into one list of numbers, and the kernel takes that list over instead of copying it. In the kernel, two words come before each clause, and in the list, one word ends it. So the list gets one more word for each clause, and [`loading.rt`](../kernel/src/loading.rt) moves the clauses back in place, the last one first. The proof that an assignment is right still goes back to the original formula, but only the contracts refer to it. When clauses are removed, the kernel closes the gaps in place.

Some formulas mostly consist of units and of what follows from them. So the search fixes those literals and removes the clauses that they make true before it builds the first watch lists.

A simplification frees its lists when it is done. Some of them could grow much larger than the formula. The lists of parity constraints, of symmetries, and of clauses that match while a variable is added therefore belong to types with a limit, and it is proved that the limit holds. A technique that reaches its limit gives up or leaves something out, which can't change the answer. Other lists have no proved limit, such as the watches, or the steps that the search for symmetries records to compare them.

## Proof files

`rattlesat formula.cnf proof.out` also writes a proof if the formula is unsatisfiable, in the binary DRAT format that Kissat and CaDiCaL write by default. Checkers like drat-trim read it.

The kernel writes the lines, since it is the only place where clauses change. [`lines.rt`](../kernel/src/lines.rt) turns each step into bytes: a new clause becomes an addition, and a clause that is removed becomes a deletion. To eliminate a variable, the kernel first adds the resolvents and then deletes the variable's clauses. For a new variable, it adds the clauses that define it. These don't follow from the others, but the checker accepts them because the variable is in no clause before them. It is proved that a checker that follows the lines always has every clause that the kernel has, except for clauses that are always true. The search hands the lines out step by step (`Prover` in [`prover.rt`](../solver/src/prover.rt)), so the program writes them while it searches. Those of a simplification stay in memory until it ends.

Checkers read the format in slightly different ways, so the files avoid what they disagree on. drat-trim ignores the deletion of a clause with one literal, so none is deleted. dsr-trim refuses a new clause that contains a literal and its negation, and if the first literal comes twice, it reads the rest as a witness. So the kernel writes no such clause. Both guess from the first bytes whether a file is binary, and a deletion there can mislead dsr-trim, so a file begins by adding one of the formula's clauses again.

With a proof, RattleSAT uses only one thread, and the two steps that the kernel can't write down yet are off: breaking symmetries and solving parity constraints. Some formulas that are easy without a proof are therefore out of reach with one. Everything else takes the same steps with and without a proof.
