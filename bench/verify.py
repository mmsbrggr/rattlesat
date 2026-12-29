#!/usr/bin/env python3
"""Rechecks every RattleSAT proof from scratch with AnTT's elaborator-free core checker (`antt-core`).

    bench/verify.py                  # checks bazel-bin/ outputs with both kernels (`new` and `proved`)
    bench/verify.py --build          # runs `bazel build //rattlesat` first
    bench/verify.py --kernel proved  # checks with only the Aeneas-verified kernel

`antt-core` links no elaborator, cache, or loader. With `--kernel both` (the default), every checked item across the
logic, standard library, RattleSAT crates, and top-level verdict (`Program.theorem`) is rechecked from an empty state
by both the main kernel and the proved kernel.
"""
import argparse, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
STDLIB_CRATES = ("core", "os", "access", "heap", "global", "alloc", "std")
SOLVER_CRATES = ("formula", "kernel", "engine", "solver")
STEP_LIMIT = "400000000000"
MEMORY_LIMIT = "24GiB"
NATIVE_EXTS = "nat,char,string"
ALLOWED_AXIOMS = "Prim.Axiom.lem,Prim.Axiom.ac"


def ordered_caches(bazel_bin):
    """Cache directories in strict dependency order for `antt-core`."""
    bazel_bin = pathlib.Path(bazel_bin)
    rattle_bin = bazel_bin / "external/rattle+"
    inputs = [rattle_bin / "bazel/checked_linux_logic"]
    for crate in STDLIB_CRATES:
        for step in ("contracts", "theorem"):
            inputs.append(rattle_bin / "library" / crate / f"{crate}.{step}.cache")
    for crate in SOLVER_CRATES:
        for step in ("contracts", "theorem", "typing"):
            inputs.append(bazel_bin / crate / f"{crate}.{step}.cache")
    for step in ("theorem", "verdict"):
        inputs.append(bazel_bin / "rattlesat" / f"rattlesat.{step}.cache")
    return inputs


def build_command(antt_core, bazel_bin, kernel="both", jobs=8, show="Program.theorem", hashes=True):
    """Constructs the `antt-core` invocation."""
    cmd = [
        str(antt_core),
        "--kernel", kernel,
        "-j", str(jobs),
        "--step-limit", STEP_LIMIT,
        "--memory-limit", MEMORY_LIMIT,
        "--allow-native-ext", NATIVE_EXTS,
        "--allow-axioms", ALLOWED_AXIOMS,
    ]
    if show:
        cmd.extend(["--show", show])
        if hashes:
            cmd.append("--hashes")
    cmd.extend(str(p) for p in ordered_caches(bazel_bin))
    return cmd


def ensure_antt_core(rattle_root):
    """Returns the path to `antt-core`, building it from `rattle_root/antt` if missing."""
    rattle_root = pathlib.Path(rattle_root).resolve()
    cargo_target = rattle_root / "rattle/build/cargo"
    binary = cargo_target / "release/antt-core"
    if binary.exists():
        return binary
    antt_dir = rattle_root / "antt"
    if not (antt_dir / "Cargo.toml").exists():
        sys.exit(f"missing AnTT sources at {antt_dir}; pass --rattle PATH")
    env = dict(os.environ, CARGO_TARGET_DIR=str(cargo_target))
    subprocess.run(
        ["cargo", "build", "--release", "--locked", "--package", "antt-core"],
        cwd=antt_dir,
        env=env,
        check=True,
    )
    return binary


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kernel", choices=("both", "proved", "new"), default="both",
                        help="which AnTT kernel(s) to check with (default: both)")
    parser.add_argument("--jobs", "-j", type=int, default=min(8, os.cpu_count() or 4),
                        help="checker threads (default: min(8, cores))")
    parser.add_argument("--build", action="store_true", help="run `bazel build //rattlesat` first")
    parser.add_argument("--rattle", type=pathlib.Path, default=ROOT.parent / "rattle",
                        help="path to sibling Rattle repository (default: ../rattle)")
    parser.add_argument("--show", default="Program.theorem",
                        help="top-level theorem name to inspect and require (empty to skip)")
    parser.add_argument("--no-hashes", action="store_true", help="print full shown terms instead of content hashes")
    options = parser.parse_args()

    if options.build:
        subprocess.run(["bazel", "build", "//rattlesat"], cwd=ROOT, check=True)

    bazel_bin = ROOT / "bazel-bin"
    missing = [p for p in ordered_caches(bazel_bin) if not p.exists()]
    if missing:
        sys.exit(f"missing build output {missing[0]}; run `bazel build //rattlesat` (or pass --build)")

    antt_core = ensure_antt_core(options.rattle)
    cmd = build_command(antt_core, bazel_bin, options.kernel, options.jobs, options.show, not options.no_hashes)
    result = subprocess.run(cmd, cwd=ROOT)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
