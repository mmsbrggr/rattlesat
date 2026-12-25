# RattleSAT

[![Licence: MIT](https://img.shields.io/badge/Licence-MIT-blue.svg)](LICENSE)

RattleSAT is a [SAT solver](https://en.wikipedia.org/wiki/SAT_solver) whose answers are proved correct. It is written in [Rattle](https://github.com/anthropics/rattle), a language similar to Rust whose compiler checks proofs about the program. The proof covers the whole executable, from reading the input to printing the answer.

It is a CDCL solver in the tradition of [MiniSat](https://github.com/niklasso/minisat), [CaDiCaL](https://github.com/arminbiere/cadical) and [Kissat](https://github.com/arminbiere/kissat). It simplifies the formula before and during the search, breaks symmetries, solves parity constraints by Gaussian elimination, and can use several threads.

> [!NOTE]
> Rattle and RattleSAT both date from December 2026. Treat them as experimental.

## What is proved

- If RattleSAT prints `s SATISFIABLE`, the assignment that follows satisfies the formula.
- If it prints `s UNSATISFIABLE`, no assignment satisfies the formula.
- The solver always terminates with one of these two answers, unless the clauses outgrow the 8 GB of memory that it has for them. Then the program prints `s UNKNOWN`.

This relies on Rattle's proof checker and on its models of the processor and of Linux, and it assumes that the machine doesn't run out of memory. [docs/proof.md](docs/proof.md) shows the theorem and lists everything that you have to trust.

## Installation

The [latest release](https://github.com/mmsbrggr/rattlesat/releases/latest) has an executable for Linux on x86-64. It needs a processor with AVX2 and nothing else.

This page describes the current source code. The released version 0.1.0 only reads from standard input, takes the number of threads as its argument, as in `rattlesat 6 < example.cnf`, and can't write proofs.

### Building from source

Building also checks all proofs. You need GCC, [rustup](https://rustup.rs), and [Bazelisk](https://github.com/bazelbuild/bazelisk) installed as `bazel`.

Rattle has no binary releases yet, so you have to build its compiler first. According to its documentation, this takes four to six hours on 12 cores and needs 32 GB of memory. The two repositories must be next to each other:

```sh
git clone https://github.com/anthropics/rattle
git -C rattle checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd rattle/antt && rustup target add x86_64-unknown-linux-musl)
(cd rattle/rattle && ./bootstrap.sh)
```

Then build RattleSAT. This takes about 8 minutes on a laptop with six cores.

```sh
git clone https://github.com/mmsbrggr/rattlesat
cd rattlesat
bazel build //rattlesat
```

The executable is `bazel-bin/rattlesat/rattlesat`.

## Usage

RattleSAT reads a formula in the [DIMACS format](https://satcompetition.github.io/2026/benchmarks.html), from a file or from standard input:

```console
$ cat example.cnf
p cnf 3 3
1 2 0
-1 3 0
-2 -3 0
$ rattlesat example.cnf
s SATISFIABLE
v -1
v 2
v -3
v 0
```

It uses one thread by default. For more, use `--threads`, as in `rattlesat --threads=6 example.cnf`.

With a second path, as in `rattlesat example.cnf proof.out`, RattleSAT also writes a proof if the formula is unsatisfiable. The format is binary DRAT, which checkers like [drat-trim](https://github.com/marijnheule/drat-trim) read. It then uses only one thread, and doesn't break symmetries or solve parity constraints, so some formulas take much longer. An existing file with a name like that of a formula, such as `example.cnf`, is only overwritten with the option `-f`.

The exit status is 10 for satisfiable, 20 for unsatisfiable, 0 for unknown and 1 for an error.

`rattlesat --help` lists the options, and `rattlesat --version` prints the version.

## Performance

Instances solved within 300 seconds on one thread, out of 40 from the SAT Competitions:

| | All 40 | 8 with symmetries or parity constraints | 32 others |
|---|--:|--:|--:|
| RattleSAT 0.1.0 | 32 | 8 | 24 |
| Kissat 4.0.5 | 29 | 3 | 26 |
| CaDiCaL 3.1.1 | 22 | 1 | 21 |

These are the results of version 0.1.0. The current code hasn't been timed yet. RattleSAT was tuned on these instances, so this is not an independent comparison. [bench/README.md](bench/README.md) describes the method and has the full results.

## Documentation

- [How RattleSAT works](docs/how-it-works.md)
- [Techniques and where they come from](docs/techniques.md)
- [What is proved, and what you have to trust](docs/proof.md)
- [Benchmarks and fuzzing](bench/README.md)
- [Contributing](CONTRIBUTING.md)

## Licence

RattleSAT is available under the [MIT licence](LICENSE). [NOTICE.md](NOTICE.md) lists the code and ideas that come from other projects. The code and the proofs were written with [Claude Code](https://claude.com/claude-code).
