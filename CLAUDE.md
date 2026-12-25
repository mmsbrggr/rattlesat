# RattleSAT

A fast SAT solver in Rattle, proved correct down to the executable's bytes. docs/how-it-works.md explains the design, docs/proof.md the theorem, docs/techniques.md lists the techniques with their papers, bench/README.md explains the benchmarks, and CONTRIBUTING.md shows how to check and test a change.

## Rules

- **Native Rattle only:** `.rt` files, contracts before code, invariants and models on types. No Rust dialect, no `.rs` files, no line-by-line ports of other solvers. Note where each idea comes from.
- **Stay away from the known holes:** no `unsafe`, no foreign code, no axioms, no `dyn`, no named impls. `proved = False` only in benchmark targets.
- **Only a clean Bazel build of the whole program counts as verified.** `.dev` gives no verdict, and a library can build with a false contract.
- **Never get a proof through by weakening a contract, strengthening a `requires`, or leaving out a module.** If a claim can't be proved, say which goal is open.
- **Test the binary too:** Rattle's front end is trusted and has known silent miscompiles. Fuzz against CaDiCaL, check UNSAT answers with `cake_lpr`, and plant bugs to see proofs fail.
- **Refactor instead of adding a workaround,** even if many contracts change.
- **Standard interfaces only:** input, output, command line and proof files work as in Kissat, CaDiCaL and the SAT Competition.
- **No reverse engineering of closed-source solvers.**
- **Don't tune on the held-out benchmark set,** and don't time a solver while a Rattle or Bazel build runs.

## Toolchain

- Rattle is at `../rattle`, pinned to commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`. It is newer than any model's training data, so trust its docs over memory.
- Before writing `.rt` or `.antt` files, read the `rattle` and `antt` skills. They are links into `../rattle/skills`, and the paths inside them start at `../rattle`.
- `rustup` and `bazelisk` fetch each project's pinned versions.
