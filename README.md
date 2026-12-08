# Branch Predictor Simulator: Bimodal, Gshare and Hybrid

A trace-driven C++ simulator for three dynamic branch predictors built from
2-bit saturating counters:

- **Bimodal:** a table of `2^M` counters indexed by PC bits.
- **Gshare:** a table of `2^M` counters indexed by PC bits XORed with an
  `N`-bit global branch history register.
- **Hybrid:** a bimodal and a gshare predictor plus a table of `2^K` chooser
  counters that learns, per branch, which of the two to trust.

It reports the misprediction rate and the final contents of every table, and
comes with Python scripts that sweep the design space and plot the results.

---

## Result

The simulator matches the reference output exactly on all 10 reference runs
it was checked against (4 bimodal, 4 gshare, 2 hybrid configurations).

Design-space sweep over 2 million branches per trace:

| Predictor | Trace | Smallest table (M = 7) | Largest table (M = 20) |
|---|---|---|---|
| Bimodal | gcc | 26.65 % | 11.17 % |
| Bimodal | perl | 21.31 % | 8.83 % |
| Bimodal | jpeg | 7.92 % | 7.59 % |
| Gshare (best N for each M) | gcc | 26.65 % (N = 0) | 6.37 % (N = 11) |

At the largest table size, global history cuts gcc's misprediction rate from
11.17 % (bimodal) to 6.37 % (gshare). At small sizes the opposite happens:
for M ≤ 10, the best gshare configuration is N = 0, which is plain bimodal,
because history bits spread each branch over more entries of an already
crowded table and cause aliasing. jpeg barely improves with table size because
its branches are few and highly regular.

![gcc misprediction rate vs. gshare table size and history length](experiments/graphs/gcc_gshare.png)

| Bimodal, gcc | Bimodal, perl | Bimodal, jpeg |
|---|---|---|
| ![](experiments/graphs/gcc_bimodal.png) | ![](experiments/graphs/perl_bimodal.png) | ![](experiments/graphs/jpeg_bimodal.png) |

Full data: `experiments/results/bimodal.csv` (42 runs) and
`experiments/results/gshare.csv` (203 runs).

---

## Usage

```bash
make
./sim bimodal <M2> <trace_file>
./sim gshare  <M1> <N> <trace_file>
./sim hybrid  <K> <M1> <N> <M2> <trace_file>
```

| Argument | Meaning |
|---|---|
| `M2` | log2 of the bimodal table size |
| `M1`, `N` | log2 of the gshare table size, and global history length (`N ≤ M1`) |
| `K` | log2 of the hybrid chooser table size |
| `trace_file` | One branch per line: `<hex PC> t` or `<hex PC> n` |

Benchmark traces are not included in this repository. To reproduce the sweep,
put them in `traces/` and run:

```bash
python3 experiments/run_experiments.py --jobs 8   # writes experiments/results/*.csv
python3 experiments/plot_graphs.py                 # writes experiments/graphs/*.png
```

The sweep script first rebuilds the simulator and checks it against reference
outputs in `validation/` (also not included). It writes the CSVs only if every
run succeeds, so a failed sweep never leaves partial data behind.

---

## Design

### Counters and indexing

Every table entry is a 2-bit saturating counter that predicts taken at 2 or 3.
Bimodal and gshare counters start at 2 (weakly taken).

- **Bimodal index:** `PC[M+1:2]`, i.e. the low PC bits above the byte offset.
- **Gshare index:** the same `M` PC bits, with the upper `N` of them XORed with
  the history register. This keeps the low `M − N` bits as pure PC, so the
  table is still partly address-indexed when history is short.

After each branch the gshare history register shifts right and the actual
outcome enters at its most significant bit.

### Hybrid chooser

The chooser table is indexed by `PC[K+1:2]` and its counters start at 1
(weakly prefer bimodal). For each branch:

1. Both component predictors make a prediction.
2. The chooser counter selects gshare (at 2 or 3) or bimodal (at 0 or 1).
3. Only the selected predictor's counter is trained, but gshare's history
   register is always updated, so its history stays correct.
4. The chooser is trained only when the two predictors disagree: it moves
   toward gshare if gshare was right and toward bimodal if bimodal was right.

Training only the chosen component keeps each table specialized on the
branches it handles best.

---

## Repository layout

```
sim_bp.cc                       Trace loop and predictor implementations
sim_bp.h                        twobitcounter, predictor and hybridPredictor classes
Makefile                        Builds ./sim with g++ -O3
experiments/run_experiments.py  Parallel design-space sweep with built-in validation
experiments/plot_graphs.py      Plots the sweep results
experiments/results/            Sweep data (CSV)
experiments/graphs/             Plots (PNG)
docs/design-notes.md            Planning notes written before implementation
```

The `main()` argument parsing came from the assignment starter code. The
predictors, sweep scripts and analysis are my own.

---

## Notes

Developed as coursework for ECE 563 (Fall 2026) at NC State University. If you
are currently enrolled in this course, submitting this work as your own is an
academic integrity violation.
