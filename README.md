<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/logo-dark.svg">
    <img src="docs/pictures/logo-light.svg" width="164" alt="A rattlesnake in the shape of a check mark">
  </picture>
</p>

<h1 align="center">RattleSAT</h1>

<p align="center"><b>A SAT solver verified down to its bytes</b></p>

RattleSAT is a [SAT solver](https://en.wikipedia.org/wiki/SAT_solver) that is proved correct, from reading the input to printing the answer, down to the bytes of its executable. It is written in [Rattle](https://github.com/anthropics/rattle), a language similar to Rust that checks such proofs and came out in December 2026. The code and the proofs were written with [Claude Code](https://claude.com/claude-code). In [a comparison](#how-fast-it-is), it keeps up with leading solvers such as Kissat.

## What is proved

- If RattleSAT prints `s SATISFIABLE`, the assignment that follows satisfies the formula.
- If it prints `s UNSATISFIABLE`, no assignment satisfies the formula.
- The solver always terminates with one of these two answers, unless the clauses outgrow the 8 GB of memory that it has for them. Then the program prints `s UNKNOWN`.

This holds for every input and any number of threads, as long as the machine doesn't run out of memory.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/proof-dark.svg">
  <img src="docs/pictures/proof-light.svg" width="640" alt="A chain from the specification to the program to the executable to your computer. The first two steps are proved. The last one is trusted and tested: the real machine behaves like Rattle's model of it. Also trusted are Rattle's proof checker, the way it reads the source code and the specification, and the build tools.">
</picture>

The [specification](docs/proof.md#checking-the-statement-yourself) has about 650 lines. It is all you have to read to know what was proved, because the build fails if a proof is missing or wrong.

You do have to trust Rattle, which is a research preview. Its proof checker has accepted false proofs before. [docs/proof.md](docs/proof.md) explains which bugs are known and what they mean for RattleSAT. Until Rattle has matured, treat both as experimental.

To test the proofs, 137 bugs were planted in the source, one at a time. The proofs failed for 136 of them, although for some only because a name no longer matched. The one that got through changes something that the specification doesn't ask for.

## How fast it is

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/speed-dark.svg">
  <img src="docs/pictures/speed-light.svg" width="640" alt="One dot for each of 100 formulas, by the time that each solver takes. Within 300 seconds, RattleSAT solves 55, Kissat 48, CaDiCaL 44 and IsaSAT 19.">
</picture>

Each dot is one of 100 formulas from the SAT Competition 2025, on which RattleSAT was never tuned. Kissat and CaDiCaL are leading solvers without a proof, and IsaSAT is verified too. RattleSAT gains most from formulas with symmetries or parity constraints, while Kissat is better at long searches. The [comparison](bench/comparison.md) has the details, and says which differences could be chance.

## Why I built it

I come from formal verification, where coming up with the proofs has always been the hard part. AI is changing that. In mathematics, it already writes proofs that Lean then checks, and the guarantee comes from the check.

Rattle brings this idea to low-level programs. You keep the control that you have in Rust or C, and you can prove properties of your program down to the byte. It is a prototype and may still have bugs, but to me this looks like the future, so I wanted to try it.

A SAT solver is a great place to do that. To be fast, it needs intricate low-level code, and yet it is easy to say exactly what a right answer is.

## Try it

The [latest release](https://github.com/mmsbrggr/rattlesat/releases/latest) has an executable for Linux on x86-64 that only needs a processor with AVX2.

```sh
curl -sSL https://github.com/mmsbrggr/rattlesat/releases/download/v0.3.0/rattlesat-0.3.0-linux-x86_64.tar.gz | tar -xz
cd rattlesat-0.3.0-linux-x86_64

./rattlesat formula.cnf              # one thread
./rattlesat --threads=6 formula.cnf  # six threads
./rattlesat formula.cnf proof.out    # also writes a proof if there is no solution
```

Input, output and [proof files](docs/how-it-works.md#proof-files) have the formats of the SAT Competition. If you have no formula at hand, take one from [bench/smoke](bench/smoke).

## How it works

RattleSAT is a CDCL solver with the [techniques](docs/techniques.md) of today's fast solvers. Only a small part of it, the kernel, can change clauses or declare a formula unsatisfiable, and every operation of the kernel is proved sound. A mistake in a heuristic can make RattleSAT slower, but never wrong. [docs/how-it-works.md](docs/how-it-works.md) has the details.

Usually, a solver writes a proof of its answer, and a small verified program checks it. That relies on older and better tested tools than Rattle, but every answer has to be checked again. Here, the proof is about the solver itself, as in [versat](https://doi.org/10.1007/978-3-642-27940-9_24), [IsaSAT](https://doi.org/10.1007/978-3-030-20652-9_10) and [CreuSAT](https://github.com/sarsko/CreuSAT).

## Check the proofs yourself

`bazel build //rattlesat` checks all proofs and builds the executable in about 8 minutes, and `python3 bench/verify.py` rechecks every proof from scratch with AnTT's elaborator-free dual-kernel verifier (`antt-core --kernel both`). Before that, you have to build Rattle's compiler once, which takes several hours. [docs/building.md](docs/building.md) has the steps.

---

[Benchmarks and fuzzing](bench/README.md) · [Contributing](CONTRIBUTING.md) · [Credits](NOTICE.md) · [MIT licence](LICENSE)
