# Building from source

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

The executable is `bazel-bin/rattlesat/rattlesat`. To recheck every proof from scratch with AnTT's elaborator-free core checker (both the main kernel and the proved kernel), run:

```sh
python3 bench/verify.py
```

To compare the executable with one from a release, build the release's tag: its notes have the checksum of the executable.
