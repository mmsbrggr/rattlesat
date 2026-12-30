# Techniques and where they come from

These are the techniques that RattleSAT uses, the files that implement them, and the papers or solvers that describe them. The code was written for RattleSAT, and [NOTICE.md](../NOTICE.md) has the credits.

## Search

| Technique | File | Source |
|---|---|---|
| Clause learning, first unique implication point | [`analyze.rt`](../engine/src/analyze.rt) | [Marques-Silva and Sakallah 1999](https://doi.org/10.1109/12.769433) (GRASP) |
| Two watched literals | [`propagate.rt`](../engine/src/propagate.rt) | [Moskewicz et al. 2001](https://doi.org/10.1109/DAC.2001.935565) (Chaff) |
| Resuming the search for a new watch | [`watch.rt`](../kernel/src/watch.rt) | [Gent 2013](https://doi.org/10.1613/jair.4016) |
| Blocking literals | [`propagate.rt`](../engine/src/propagate.rt) | [MiniSat](https://github.com/niklasso/minisat) |
| Reasons with two literals kept in the trail | [`trail.rt`](../engine/src/trail.rt) | [Kissat](https://github.com/arminbiere/kissat) |
| Variable scores (VSIDS) | [`heap.rt`](../engine/src/heap.rt) | [Moskewicz et al. 2001](https://doi.org/10.1109/DAC.2001.935565), [Eén and Sörensson 2003](https://doi.org/10.1007/978-3-540-24605-3_37) (MiniSat) |
| Variable queue (VMTF) | [`queue.rt`](../engine/src/queue.rt) | [Ryan 2004](https://summit.sfu.ca/item/2725) (Siege), [Biere and Fröhlich 2015](https://doi.org/10.1007/978-3-319-24318-4_29) |
| Clause minimisation | [`analyze.rt`](../engine/src/analyze.rt) | [Sörensson and Biere 2009](https://doi.org/10.1007/978-3-642-02777-2_23), [Van Gelder 2009](https://doi.org/10.1007/978-3-642-02777-2_15), [CaDiCaL](https://github.com/arminbiere/cadical) |
| Clause shrinking | [`analyze.rt`](../engine/src/analyze.rt) | [Fleury and Biere 2021](https://doi.org/10.1007/978-3-030-80223-3_12) |
| Rating learned clauses by glue | [`notes.rt`](../engine/src/notes.rt) | [Audemard and Simon 2009](https://www.ijcai.org/proceedings/2009/74) (Glucose) |
| Phase saving | [`phases.rt`](../engine/src/phases.rt) | [Pipatsrisawat and Darwiche 2007](https://doi.org/10.1007/978-3-540-72788-0_28) |
| Target phases and rephasing | [`phases.rt`](../engine/src/phases.rt) | [Cai et al. 2022](https://doi.org/10.1613/jair.1.13666) |
| Two alternating search modes | [`mode.rt`](../solver/src/mode.rt) | [Oh 2015](https://doi.org/10.1007/978-3-319-24318-4_23), [CaDiCaL](https://github.com/arminbiere/cadical) |
| Restarts after conflicts with more glue than usual | [`restarts.rt`](../solver/src/restarts.rt) | [Audemard and Simon 2012](https://doi.org/10.1007/978-3-642-33558-7_11) (Glucose), [Biere and Fröhlich 2019](https://doi.org/10.29007/89dw) |
| Luby restarts | [`restarts.rt`](../solver/src/restarts.rt) | [Luby et al. 1993](https://doi.org/10.1016/0020-0190(93)90029-9) |
| Reusing the trail after a restart | [`lib.rt`](../engine/src/lib.rt) | [van der Tak et al. 2011](https://doi.org/10.3233/SAT190082) |

## Simplification

| Technique | File | Source |
|---|---|---|
| Variable elimination, subsumption, strengthening | [`eliminate.rt`](../solver/src/eliminate.rt), [`subsume.rt`](../solver/src/subsume.rt) | [Davis and Putnam 1960](https://doi.org/10.1145/321033.321034), [Eén and Biere 2005](https://doi.org/10.1007/11499107_5) (SatELite) |
| Restoring a model afterwards | [`back.rt`](../kernel/src/back.rt) | [Järvisalo and Biere 2010](https://doi.org/10.1007/978-3-642-14186-7_30) |
| Equivalent literal substitution | [`substitute.rt`](../solver/src/substitute.rt) | [Van Gelder 2005](https://doi.org/10.1007/s10472-004-9433-0) |
| Congruence closure | [`congruence.rt`](../solver/src/congruence.rt) | [Biere et al. 2024](https://doi.org/10.4230/LIPIcs.SAT.2024.6) |
| Bounded variable addition | [`factor.rt`](../solver/src/factor.rt) | [Manthey et al. 2012](https://doi.org/10.1007/978-3-642-39611-3_14), [Haberlandt et al. 2023](https://doi.org/10.4230/LIPIcs.SAT.2023.11) |
| Fixing units before there are watches | [`clauses.rt`](../solver/src/clauses.rt) | [Kissat](https://github.com/arminbiere/kissat) |
| Failed literal probing | [`probe.rt`](../solver/src/probe.rt) | [Lynce and Marques-Silva 2003](https://doi.org/10.1109/TAI.2003.1250177) |
| Lucky phases | [`lucky.rt`](../solver/src/lucky.rt) | [CaDiCaL](https://github.com/arminbiere/cadical), [Kissat](https://github.com/arminbiere/kissat) |
| Vivification | [`vivify.rt`](../solver/src/vivify.rt) | [Piette et al. 2008](https://doi.org/10.3233/978-1-58603-891-5-525), [Li et al. 2020](https://doi.org/10.1016/j.artint.2019.103197) |

## Symmetries, parity and threads

| Technique | File | Source |
|---|---|---|
| Colour refinement, to see early that there are no symmetries | [`colours.rt`](../solver/src/colours.rt) | [Berkholz et al. 2016](https://doi.org/10.1007/s00224-016-9686-0) |
| Finding symmetries | [`partition.rt`](../solver/src/partition.rt), [`symmetry.rt`](../solver/src/symmetry.rt) | [Darga et al. 2008](https://doi.org/10.1145/1391469.1391509) (saucy), [McKay and Piperno 2014](https://doi.org/10.1016/j.jsc.2013.09.003) |
| Breaking symmetries | [`leaders.rt`](../solver/src/leaders.rt), [`symmetry.rt`](../kernel/src/symmetry.rt) in the kernel | [Devriendt et al. 2016](https://doi.org/10.1007/978-3-319-40970-2_8) (BreakID), [Anders et al. 2026](https://doi.org/10.1613/jair.1.18744) (Satsuma), [Anders et al. 2026](https://doi.org/10.1007/978-3-032-22752-2_5) (orbitopal fixing) |
| Cliques first, breaking symmetries repeatedly | [`cliques.rt`](../solver/src/cliques.rt), [`tidy.rt`](../solver/src/tidy.rt) | [Anders et al. 2026](https://doi.org/10.4230/LIPIcs.SAT.2026.4) (Satsuma) |
| Parity constraints, Gaussian elimination | [`parity.rt`](../solver/src/parity.rt) | [Soos et al. 2009](https://doi.org/10.1007/978-3-642-02777-2_24) (CryptoMiniSat) |
| Sharing clauses between threads | [`worker.rt`](../solver/src/worker.rt), [`exchange.rt`](../solver/src/exchange.rt) | [Hamadi et al. 2009](https://doi.org/10.3233/SAT190070) (ManySAT), Plingeling |

## Proof

The kernel follows the idea of the LCF provers, where theorems are an abstract type and only sound operations can create them. Removing a clause that others imply is justified as in the LRAT format, by [Cruz-Filipe et al. 2017](https://doi.org/10.1007/978-3-319-63046-5_14).

Proof files are in the DRAT format of [Wetzler et al. 2014](https://doi.org/10.1007/978-3-319-09284-3_31), in its binary form ([`Proof.antt`](../formula/specs/Proof.antt), [`lines.rt`](../kernel/src/lines.rt)). The clauses that define a new variable are resolution asymmetric tautologies, by [Järvisalo et al. 2012](https://doi.org/10.1007/978-3-642-31365-3_28). All other new clauses follow by reverse unit propagation, by [Goldberg and Novikov 2003](https://doi.org/10.1109/DATE.2003.1253718).

Other verified SAT solvers are [versat](https://doi.org/10.1007/978-3-642-27940-9_24), [IsaSAT](https://doi.org/10.1007/978-3-030-20652-9_10) and [CreuSAT](https://github.com/sarsko/CreuSAT).
