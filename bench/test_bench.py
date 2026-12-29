#!/usr/bin/env python3
"""Tests of the harness itself, with small fake solvers. Run: python3 bench/test_bench.py"""
import csv, pathlib, random, subprocess, tempfile, unittest

import bench
import compare
import fuzz
import verify

LIAR_SAT = "#!/bin/sh\necho 's SATISFIABLE'\necho 'v -1 -2 0'\nexit 10\n"
LIAR_UNSAT = "#!/bin/sh\necho 's UNSATISFIABLE'\nexit 20\n"
HONEST = "#!/bin/sh\necho 's SATISFIABLE'\necho 'v 1 -2 0'\necho 'c propagations:   1234   5 per second'\nexit 10\n"
BROKEN = "#!/bin/sh\nexit 3\n"
ENDLESS = "#!/bin/sh\nwhile :; do :; done\n"


class Harness(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = pathlib.Path(folder.name)
        bench.WORK, bench.LOGS, bench.CNF = self.dir, self.dir / "logs", self.dir
        subprocess.run(["cc", "-O1", "-o", self.dir / "check_model", bench.HERE / "check_model.c"], check=True)
        (self.dir / "x.cnf").write_text("c a comment\np cnf 2 2\n1 2 0\n1 -2 0\n")
        self.row = {"set": "smoke", "name": "x", "source": "x", "result": "sat"}

    def answer(self, script, result="sat", timeout=5, threads=1):
        path = self.dir / "solver"
        path.write_text(script)
        path.chmod(0o755)
        bench.CONFIG["solvers"]["fake"] = {"command": f"{path} {{cnf}}", "stop": "TERM", "model": "{out}",
                                           "threads": threads}
        return bench.run_one("fake", dict(self.row, result=result), 1, timeout, 1)

    def test_a_check_says_whether_all_answers_are_right(self):
        self.answer(HONEST)
        self.assertTrue(bench.check([self.row], ["fake"], 5, 1, 1))
        self.answer(LIAR_UNSAT)
        self.assertFalse(bench.check([self.row], ["fake"], 5, 1, 1))

    def test_a_file_has_only_runs_of_one_program(self):
        self.answer(HONEST)
        out = self.dir / "runs.csv"
        for _ in range(2):
            bench.run([self.row], ["fake"], out, 5, 1, 1)
        self.assertEqual(len(out.read_text().splitlines()), 2)
        self.answer(HONEST + "\n")
        with self.assertRaises(SystemExit):
            bench.run([self.row], ["fake"], out, 5, 1, 1)

    def test_a_true_model_counts(self):
        result = self.answer(HONEST)
        self.assertEqual((result["status"], result["propagations"]), ("sat", 1234))

    def test_a_false_model_is_wrong(self):
        self.assertEqual(self.answer(LIAR_SAT)["status"], "wrong")
        self.assertEqual(self.answer(LIAR_SAT, result="unknown")["status"], "wrong")

    def test_a_false_refutation_is_wrong(self):
        self.assertEqual(self.answer(LIAR_UNSAT)["status"], "wrong")

    def test_a_crash_is_an_error(self):
        self.assertEqual(self.answer(BROKEN)["status"], "error")

    def test_an_endless_run_is_stopped(self):
        result = self.answer(ENDLESS, timeout=1)
        self.assertEqual(result["status"], "timeout")
        self.assertLess(float(result["cpu_s"]), 2)

    def test_memory_is_the_solvers_own(self):
        ballast = b"x" * (400 << 20)  # The harness reads whole instances, and its peak must not show up in the results.
        del ballast
        self.assertLess(self.answer(HONEST)["mem_mb"], 200)

    def test_other_load_is_recorded(self):
        others = [subprocess.Popen(["sh", "-c", "while :; do :; done"]) for _ in range(2)]
        try:
            result = self.answer(ENDLESS, timeout=2)
        finally:
            for other in others:
                other.kill()
                other.wait()
        self.assertGreater(float(result["other_cpu"]), 1.5)

    def test_par2_counts_a_timeout_twice(self):
        rows = [dict(r, solver="kissat") for r in (
            {"status": "sat", "cpu_s": "10"}, {"status": "timeout", "cpu_s": "100"}, {"status": "wrong", "cpu_s": "1"})]
        self.assertAlmostEqual(bench.par2(rows, 100), (10 + 200 + 200) / 3)

    def test_par2_counts_wall_time_for_threads(self):
        row = {"status": "sat", "cpu_s": "50", "wall_s": "10"}
        self.assertEqual(bench.par2([dict(row, solver="rattlesat-6")], 100), 10)
        self.assertEqual(bench.par2([dict(row, solver="rattlesat")], 100), 50)

    def test_threads_are_stopped_by_wall_time(self):
        result = self.answer("#!/bin/sh\nexec sleep 10\n", timeout=1, threads=2)
        self.assertEqual(result["status"], "timeout")
        self.assertLess(float(result["wall_s"]), 2)

    def test_threads_may_use_more_cpu_time_than_the_limit(self):
        loop = "timeout 1.5 sh -c 'while :; do :; done'"
        result = self.answer(HONEST.replace("\n", f"\n{loop} &\n{loop}\nwait\n", 1), timeout=2, threads=2)
        self.assertEqual(result["status"], "sat")
        if float(result["cpu_s"]) <= 2:
            self.skipTest("the machine is too busy to use more")

    def checked(self, checker):
        proof = self.dir / "checker"
        proof.write_text(checker)
        proof.chmod(0o755)
        path = self.dir / "solver"
        path.write_text(LIAR_UNSAT.replace("exit", 'echo "a proof" > "$2.lrat"\nexit'))
        path.chmod(0o755)
        bench.CONFIG["solvers"]["fake"] = {"command": f"{path} {{cnf}} {{out}}", "stop": "TERM", "model": "{out}",
                                           "check": f"{proof} {{cnf}} {{out}}.lrat"}
        self.addCleanup(bench.CONFIG["solvers"].pop, "fake")
        return bench.run_one("fake", dict(self.row, result="unsat"), 1, 5, 1)

    def test_a_checked_proof_counts(self):
        result = self.checked("#!/bin/sh\ngrep -q 'a proof' $2 && echo 's VERIFIED UNSAT'\n")
        self.assertEqual(result["status"], "unsat")
        self.assertNotEqual(result["check_s"], "")
        self.assertEqual(list(bench.LOGS.glob("*.lrat")), [])

    def test_a_refused_proof_does_not_count(self):
        self.assertEqual(self.checked("#!/bin/sh\necho 's NOT VERIFIED'\n")["status"], "unchecked")

    def test_checking_takes_time(self):
        row = {"solver": "x", "status": "unsat", "cpu_s": "80", "check_s": "30"}
        self.assertEqual(bench.with_checking(row, 100)["status"], "timeout")
        self.assertEqual(bench.with_checking(row, 120)["status"], "unsat")
        self.assertEqual(bench.with_checking(dict(row, status="sat", check_s=""), 100)["status"], "sat")

    def test_only_what_is_needed_is_built(self):
        self.assertEqual(bench.sources_of(["kissat"]), ["kissat"])
        self.assertEqual(bench.sources_of(["cadical-lrat"]), ["cadical", "cake_lpr"])

    @unittest.skipUnless(fuzz.DRAT_TRIM.exists() and fuzz.CAKE.exists() and fuzz.CADICAL.exists(), "bench.py setup hasn't run")
    def test_a_damaged_proof_is_refused(self):
        cnf, proof = self.dir / "all.cnf", self.dir / "all.proof"
        clauses = [[a * x, b * y] for x, y in ((1, 2), (2, 3)) for a in (1, -1) for b in (1, -1)]
        cnf.write_text("\n".join(fuzz.lines_of(3, clauses)) + "\n")
        subprocess.run([fuzz.CADICAL, "-q", "--no-binary", cnf, proof], stdout=subprocess.DEVNULL)
        check = lambda: fuzz.problem_of(random.Random(0), 3, clauses, cnf, proof, self.dir / "hints", self.dir / "part")
        self.assertIsNone(check())
        proof.write_text("0\n")  # Only the empty clause is left.
        self.assertEqual(check(), "drat-trim refuses the proof")

    def test_a_copy_is_the_same_formula(self):
        rng = random.Random(1)
        clauses = [[rng.choice((1, -1)) * x for x in rng.sample(range(1, 7), 3)] for _ in range(15)]
        text = "c a comment\n" + "\n".join(fuzz.lines_of(6, clauses)) + "\n"

        def models(text):
            clauses = [list(map(int, line.split()[:-1])) for line in text.splitlines() if line[0] not in "cp"]
            return sum(all(any((bits >> abs(x) - 1 & 1) == (x > 0) for x in c) for c in clauses) for bits in range(64))
        copy = compare.renumbered(text, 1)
        self.assertNotEqual(copy, text)
        self.assertEqual(copy, compare.renumbered(text, 1))
        self.assertEqual(models(copy), models(text))
        split = compare.renumbered("p cnf 2 2\n1\n2 0 -1 0\n", 1)
        self.assertEqual(models(split), models("p cnf 2 2\n1 2 0\n-1 0\n"))

    def test_versions_are_compared(self):
        paths = []
        for name, script in {"fast": "echo 'c work 30000000' >&2; exit 10", "slow": '[ "$2" -ge 200 ] && exit 10; exit 0',
                             "liar": "exit 20", "broken": "exit 3"}.items():
            paths.append(self.dir / name)
            paths[-1].write_text(f"#!/bin/sh\n{script}\n")
            paths[-1].chmod(0o755)
        results = compare.compared(paths, self.row, 1, 600, None)
        self.assertEqual([(status, needed) for status, needed, _ in results], [("sat", 30), ("-", 120), ("WRONG", 120), ("exit 3", 120)])
        self.assertTrue(compare.summary(results[:1] * 3, results[1:2] * 3).startswith("+0 -3, 3.90 times (3.90 to 3.90) on 3"))

    def test_threaded_compare_uses_wall_time_and_repeats(self):
        fast = self.dir / "tfast"
        fast.write_text('#!/bin/sh\n[ "$3" = "4" ] || exit 3\nexit 10\n')
        fast.chmod(0o755)
        slow = self.dir / "tslow"
        slow.write_text('#!/bin/sh\nsleep 5\nexit 10\n')
        slow.chmod(0o755)
        results = compare.compared([fast, slow], self.row, 0, None, 1, threads=4, repeats=3)
        self.assertEqual(results[0][0], "sat")
        self.assertLess(results[0][1], 1.0)
        self.assertEqual(results[1][:2], ("-", 1))

    def test_verify_orders_caches_and_flags(self):
        caches = verify.ordered_caches(self.dir)
        self.assertEqual(caches[0], self.dir / "external/rattle+/bazel/checked_linux_logic")
        self.assertEqual(caches[-1], self.dir / "rattlesat/rattlesat.verdict.cache")
        names = [p.name for p in caches]
        self.assertLess(names.index("core.contracts.cache"), names.index("std.theorem.cache"))
        self.assertLess(names.index("kernel.theorem.cache"), names.index("engine.contracts.cache"))
        self.assertLess(names.index("solver.typing.cache"), names.index("rattlesat.verdict.cache"))
        cmd = verify.build_command(self.dir / "antt-core", self.dir, kernel="both", jobs=4)
        self.assertIn("--kernel", cmd)
        self.assertIn("both", cmd)
        self.assertIn("Program.theorem", cmd)
        self.assertIn("--hashes", cmd)

    def test_the_checksum_is_enforced(self):
        with self.assertRaises(SystemExit):
            bench.fetch([dict(self.row, sha256="0" * 64)])

    def test_the_model_checker(self):
        def check(cnf, model):
            (self.dir / "c").write_text(cnf)
            (self.dir / "m").write_text(model)
            return subprocess.run([self.dir / "check_model", self.dir / "c", self.dir / "m"], capture_output=True).returncode
        self.assertEqual(check("p cnf 0 0\n", "v 0\n"), 0)
        self.assertEqual(check("p cnf 1 1\n0\n", "v 1 0\n"), 1)                 # an empty clause
        self.assertEqual(check("p cnf 2 1\n1\n2 0\n", "SAT\n-1 2 0\n"), 0)      # MiniSat's format
        self.assertEqual(check("p cnf 2 1\n1 2 0\n", "v 0\n"), 1)               # nothing assigned
        self.assertEqual(check("p cnf 1 2\n1 0\n-1 0\n", "v 1 -1 0\n"), 1)      # both values
        self.assertEqual(check("p cnf 1 2\n1 0\n", "v 1 0\n"), 2)               # a missing clause


if __name__ == "__main__":
    unittest.main()
