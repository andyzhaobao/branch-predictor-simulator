#!/usr/bin/env python3
"""Run every simulation needed for the analysis graphs.

Rebuilds the simulator, checks it against all validation runs, then runs:
  - bimodal: gcc, jpeg and perl, with 7 <= m <= 20       (42 runs)
  - gshare:  gcc, with 7 <= m <= 20 and 0 <= n <= m      (203 runs)

Writes results/bimodal.csv and results/gshare.csv next to this script. Any old
CSVs are deleted first, and new ones are only written if every run succeeds and
passes the checks below, so a failed sweep can't leave stale or partial data.

Usage:
    python3 experiments/run_experiments.py [--jobs N]
"""

import argparse
import csv
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
SIM = PROJECT_DIR / "sim"
TRACE_DIR = PROJECT_DIR / "traces"
VALIDATION_DIR = PROJECT_DIR / "validation"
RESULTS_DIR = SCRIPT_DIR / "results"
BIMODAL_CSV = RESULTS_DIR / "bimodal.csv"
GSHARE_CSV = RESULTS_DIR / "gshare.csv"

BIMODAL_BENCHMARKS = ("gcc", "jpeg", "perl")
GSHARE_BENCHMARK = "gcc"
M_VALUES = range(7, 21)

SIM_TIMEOUT_SECONDS = 600
SUMMARY = re.compile(
    rb"number of predictions:\s*(\d+)\s+"
    rb"number of mispredictions:\s*(\d+)\s+"
    rb"misprediction rate:\s*(\d+\.\d{2})%"
)


class SweepError(Exception):
    """A build, validation or simulation problem that makes the data unusable."""


def bimodal_points():
    """Every (benchmark, m) needed for the three bimodal graphs."""
    return [(benchmark, m) for benchmark in BIMODAL_BENCHMARKS for m in M_VALUES]


def gshare_points():
    """Every (m, n) needed for the gcc gshare graph."""
    return [(m, n) for m in M_VALUES for n in range(m + 1)]


def trace_name(benchmark):
    return f"{benchmark}_trace.txt"


def run_sim(args):
    """Run the simulator from the trace folder and return its stdout as bytes."""
    command = " ".join(["sim", *args])
    try:
        result = subprocess.run(
            [str(SIM), *args],
            cwd=TRACE_DIR,
            capture_output=True,
            timeout=SIM_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SweepError(f"'{command}' could not finish: {error}") from error
    if result.returncode != 0:
        detail = (result.stderr or result.stdout)[:300].decode(errors="replace")
        raise SweepError(f"'{command}' exited with code {result.returncode}: {detail}")
    return result.stdout


def build_simulator():
    """Force a rebuild so a stale binary can't produce the data."""
    result = subprocess.run(
        ["make", "-B"], cwd=PROJECT_DIR, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise SweepError(f"'make -B' failed:\n{result.stdout}{result.stderr}")


def diff_iw_lines(text):
    """Lines normalized the way 'diff -iw' compares them."""
    return ["".join(line.split()).lower() for line in text.splitlines()]


def check_validation_file(path):
    """Compare one validation run, ignoring only the echoed command on line 2."""
    expected_text = path.read_text()
    args = expected_text.splitlines()[1].split()[1:]
    expected = diff_iw_lines(expected_text)
    actual = diff_iw_lines(run_sim(args).decode(errors="replace"))
    del expected[1]
    del actual[1:2]
    if actual == expected:
        return
    for number, (got, want) in enumerate(zip(actual, expected), start=1):
        if got != want:
            raise SweepError(
                f"{path.name} does not match (line {number}, not counting the "
                f"command line): got '{got}', expected '{want}'"
            )
    raise SweepError(
        f"{path.name} does not match: got {len(actual)} lines, "
        f"expected {len(expected)} (not counting the command line)"
    )


def check_validation_runs(jobs):
    files = sorted(VALIDATION_DIR.glob("val_*.txt"))
    if not files:
        raise SweepError(f"no val_*.txt files found in {VALIDATION_DIR}")
    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(check_validation_file, files))
    print(f"Validation: all {len(files)} runs match")


def measure(args, table_entries, expected_predictions):
    """Run one configuration and return (predictions, mispredictions, rate)."""
    command = " ".join(["sim", *args])
    output = run_sim(args)

    match = SUMMARY.search(output)
    if match is None:
        raise SweepError(f"'{command}': could not find the results in its output")
    predictions, mispredictions = int(match[1]), int(match[2])
    rate = match[3].decode()  # kept as printed, so 10.40 stays 10.40

    if predictions != expected_predictions:
        raise SweepError(
            f"'{command}': {predictions} predictions, but the trace has "
            f"{expected_predictions} branches"
        )
    if abs(100 * mispredictions / predictions - float(rate)) > 0.00501:
        raise SweepError(
            f"'{command}': a rate of {rate}% doesn't match "
            f"{mispredictions} / {predictions}"
        )
    contents_start = output.find(b"FINAL")
    printed_entries = output.count(b"\n", contents_start) - 1
    if contents_start < 0 or printed_entries != table_entries:
        raise SweepError(
            f"'{command}': printed {printed_entries} table entries, "
            f"expected {table_entries}"
        )
    return predictions, mispredictions, rate


def run_sweep(label, jobs_to_run, jobs):
    """Run (args, table_entries, predictions) tuples in order, showing progress."""
    results = []
    with ThreadPoolExecutor(jobs) as pool:
        for result in pool.map(lambda job: measure(*job), jobs_to_run):
            results.append(result)
            if len(results) % 25 == 0 or len(results) == len(jobs_to_run):
                print(f"{label}: {len(results)}/{len(jobs_to_run)} runs done", flush=True)
    return results


def count_branches(benchmark):
    with open(TRACE_DIR / trace_name(benchmark), "rb") as trace:
        return sum(1 for _ in trace)


def check_n0_matches_bimodal(bimodal, gshare):
    """The spec says gshare with n=0 is bimodal, so the results must be identical."""
    for m in M_VALUES:
        bimodal_result = bimodal[GSHARE_BENCHMARK, m]
        gshare_result = gshare[m, 0]
        if bimodal_result != gshare_result:
            raise SweepError(
                f"{GSHARE_BENCHMARK}, m={m}: bimodal gave {bimodal_result} but "
                f"gshare with n=0 gave {gshare_result}; these must be identical"
            )


def write_csv(path, key_columns, results):
    with open(path, "w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(
            [*key_columns, "predictions", "mispredictions", "misprediction_rate_percent"]
        )
        for key, result in results.items():
            writer.writerow([*key, *result])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--jobs",
        type=int,
        default=os.cpu_count() or 1,
        help="simulations to run at once (default: number of CPUs)",
    )
    jobs = parser.parse_args().jobs

    # Old results must not survive a failed run and get graphed by mistake.
    BIMODAL_CSV.unlink(missing_ok=True)
    GSHARE_CSV.unlink(missing_ok=True)

    try:
        print("Rebuilding the simulator with 'make -B'")
        build_simulator()
        check_validation_runs(jobs)

        branches = {name: count_branches(name) for name in BIMODAL_BENCHMARKS}

        bimodal_keys = bimodal_points()
        bimodal_jobs = [
            (("bimodal", str(m), trace_name(benchmark)), 2**m, branches[benchmark])
            for benchmark, m in bimodal_keys
        ]
        bimodal = dict(zip(bimodal_keys, run_sweep("Bimodal", bimodal_jobs, jobs)))

        gshare_keys = gshare_points()
        gshare_jobs = [
            (
                ("gshare", str(m), str(n), trace_name(GSHARE_BENCHMARK)),
                2**m,
                branches[GSHARE_BENCHMARK],
            )
            for m, n in gshare_keys
        ]
        gshare = dict(zip(gshare_keys, run_sweep("Gshare", gshare_jobs, jobs)))

        check_n0_matches_bimodal(bimodal, gshare)
    except SweepError as error:
        sys.exit(f"ERROR: {error}\nNo results were written.")

    RESULTS_DIR.mkdir(exist_ok=True)
    write_csv(BIMODAL_CSV, ("benchmark", "m"), bimodal)
    write_csv(GSHARE_CSV, ("m", "n"), gshare)
    print(f"Wrote {len(bimodal)} bimodal measurements to {BIMODAL_CSV}")
    print(f"Wrote {len(gshare)} gshare measurements to {GSHARE_CSV}")


if __name__ == "__main__":
    main()
