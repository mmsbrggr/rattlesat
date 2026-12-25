# Contributing

[README.md](README.md#building-from-source) explains how to build RattleSAT, and [docs/how-it-works.md](docs/how-it-works.md) how the code is organised. The programs are written in Rattle and the proofs in AnTT. Their guides are in Rattle's repository, which the build needs next to this one: `../rattle/rattle/docs/GUIDE.md` and `../rattle/antt/docs/primer.md`. [CLAUDE.md](CLAUDE.md) has the project's rules.

## Proofs

```sh
bazel run //solver:solver.dev   # checks one folder's proofs and prints the open goals
bazel build //rattlesat         # checks everything
```

For `solver`, the first run of `.dev` takes a few minutes and prints nothing until it is done. Later runs only check what changed. It is meant for development and gives no guarantee. Only the build of `//rattlesat` does.

## Tests

Part of Rattle has to be trusted, as [docs/proof.md](docs/proof.md) explains, so the finished program is tested, too. There are no Bazel tests.

```sh
bench/bench.py check     # small instances with known answers
bench/bench.py setup     # once, builds the programs that fuzz.py needs
bench/fuzz.py            # random formulas, compared with CaDiCaL
bench/fuzz.py --proofs   # the same, and checks the proofs that RattleSAT writes
```

[bench/README.md](bench/README.md) describes these scripts, and how to see whether a change makes RattleSAT faster.

## Profile

The compiler optimizes with a profile, `rattlesat/profile.txt`, which `bench/profile.sh` measures. An outdated profile makes the program a little slower, but it can't make it wrong.
