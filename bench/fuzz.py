#!/usr/bin/env python3
"""Compares RattleSAT with CaDiCaL on random small formulas. It checks each model with check_model, and each
UNSAT by a proof from CaDiCaL that cake_lpr accepts.

    bench/fuzz.py                                # 2000 formulas with the seeds from 0
    bench/fuzz.py --count 500 --seed 10000 --solver PATH
    bench/fuzz.py --threads 6
    bench/fuzz.py --proofs                       # RattleSAT writes proofs, which are checked as well

The solver reads the formula from standard input, or from a file if it writes a proof. drat-trim checks that proof and
adds hints, and cake_lpr checks the result. As a control, drat-trim also gets the proof with clauses that have a
model, and has to refuse it. An "s UNKNOWN" counts as a failure, and so does running out of memory. Failing inputs
are kept in bench/work/fuzz.
"""
import argparse, collections, concurrent.futures, os, pathlib, random, subprocess, sys

import bench

HERE = pathlib.Path(__file__).resolve().parent
WORK = HERE / "work"
CADICAL, CHECKER, FAILED = WORK / "solvers/cadical/build/cadical", WORK / "check_model", WORK / "fuzz"
CAKE, DRAT_TRIM = WORK / "solvers/cake_lpr/cake_lpr", WORK / "solvers/drat-trim/drat-trim"
ANSWERS = {10: "s SATISFIABLE", 20: "s UNSATISFIABLE"}


def clauses_of(rng):
    """A formula of one of a few kinds: random clauses of one or of mixed sizes, circles of implications, circuits,
    gates with equal inputs, groups of similar clauses, symmetric clauses, colourings, parity constraints, or pigeons."""
    kind = rng.choice(["one size", "one size", "mixed", "mixed", "odd", "circles", "circles", "circuit", "circuit", "products", "products",
                       "symmetric", "symmetric", "symmetric", "colours", "parity", "parity", "parity", "pigeons", "wide gates"])
    n = rng.randint(1, 60)
    literal = lambda: rng.choice([-1, 1]) * rng.randint(1, n)
    if kind == "one size":
        size = rng.randint(2, 5)
        ratio = {2: 1.0, 3: 4.26, 4: 9.9, 5: 21.1}[size] * rng.uniform(0.7, 1.3)
        n = min(n, {2: 60, 3: 60, 4: 30, 5: 16}[size])
        return n, [[literal() for _ in range(size)] for _ in range(int(n * ratio))]
    if kind == "mixed":
        return n, [[literal() for _ in range(rng.choice([1, 2, 2, 3, 3, 3, 4, 7]))] for _ in range(rng.randint(0, 4 * n))]
    if kind == "odd":  # Empty clauses, repeated literals, tautologies, unused variables.
        clauses = [[literal() for _ in range(rng.randint(0 if rng.random() < 0.02 else 1, 6))] for _ in range(rng.randint(0, 3 * n))]
        clauses += [c + [rng.choice(c)] + ([-rng.choice(c)] if rng.random() < 0.5 else []) for c in clauses if c and rng.random() < 0.3]
        rng.shuffle(clauses)
        return n + rng.randint(0, 5), clauses
    if kind == "circles":  # Many variables are equal.
        clauses = [[literal(), literal()] for _ in range(int(n * rng.uniform(0.5, 1.15)))]
        for _ in range(rng.randint(0, n // 3)):
            a, b = literal(), literal()
            clauses += [[a, -b], [-a, b]]
        return n, clauses + [[literal() for _ in range(rng.randint(3, 5))] for _ in range(int(n * rng.uniform(0, 2.2)))]
    if kind == "circuit":
        return circuit_of(rng)
    if kind == "products":
        return products_of(rng)
    if kind == "symmetric":
        return symmetric_of(rng)
    if kind == "colours":
        return colours_of(rng)
    if kind == "parity":
        return parity_of(rng)
    if kind == "wide gates":
        return wide_gates_of(rng)
    holes = rng.randint(1, 6)
    pigeons = holes + rng.randint(0, 1)
    at = lambda p, h: p * holes + h + 1
    clauses = [[at(p, h) for h in range(holes)] for p in range(pigeons)]
    clauses += [[-at(p, h), -at(q, h)] for h in range(holes) for p in range(pigeons) for q in range(p)]
    rng.shuffle(clauses)
    return pigeons * holes, clauses


def parity_of(rng):
    """Parity constraints on one to seven variables, often with a common solution. A clause may be missing, or
    replaced by a shorter one. A few other clauses may join."""
    n = rng.randint(3, 40)
    most = rng.choice([3, 3, 4, 5, 7])
    solution = [rng.randint(0, 1) for _ in range(n + 1)]
    has_solution = rng.random() < 0.5
    flaw = rng.choice([0, 0, 0, 0.02, 0.1])
    clauses = []
    for _ in range(int(n * rng.uniform(0.4, 1.2)) + 1):
        chosen = rng.sample(range(1, n + 1), min(n, rng.choice([1, 2, 3, 3, 3, 4, 5, 6, 7]), most))
        odd = sum(solution[x] for x in chosen) % 2 if has_solution else rng.randint(0, 1)
        for values in range(2 ** len(chosen)):
            if values.bit_count() % 2 != odd:
                clause = [-x if values >> i & 1 else x for i, x in enumerate(chosen)]
                if rng.random() < flaw:
                    clause = rng.sample(clause, rng.randint(0, len(clause) - 1))
                if clause:
                    clauses.append(rng.sample(clause, len(clause)))
    for _ in range(rng.choice([0, 0, rng.randint(1, n)])):
        clauses.append([rng.choice([-1, 1]) * rng.randint(1, n) for _ in range(rng.randint(2, 4))])
    rng.shuffle(clauses)
    return n, clauses


def circuit_of(rng):
    """Gates (and, exclusive or, if-then-else) over a few inputs, and some clauses about their outputs."""
    n = rng.randint(3, 14)
    clauses = []
    literal = lambda: rng.choice([-1, 1]) * rng.randint(max(1, n - rng.choice([8, 25, 200])), n)
    for _ in range(rng.randint(5, 70)):
        a, b, c = literal(), literal(), literal()
        if len({abs(a), abs(b), abs(c)}) < 3:
            continue
        n += 1
        kind = rng.choice(["and", "xor", "choice"])
        if kind == "and":
            inputs = [a, b, c][: rng.randint(1, 3)]
            clauses += [[-n, x] for x in inputs] + [[n] + [-x for x in inputs]]
        elif kind == "xor":
            clauses += [[-n, a, b], [-n, -a, -b], [n, -a, b], [n, a, -b]]
        else:
            clauses += [[-n, -a, b], [-n, a, c], [n, -a, -b], [n, a, -c]]
    if rng.random() < 0.5:  # A twin with the same first inputs, and maybe one other sign. Some outputs differ.
        shift = {x: x if x <= rng.randint(2, 14) else x + n for x in range(1, n + 1)}
        twin = [[shift[abs(x)] * (1 if x > 0 else -1) for x in c] for c in clauses]
        if twin and rng.random() < 0.5:
            c = rng.choice(twin)
            c[0] = -c[0]
        clauses += twin
        a, b = n, shift[n]
        n = 2 * n + 1
        clauses += [[-n, a, b], [-n, -a, -b], [n, -a, b], [n, a, -b], [n]]
    else:
        clauses += [[literal() for _ in range(rng.randint(1, 3))] for _ in range(rng.randint(1, 8))]
    names = rng.sample(range(1, n + 1), n)
    clauses = [[names[abs(x) - 1] * (1 if x > 0 else -1) for x in c] for c in clauses]
    rng.shuffle(clauses)
    return n, clauses


def products_of(rng):
    """Groups of clauses, one for each pair of a literal and a rest, and groups of which at most one may be true.
    New variables can stand for several of these literals. A few clauses may be missing."""
    n = rng.randint(6, 40)
    literal = lambda: rng.choice([-1, 1]) * rng.randint(1, n)
    clauses = []
    for _ in range(rng.randint(1, 4)):
        if rng.random() < 0.5:
            literals = [literal() for _ in range(rng.randint(2, 8))]
            rests = [[literal() for _ in range(rng.choice([1, 1, 2, 3]))] for _ in range(rng.randint(2, 8))]
            group = [[x] + rest for x in literals for rest in rests]
        else:
            literals = [x * rng.choice([-1, -1, 1]) for x in rng.sample(range(1, n + 1), rng.randint(4, min(n, 14)))]
            group = [[a, b] for i, a in enumerate(literals) for b in literals[:i]]
            clauses.append([-x for x in literals])
        clauses += [rng.sample(c, len(c)) for c in group if rng.random() < rng.choice([0.9, 1])]
    clauses += [[literal() for _ in range(rng.randint(2, 4))] for _ in range(int(n * rng.uniform(0.5, 3)))]
    rng.shuffle(clauses)
    return n, clauses


def symmetric_of(rng):
    """Random clauses with all their images under one to three symmetries. A few clauses may be missing."""
    n = rng.randint(4, 40)
    symmetries = []
    for _ in range(rng.randint(1, 3)):  # Each turns some groups of variables in circles, and may flip signs.
        length = rng.choice([1, 2, 2, 2, 3, 4])
        chosen = rng.sample(range(1, n + 1), length * rng.randint(1, min(8, n // length)))
        image = {x: x for x in range(1, n + 1)}
        for i in range(0, len(chosen), length):
            for a, b in zip(chosen[i : i + length], chosen[i + 1 : i + length] + [chosen[i]]):
                image[a] = b * rng.choice([1, 1, -1])
        symmetries.append(image)
    clauses, most = {}, rng.randint(10, 400)  # In order, so that a seed always gives the same formula.
    for _ in range(int(n * rng.uniform(0.3, 2.5))):
        new = [tuple(sorted(rng.choice([-1, 1]) * x for x in rng.sample(range(1, n + 1), rng.choice([1, 2, 2, 3, 3, 3, 4]))))]
        while new and len(clauses) < most:
            clause = new.pop()
            if clause not in clauses:
                clauses[clause] = True
                new += [tuple(sorted(g[abs(x)] * (1 if x > 0 else -1) for x in clause)) for g in symmetries]
    clauses = [list(c) for c in clauses if rng.random() < 0.999]
    rng.shuffle(clauses)
    return n, clauses


def colours_of(rng):
    """The vertices of a graph with symmetries get colours. Variables may be flipped."""
    vertices, colours = rng.randint(3, 12), rng.randint(2, 4)
    if rng.random() < 0.5:  # A circle with chords.
        steps = rng.sample(range(1, vertices), rng.randint(1, min(3, vertices - 1)))
        edges = {tuple(sorted((v, (v + d) % vertices))) for v in range(vertices) for d in steps}
    else:  # Groups, with all edges between some of them.
        group = [rng.randint(0, 3) for _ in range(vertices)]
        joined = {(a, b) for a in range(4) for b in range(a + 1) if rng.random() < 0.6}
        edges = {(v, w) for v in range(vertices) for w in range(v + 1, vertices) if (max(group[v], group[w]), min(group[v], group[w])) in joined}
    sign = [rng.choice([1, 1, 1, -1]) for _ in range(vertices * colours)]
    at = lambda v, c: (v * colours + c + 1) * sign[v * colours + c]
    clauses = [[at(v, c) for c in range(colours)] for v in range(vertices)]
    clauses += [[-at(v, c), -at(w, c)] for v, w in sorted(edges) for c in range(colours)]
    if rng.random() < 0.5:
        clauses += [[-at(v, c), -at(v, d)] for v in range(vertices) for c in range(colours) for d in range(c)]
    rng.shuffle(clauses)
    return vertices * colours, clauses


def lines_of(n, clauses):
    return [f"p cnf {n} {len(clauses)}"] + [" ".join(map(str, c + [0])) for c in clauses]


def wide_gates_of(rng):
    """And gates with many inputs. Each gate has one input of each of some pairs, and the two of a pair are equal, so a
    solver that merges equal literals changes the gates again and again. A few clauses are about the outputs."""
    pairs = rng.randint(2, 80)
    clauses, last = [], pairs + 1

    def gate(inputs):
        nonlocal last
        last += 1
        clauses.append([last] + [-x for x in inputs])
        clauses.extend([-last, x] for x in inputs)
        return last

    inputs = [(gate([x, x + 1]), gate([x, x + 1])) for x in range(1, pairs + 1)]
    outputs = [gate([rng.choice(pair) for pair in inputs if rng.random() < 0.98]) for _ in range(rng.randint(2, 5))]
    literal = lambda: rng.choice([-1, 1]) * rng.choice(outputs + [rng.randint(1, last)])
    clauses += [[literal() for _ in range(rng.randint(2, 3))] for _ in range(rng.randint(1, 8))]
    if rng.random() < 0.5:
        rng.shuffle(clauses)
    return last, clauses


def text_of(rng, n, clauses):
    """The formula as text, sometimes with odd but valid spacing and comments. Only the tested solver gets it."""
    lines = lines_of(n, clauses)
    if rng.random() < 0.3:
        lines = [x for line in lines for x in ([f"c {rng.randint(-9, 9)} 0"] if rng.random() < 0.2 else []) + [line]]
        lines = [line if line[0] in "cp" else line.replace(" ", rng.choice([" ", "  ", "\t", "\n"])) for line in lines]
    return "\n".join(lines) + (rng.choice(["\n", "", "\r\n"]) if clauses else "\n")


def is_accepted(checker, cnf, proof, *options):
    return b"s VERIFIED" in subprocess.run([checker, cnf, proof, *options], capture_output=True).stdout


def problem_of(rng, n, clauses, cnf, proof, hints, part):
    """What is wrong with a proof that these clauses have no model, if anything is."""
    if not is_accepted(DRAT_TRIM, cnf, proof, "-L", hints):
        return "drat-trim refuses the proof"
    if not is_accepted(CAKE, cnf, hints):
        return "cake_lpr refuses the proof with drat-trim's hints"
    model = [rng.random() < 0.5 for _ in range(n + 1)]
    part.write_text("\n".join(lines_of(n, [c for c in clauses if any(model[abs(x)] == (x > 0) for x in c)])) + "\n")
    if is_accepted(DRAT_TRIM, part, proof):
        return "drat-trim accepts the proof for clauses that have a model"
    return None


def one(solver, seed, threads, proofs, timeout, memory_gb):
    rng = random.Random(seed)
    formula = clauses_of(rng)
    text = text_of(rng, *formula)
    FAILED.mkdir(parents=True, exist_ok=True)
    name = f"{seed}-{os.getpid()}"  # several fuzzers may run at once
    files = cnf, given, out, lrat, proof, part = [FAILED / f"{name}.{end}" for end in ("cnf", "given", "out", "lrat", "proof", "part")]
    # Only the tested solver gets clauses with a literal twice. drat-trim's hints for them don't suit cake_lpr.
    once = formula[0], [list(dict.fromkeys(c)) for c in formula[1]]
    cnf.write_text("\n".join(lines_of(*once)) + "\n")
    given.write_text(text)
    want = subprocess.run([CADICAL, "-q", "-n", "--lrat", "--no-binary", cnf, lrat], capture_output=True).returncode
    if want == 20 and not is_accepted(CAKE, cnf, lrat):
        return seed, "cake_lpr refuses CaDiCaL's proof", want
    command = ["prlimit", f"--as={int(memory_gb * 2**30)}", solver] + ([f"--threads={threads}"] if threads else [])
    try:
        got = subprocess.run(command + ([given, proof] if proofs else []), input=text.encode(), capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return seed, "timeout", want
    out.write_bytes(got.stdout)
    lines = got.stdout.decode(errors="replace").splitlines()
    problem = None
    if got.returncode != want:
        problem = f"exit status {got.returncode}, not {want}"
    elif lines[:1] != [ANSWERS[want]]:
        problem = f"first line {lines[:1]}"
    elif want == 10 and subprocess.run([CHECKER, cnf, out], capture_output=True).returncode:
        problem = "the model is wrong"
    elif want == 20 and len(lines) != 1:
        problem = "text after the answer"
    elif want == 20 and proofs:
        problem = problem_of(rng, *once, cnf, proof, lrat, part)
    if problem is None:
        for path in files:
            path.unlink(missing_ok=True)
    return seed, problem, want


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--solver", type=pathlib.Path, default=HERE.parent / "bazel-bin/rattlesat/rattlesat")
    parser.add_argument("--count", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--threads", type=int)
    parser.add_argument("--proofs", action="store_true", help="let the solver write proofs, and check them")
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("--memory", type=float, default=2, help="GiB for each run of the solver")
    parser.add_argument("--jobs", type=int, default=4)
    options = parser.parse_args()
    bench.need("bazel build //rattlesat", options.solver)
    bench.need("bench/bench.py setup", CADICAL, CAKE, CHECKER, DRAT_TRIM)
    run = lambda seed: one(options.solver, seed, options.threads, options.proofs, options.timeout, options.memory)
    counts = collections.Counter()
    with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
        for seed, problem, want in pool.map(run, range(options.seed, options.seed + options.count)):
            counts["failed" if problem else ANSWERS.get(want, want)] += 1
            if problem:
                print(f"seed {seed}: {problem}", flush=True)
    print(dict(counts))
    sys.exit(1 if counts["failed"] else 0)


if __name__ == "__main__":
    main()
