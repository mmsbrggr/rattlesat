# What is proved, and what you have to trust

## The theorem

These are the answers that RattleSAT may give for a formula, from [`rattlesat/specs/Lib.antt`](../rattlesat/specs/Lib.antt). The first number is the exit status.

```agda
data Answers (formula : Formula) : (status : ℕ) (text : List ℕ) → Type 0 where
  satisfiable : (values : List Bool)
      → length values ≡ formula.variables
      → satisfies (given_by values) formula.clauses ≡ true
      → Answers formula 10 (model_text values)
  unsatisfiable : Unsatisfiable formula.clauses → Answers formula 20 unsatisfiable_line
  unknown : Answers formula 0 unknown_line
```

The contract of `main` follows the program's system calls in their order. The program opens the files that the command line asks for, reads the formula to its end, writes the proof if one was asked for, and only then prints one of these texts. If it exits with status 1, a system call failed or it gave up. It gives up if the command line makes no sense, a file can't be opened, or the input is refused. Input is refused if it isn't in the DIMACS format, has more than 2^30 variables, or has at least 2^32 clauses. The contract also holds at every moment while the program runs, so whatever it has printed so far is the start of a right answer.

If a proof was asked for and the program has printed even one byte of `s UNSATISFIABLE`, then the bytes that it has written to the proof file are a whole proof for the formula that it read. [`formula/specs/Proof.antt`](../formula/specs/Proof.antt) says what a proof is: lines in the binary DRAT format, up to the empty clause. Each added clause either follows from the ones before it by reverse unit propagation, or it is redundant because of its first literal (RAT): resolving it on that literal with any clause that was ever there gives one that is always true or follows. The second kind is needed to define new variables. In [`formula/proofs/Refutation.antt`](../formula/proofs/Refutation.antt), it is proved that a formula with such a proof has no model.

By itself, this would allow a program that always prints `s UNKNOWN`. The contract of `solve` in [`solver/src/lib.rt`](../solver/src/lib.rt) rules that out:

```agda
elim result [
  | Satisfiable values ↦ (length values ≡ variables) × (satisfies (given_by values) clauses ≡ true)
  | Unsatisfiable ↦ HasNoModel clauses
  | Full full ↦ 2 ^ 31 ≤ length full.memory + 2 + length full.clause
]
```

If `solve` gives up, it returns its clause memory and the clause that didn't fit, and together they need all 2^31 words, which is 8 GB. If the formula alone needs that much, the clause is an empty one. It is also proved that `solve` terminates. Both facts hold for any number of threads and however they are scheduled.

If the only argument is `-h`, `--help` or `--version`, the program only prints the help or the version, with status 0, and doesn't open or read anything. The lines of an answer start with `s` or `v` and a space, and it is proved that these two texts have no such line.

The program also has no undefined behaviour and never panics. The proofs use no axioms, and there is no foreign code and no part that is left unproved.

## Checking the statement yourself

You don't have to read the code or the proofs to know what was proved, but you do have to read the specification. It is about 650 lines long:

- [`formula/specs/Lib.antt`](../formula/specs/Lib.antt) defines formulas and when an assignment satisfies them.
- [`formula/specs/Dimacs.antt`](../formula/specs/Dimacs.antt) and [`Text.antt`](../formula/specs/Text.antt) define which formula a file describes.
- [`formula/specs/Proof.antt`](../formula/specs/Proof.antt) defines when the bytes of a file are a proof for a formula.
- [`rattlesat/specs/Lib.antt`](../rattlesat/specs/Lib.antt) defines what the program may open, read, write and print.
- [`rattlesat/specs/Arguments.antt`](../rattlesat/specs/Arguments.antt) defines what the command line asks for, and has the help text.

The theorem doesn't depend on the other files in `formula/specs/`. They describe how the program reads and stores a formula, and name the lemmas that other folders may use.

## What is not proved

Termination is proved for `solve`, not for the whole program. The operating system can block a read or a write forever, so Rattle can't prove that a program with input and output ends. The contract of `main` also doesn't say that `s UNKNOWN` means a full memory. That is only in the contract of `solve`.

The claim about files is about the calls that the program makes. It doesn't say what the file system does with the bytes, or what other programs do to the files in the meantime. The claim that a proof is right is about the definition in `Proof.antt`. That checkers like drat-trim accept the same files was only tested.

The proof assumes that the machine doesn't run out of memory or stack. If it does, the program aborts without an answer. How much memory the program needs isn't proved, but some parts have proved bounds. A kernel's clause memory never has more than 2^31 words, and the lists of gates in the congruence closure never have more entries than the gates have inputs. Fixed limits hold for the rows of parity constraints, the symmetries and their orbits, the clauses that match while a variable is added, each batch of clauses that threads exchange, and a word in the header of the file. For termination with several threads, it also assumes that no thread is starved.

Nothing is proved about speed. Some loops in the heuristics have a counter that stops them after 2^64 steps, which makes their termination easy to prove. If that ever happened, the solver would carry on and still give a right answer.

## What you have to trust

Every proof is checked by the kernel of AnTT, the proof checker that comes with Rattle. This is the same approach as in Lean or Rocq, but AnTT is much younger. According to its documentation, the kernel was written by AI agents and no person has read it line by line. It has accepted false proofs in the past. According to [its record](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/soundness-record.md), the known bugs of this kind that are still open need an axiom, or files that are left from another build or changed during the check. RattleSAT uses no axioms, and Rattle's authors know of no such case in a build with Bazel.

AnTT also ships an elaborator-free core checker (`antt-core`) containing a second, Aeneas-verified kernel (`--kernel proved`). After `bazel build //rattlesat`, running [`bench/verify.py`](../bench/verify.py) rechecks every item across the logic, standard library, RattleSAT crates, and top-level `Program.theorem` from scratch with both kernels (`--kernel both`), confirming `axioms: none`.

Rattle's front end translates the source code into the form that the proofs are about. It has known bugs, and some of them could make it compile something other than what the source says. The proofs would then be about that other program, so it would still have to meet the contract of `main`, which describes everything that the program prints and writes. What has to be trusted is that the front end reads the contract correctly.

The last step connects the proofs to a real computer. Rattle has models of x86-64 and of the Linux system calls, and these models are tested against the real thing but not proved.

You also have to trust the definitions that the proofs build on, such as the meaning of Rattle's intermediate language and the contracts of its standard library. The same goes for the tools that make the executable: the part of `rattle` that calls the proof checker and writes the file, the way in which `rattle` itself was built, and Bazel.

Rattle's [threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) describes all of this in detail.

## Testing

Because of these gaps, the finished executable is tested as well. `bench/fuzz.py` runs it on random formulas and compares the answers with CaDiCaL's. Each assignment is checked against the formula. For each unsatisfiable formula, CaDiCaL writes a proof, which is then checked by [cake_lpr](https://github.com/tanyongkiam/cake_lpr), a checker that was verified with other tools. With `--proofs`, RattleSAT writes one too. [drat-trim](https://github.com/marijnheule/drat-trim) checks it and adds hints, and `cake_lpr` checks the result. [dsr-trim](https://github.com/ccodel/dsr-trim) with the verified checker `cake_lsr` has also accepted proofs of RattleSAT, for random formulas and for several competition instances.

To test the proofs themselves, 89 bugs were planted in the source on purpose, one at a time. The proofs failed for all of them, although for some only because a name in the proof no longer matched. Another 48 were planted in the code for proof files. One of them got through: a file then no longer begins by adding a clause again, which only matters because dsr-trim guesses the format from the first bytes. The definition of a proof doesn't ask for it.
