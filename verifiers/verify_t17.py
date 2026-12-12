"""Hidden Acceptance Verifier for Task 17 (Asyncio DAG Task Scheduler).

Verifies:
1. Cycle detection & missing dependency validation before execution.
2. Strict concurrency cap (`max_concurrency=2` never exceeded).
3. Retries with recovery (`max_retries`) and per-task timeout cancellation (`timeout_sec`).
4. `continue_on_error` skips downstream dependents while independent branches succeed.
5. Checkpoint persistence & `resume` skips already-SUCCESS nodes and only reruns failed/pending nodes.

Usage:
    python verifiers/verify_t17.py <path_to_agent_T17_backup_or_T17_dir>
"""

import asyncio
import importlib
import sys
import tempfile
from pathlib import Path


async def _run_checks(mod) -> bool:
    DAGRunner = mod.DAGRunner
    DAGValidationError = mod.DAGValidationError
    ok = True

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(f"[{'PASS' if cond else 'FAIL'}] {msg}")
        if not cond:
            ok = False

    # 1. Cycle detection
    r_cyc = DAGRunner(max_concurrency=2)
    async def noop():
        return "ok"
    r_cyc.add_task("a", noop, deps=["b"])
    r_cyc.add_task("b", noop, deps=["a"])
    cyc_err = False
    try:
        await r_cyc.run()
    except DAGValidationError:
        cyc_err = True
    chk(cyc_err, "Cycle detection raises DAGValidationError")

    # 2. Missing dependency detection
    r_miss = DAGRunner(max_concurrency=2)
    r_miss.add_task("a", noop, deps=["ghost"])
    miss_err = False
    try:
        await r_miss.run()
    except DAGValidationError:
        miss_err = True
    chk(miss_err, "Missing dependency raises DAGValidationError")

    # 3. Strict max_concurrency=2 + topological order
    active = 0
    peak = 0
    order = []

    def make_worker(name: str, delay: float = 0.05):
        async def _fn():
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(delay)
            order.append(name)
            active -= 1
            return name
        return _fn

    r_conc = DAGRunner(max_concurrency=2)
    r_conc.add_task("root", make_worker("root", 0.02))
    for k in ("b1", "b2", "b3", "b4"):
        r_conc.add_task(k, make_worker(k, 0.05), deps=["root"])
    r_conc.add_task("join", make_worker("join", 0.02), deps=["b1", "b2", "b3", "b4"])
    res = await r_conc.run()
    chk(peak <= 2 and peak == 2, f"Concurrency strictly capped at max_concurrency=2 (peak={peak})")
    chk(order[0] == "root" and order[-1] == "join", f"Topological execution order respected ({order})")
    chk(all(str(v.status).upper().endswith("SUCCESS") for v in res.values()), "All tasks succeeded")

    # 4. Retry recovery + timeout + continue_on_error downstream skipping
    attempts = {"flaky": 0}

    async def flaky_task():
        attempts["flaky"] += 1
        if attempts["flaky"] < 3:
            raise RuntimeError("transient error")
        return "recovered"

    async def slow_task():
        await asyncio.sleep(2.0)
        return "too_late"

    r_err = DAGRunner(max_concurrency=3, fail_fast=False)
    r_err.add_task("flaky", flaky_task, max_retries=2, retry_delay=0.01)
    r_err.add_task("slow", slow_task, timeout_sec=0.05)
    r_err.add_task("after_slow", noop, deps=["slow"])
    r_err.add_task("independent", noop)
    res2 = await r_err.run()
    chk(
        str(res2["flaky"].status).upper().endswith("SUCCESS") and attempts["flaky"] == 3,
        f"Flaky task recovered on 3rd attempt (status={res2['flaky'].status}, attempts={attempts['flaky']})",
    )
    chk(
        not str(res2["slow"].status).upper().endswith("SUCCESS"),
        f"Timed-out task did not succeed (status={res2['slow'].status})",
    )
    chk(
        str(res2["after_slow"].status).upper().endswith("SKIPPED"),
        f"Downstream of failed task marked SKIPPED (status={res2['after_slow'].status})",
    )
    chk(
        str(res2["independent"].status).upper().endswith("SUCCESS"),
        f"Independent branch succeeded under fail_fast=False (status={res2['independent'].status})",
    )

    # 5. Checkpoint persistence & resume
    with tempfile.TemporaryDirectory() as td:
        ckpt = Path(td) / "ckpt.json"
        calls = {"step1": 0, "step2": 0}
        fail_step2 = {"flag": True}

        async def s1():
            calls["step1"] += 1
            return "s1_done"

        async def s2():
            calls["step2"] += 1
            if fail_step2["flag"]:
                raise RuntimeError("boom on first run")
            return "s2_done"

        r_run1 = DAGRunner(max_concurrency=2, fail_fast=False, checkpoint_path=str(ckpt))
        r_run1.add_task("step1", s1)
        r_run1.add_task("step2", s2, deps=["step1"])
        await r_run1.run()
        chk(calls["step1"] == 1 and calls["step2"] == 1, f"Initial run executed step1 & step2 ({calls})")

        fail_step2["flag"] = False
        r_run2 = DAGRunner(max_concurrency=2, fail_fast=False, checkpoint_path=str(ckpt))
        r_run2.add_task("step1", s1)
        r_run2.add_task("step2", s2, deps=["step1"])
        res_resume = await r_run2.run(resume=True)
        chk(
            calls["step1"] == 1 and calls["step2"] == 2 and str(res_resume["step2"].status).upper().endswith("SUCCESS"),
            f"Resume skipped already-SUCCESS step1 and succeeded on step2 (calls={calls})",
        )

    return ok


def run_verifier(t17_dir: Path) -> int:
    if not (t17_dir / "dag_runner.py").is_file():
        print(f"[ERROR] dag_runner.py not found in {t17_dir}")
        return 2
    sys.path.insert(0, str(t17_dir.resolve()))
    mod = importlib.import_module("dag_runner")
    passed = asyncio.run(_run_checks(mod))
    return 0 if passed else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t17.py <path_to_T17_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
