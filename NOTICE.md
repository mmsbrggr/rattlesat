# Credits and code from others

RattleSAT is under the MIT licence, in `LICENSE`.

## Code

- The program around the solver, in `rattlesat/`, is based on Rattle's example [`cat`](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/programs/cat) and changed. Copyright 2026 Anthropic PBC, under the Apache License 2.0, in `LICENSES/Apache-2.0.txt`.
- `bench/patches/minisat-gcc.patch` changes one line of MiniSat, which is under the MIT licence.

An executable that you build also contains Rattle's standard library and runtime. Rattle's own `NOTICE` files have the terms for those.

## Ideas

RattleSAT is written from scratch, but it uses many heuristics and techniques of these solvers. All four are under the MIT licence, whose text is the same as in `LICENSE`:

- [Kissat](https://github.com/arminbiere/kissat)
  - Copyright (c) 2021-2026 Armin Biere, University of Freiburg, Germany
  - Copyright (c) 2025-2026 Mathias Fleury, University of Freiburg, Germany
  - Copyright (c) 2025-2026 Florian Pollitt, University of Freiburg, Germany
  - Copyright (c) 2019-2021 Armin Biere, Johannes Kepler University Linz, Austria
- [CaDiCaL](https://github.com/arminbiere/cadical)
  - Copyright (c) 2016-2021 Armin Biere, Johannes Kepler University Linz, Austria
  - Copyright (c) 2020-2021 Mathias Fleury, Johannes Kepler University Linz, Austria
  - Copyright (c) 2020-2021 Nils Froleyks, Johannes Kepler University Linz, Austria
  - Copyright (c) 2022-2026 Katalin Fazekas, Vienna University of Technology, Austria
  - Copyright (c) 2021-2026 Armin Biere, University of Freiburg, Germany
  - Copyright (c) 2021-2026 Mathias Fleury, University of Freiburg, Germany
  - Copyright (c) 2023-2026 Florian Pollitt, University of Freiburg, Germany
  - Copyright (c) 2024-2026 Tobias Faller, University of Freiburg, Germany
  - Copyright (c) 2026-2026 Emil Landbeck, University of Freiburg, Germany
- [MiniSat](https://github.com/niklasso/minisat)
  - Copyright (c) 2003-2006, Niklas Een, Niklas Sorensson
  - Copyright (c) 2007-2010  Niklas Sorensson
- [Satsuma](https://github.com/markusa4/satsuma)
  - Copyright (c) 2026 Markus Anders

[docs/techniques.md](docs/techniques.md) lists every technique with the paper or solver that it comes from.
