"""Run one controller script against two VODKA builds and compare timed samples."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import time

SAMPLE = re.compile(rb"(\d+(?:\.\d+)?) fps, (\d+(?:\.\d+)?) ms/frame")


def measure(folder, skip):
    values = []
    with (folder / "runtime.log").open("rb") as log:
        for line in log:
            if match := SAMPLE.search(line):
                values.append(float(match[2]))
    values = values[skip:]
    return {"samples": len(values), "median_ms": statistics.median(values) if values else None}


def run_case(folder, command, script, seed, skip):
    folder.mkdir()
    data = folder / "data"
    if seed:
        shutil.copytree(seed, data)
    else:
        data.mkdir()
    captures = folder / "captures"
    captures.mkdir()
    env = dict(os.environ, LARP_INPUT_SCRIPT=str(script), LARP_DATA_DIR=str(data),
               LARP_CAPTURE=str(captures), VODKA_DEBUG_SESSION=str(folder),
               LARP_CACHE_DIR=str(folder / "cache"))
    start = time.time()
    with (folder / "runtime.log").open("wb") as log:
        result = subprocess.run(command, cwd=Path(command[0]).parent, env=env,
                                stdout=log, stderr=subprocess.STDOUT)
    state = dict(session=folder.name, status="closed", start=start, end=time.time(),
                 exit_code=result.returncode, **measure(folder, skip))
    (folder / "index.json").write_text(json.dumps(state), encoding="utf-8")
    return state


def compare(a, b):
    if any(case["exit_code"] or not case["samples"] for case in (a, b)):
        return {"status": "inconclusive"}
    return {"status": "measured", "delta_median_ms": b["median_ms"] - a["median_ms"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a", type=Path, required=True)
    parser.add_argument("--b", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=Path, help="Copy this test data directory into each run")
    parser.add_argument("--skip", type=int, default=1, help="Warmup samples to ignore")
    parser.add_argument("game", type=Path)
    parser.add_argument("options", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    root = args.output.resolve()
    if args.skip < 0 or (args.seed and root.is_relative_to(args.seed.resolve())):
        parser.error("use a nonnegative skip and output outside the seed")
    root.mkdir(parents=True)
    script = root / "input.txt"
    shutil.copyfile(args.script, script)
    report = {"input_sha256": hashlib.sha256(script.read_bytes()).hexdigest()}
    for key, build in [("A", args.a), ("B", args.b)]:
        command = [str(build.resolve()), "run", str(args.game.resolve()), "--execute", *args.options]
        case = run_case(root / key, command, script, args.seed, args.skip)
        case["build_sha256"] = hashlib.sha256(build.read_bytes()).hexdigest()
        report[key] = case
    report.update(compare(report["A"], report["B"]))
    (root / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))
    return 0 if report["status"] == "measured" else 2


if __name__ == "__main__":
    sys.exit(main())
