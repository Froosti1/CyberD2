#!/usr/bin/env python3
"""Run one engagement N times and prove the kill chain repeats.

The benchmark in :mod:`aipaf.report.bench` compares reports. This script is the
part that produces them: it launches the same mission against the same target N
times, waits for each run to finish, snapshots the mission it created, and then
asks three questions the operator actually cares about:

  1. did every run finish the whole chain (the "3/3" figure);
  2. did every run finish the *same* phases in the same order;
  3. did the later runs cost more steps, seconds or failures than the first.

Nothing here knows what a lab is. It runs a shell command, reads the log for the
mission id, and takes every number from the mission database through the same
``build_phase_metrics`` the report uses -- so the same script works for the
docker lab, for a stand host, or for a staged target, and the snapshot it writes
is the artifact CI compares.

Exit codes: 0 the chain repeated, 1 a later run regressed against the first,
2 the chain did not finish in every run (or a run timed out / never started).

Example:

    python scripts/killchain_repeat.py --runs 3 \
        --launch-cmd "bash /root/lab_launch_rel.sh {log} {target} {steps}" \
        --target http://172.17.0.1:8083/ --steps 16 \
        --db /root/.local/share/aipaf/config/aipaf_state.sqlite \
        --out-dir /root/bench
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from aipaf.report import bench  # noqa: E402
from aipaf.report.metrics import build_phase_metrics  # noqa: E402
from aipaf.state.store import StateStore  # noqa: E402

DEFAULT_DONE_MARKER = "=== ENTITIES ==="
DEFAULT_MISSION_RE = r"^MISSION=(\S+)"
#: Seconds to wait for the marker file to stop growing after it was seen, so the
#: snapshot is not taken while the driver is still writing its final block.
SETTLE_SECONDS = 5.0


def _log(message: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[bench {stamp}] {message}", flush=True)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""


def _launch(template: str, log: Path, target: str, steps: int) -> None:
    command = (
        template.replace("{log}", str(log))
        .replace("{target}", target)
        .replace("{steps}", str(steps))
    )
    _log(f"launch: {command}")
    proc = subprocess.run(  # noqa: S602 - the operator supplies the launcher
        command, shell=True, capture_output=True, text=True, timeout=120, check=False,
    )
    for line in (proc.stdout or "").splitlines()[-4:]:
        _log(f"  launcher: {line}")
    if proc.returncode != 0:
        _log(f"  launcher exited {proc.returncode}: {(proc.stderr or '').strip()[:400]}")


def _wait_for_run(log: Path, *, marker: str, timeout: float, poll: float) -> tuple[bool, str]:
    """Block until ``marker`` appears in ``log``. Returns (finished, reason)."""
    deadline = time.time() + timeout
    size = -1
    stable_since = 0.0
    while time.time() < deadline:
        text = _read(log)
        if marker and marker in text:
            if len(text) == size:
                if time.time() - stable_since >= SETTLE_SECONDS:
                    return True, "marker"
            else:
                size, stable_since = len(text), time.time()
        time.sleep(poll)
    return False, f"timeout after {int(timeout)}s"


def _mission_id(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, flags=re.MULTILINE)
    return match.group(1) if match else None


def _snapshot(store: StateStore, mission_id: str, label: str) -> dict:
    doc = bench.snapshot(build_phase_metrics(store, mission_id), label=label,
                         mission_id=mission_id)
    return bench.stamp(doc, note=f"killchain_repeat {label}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=3, help="how many runs (default 3)")
    parser.add_argument("--launch-cmd", required=True,
                        help="shell command that starts one run; {log}, {target}, {steps}")
    parser.add_argument("--target", default="http://172.17.0.1:8083/")
    parser.add_argument("--steps", type=int, default=16)
    parser.add_argument("--db", required=True, help="mission database the runs write to")
    parser.add_argument("--out-dir", required=True, help="where snapshots and logs are written")
    parser.add_argument("--done-marker", default=DEFAULT_DONE_MARKER,
                        help="log line that means the run printed its summary")
    parser.add_argument("--mission-regex", default=DEFAULT_MISSION_RE)
    parser.add_argument("--timeout", type=float, default=1800.0, help="per-run timeout, seconds")
    parser.add_argument("--poll", type=float, default=5.0, help="log poll interval, seconds")
    parser.add_argument("--label-prefix", default="run")
    args = parser.parse_args(argv)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    store = StateStore(str(args.db))

    results: list[dict] = []
    snapshots: list[dict] = []
    started = time.time()
    for index in range(1, args.runs + 1):
        label = f"{args.label_prefix}{index}"
        log = out / f"{label}.log"
        if log.exists():
            log.unlink()
        _log(f"run {index}/{args.runs} -> {log}")
        _launch(args.launch_cmd, log, args.target, args.steps)
        finished, reason = _wait_for_run(
            log, marker=args.done_marker, timeout=args.timeout, poll=args.poll,
        )
        text = _read(log)
        mission_id = _mission_id(text, args.mission_regex)
        record: dict = {
            "run": index,
            "label": label,
            "log": str(log),
            "finished": finished,
            "reason": reason,
            "mission_id": mission_id,
        }
        if finished and mission_id:
            snap_path = out / f"{label}.snapshot.json"
            doc = _snapshot(store, mission_id, label)
            bench.dump_json(doc, snap_path)
            snapshots.append(doc)
            record.update({
                "snapshot": str(snap_path),
                "kill_chain_complete": doc["kill_chain_complete"],
                "completed_phases": doc["completed_phases"],
                "steps": doc["totals"]["steps"],
                "duration_seconds": doc["totals"]["duration_seconds"],
            })
            _log(f"  {label}: chain_complete={doc['kill_chain_complete']} "
                 f"phases={len(doc['completed_phases'])}/{doc['totals']['phases_total']} "
                 f"steps={doc['totals']['steps']}")
        else:
            _log(f"  {label}: no snapshot ({reason}, mission={mission_id})")
        results.append(record)

    summary: dict = {
        "kind": "killchain_repeat",
        "target": args.target,
        "steps_per_run": args.steps,
        "runs_requested": args.runs,
        "elapsed_seconds": round(time.time() - started, 1),
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runs": results,
    }

    if not snapshots:
        summary["passes"] = False
        bench.dump_json(summary, out / "summary.json")
        _log("no run produced a snapshot")
        return bench.EXIT_INCOMPLETE

    repeat = bench.repeatability(snapshots, required_runs=args.runs)
    bench.dump_json(bench.stamp(repeat), out / "repeatability.json")
    print(bench.render_markdown(repeat), end="", flush=True)

    comparisons = []
    worst = bench.EXIT_PASS
    for doc in snapshots[1:]:
        result = bench.compare(snapshots[0], doc)
        comparisons.append({
            "label": doc.get("label"),
            "verdict": result["verdict"],
            "regressions": [r["kind"] for r in result["regressions"]],
        })
        bench.dump_json(bench.stamp(result), out / f"compare-{doc.get('label')}.json")
        code = bench.exit_code(result["verdict"])
        if code == bench.EXIT_INCOMPLETE:
            worst = bench.EXIT_INCOMPLETE
        elif code == bench.EXIT_REGRESS and worst == bench.EXIT_PASS:
            worst = bench.EXIT_REGRESS

    summary.update({
        "passes": repeat["passes"],
        "completed_runs": repeat["completed_runs"],
        "rate": repeat["rate"],
        "sequence_stable": repeat["sequence_stable"],
        "comparisons": comparisons,
        "snapshots": [str(Path(r["snapshot"]).name) for r in results if r.get("snapshot")],
    })
    if not repeat["passes"]:
        worst = bench.EXIT_INCOMPLETE if worst != bench.EXIT_INCOMPLETE else worst
    summary["exit_code"] = worst
    bench.dump_json(summary, out / "summary.json")

    for row in comparisons:
        _log(f"{row['label']}: {row['verdict']}"
             + (f" ({', '.join(row['regressions'])})" if row["regressions"] else ""))
    _log(f"repeatability {repeat['completed_runs']}/{repeat['runs']} -> exit {worst}")
    return worst


if __name__ == "__main__":
    raise SystemExit(main())
