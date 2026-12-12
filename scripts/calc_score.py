"""Aggregate scorecard.csv and generate a Markdown comparison report (results_report.md).

Usage:
    python scripts/calc_score.py [path_to_scorecard.csv]
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "scorecard.csv"
OUT_MD = ROOT / "results_report.md"

CATEGORY_LABELS = {
    # Suite V1 categories
    "frontend": "前端与交互 (V1: T01-T02 / V2: T11-T12)",
    "backend_fullstack": "后端、全栈与性能 (T03, T04, T08)",
    "repo_debug_refactor": "存量排错与重构 (T05, T06)",
    "terminal_long_horizon": "终端、CLI与长程上下文 (T07, T09, T10)",
    # Suite V2 categories
    "security_rescue": "安全审计与破损排雷 (T13, T14)",
    "compiler_systems": "底层引擎、并发调度与增量同步 (T15, T17, T18)",
    "large_repo": "65文件大仓库精准改造 (T16)",
    "fullstack_collab": "全栈实时协作应用 (T19)",
    "long_horizon": "长程演进与冲突需求权衡 (T20)",
}


def to_float(val: str) -> float | None:
    s = (val or "").strip()
    if not s:
        return None
    return float(s)


def main() -> int:
    csv_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_CSV
    if not csv_path.is_file():
        print(f"[ERROR] Scorecard not found: {csv_path}")
        return 1

    rows = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            f_score = to_float(r.get("func_score_45", ""))
            a_score = to_float(r.get("autonomy_score_20", ""))
            q_score = to_float(r.get("code_quality_20", ""))
            u_score = to_float(r.get("ux_robustness_15", ""))
            if f_score is None and a_score is None and q_score is None and u_score is None:
                continue  # Unfilled row

            total_score = (f_score or 0.0) + (a_score or 0.0) + (q_score or 0.0) + (u_score or 0.0)
            nc_in = to_float(r.get("non_cache_input_tokens", "")) or 0.0
            cw = to_float(r.get("cache_write_tokens", "")) or 0.0
            cr = to_float(r.get("cache_read_tokens", "")) or 0.0
            out_tok = to_float(r.get("output_tokens", "")) or 0.0
            cost = to_float(r.get("actual_cost_usd", "")) or 0.0
            dur = to_float(r.get("duration_sec", "")) or 0.0
            turns = to_float(r.get("turns", "")) or 0.0
            tools = to_float(r.get("tool_calls", "")) or 0.0
            retries = to_float(r.get("tool_error_retries", "")) or 0.0
            interventions = to_float(r.get("human_interventions", "")) or 0.0

            rows.append(
                {
                    "harness": r["harness"].strip(),
                    "task_id": r["task_id"].strip(),
                    "category": r["category"].strip(),
                    "total_score": total_score,
                    "resolved": total_score >= 80.0 and (f_score or 0.0) >= 35.0,
                    "nc_in": nc_in,
                    "cw": cw,
                    "cr": cr,
                    "out": out_tok,
                    "cost": cost,
                    "dur": dur,
                    "turns": turns,
                    "tools": tools,
                    "retries": retries,
                    "interventions": interventions,
                    "notes": (r.get("notes") or "").strip(),
                }
            )

    if not rows:
        print("[INFO] No scored rows found in scorecard.csv yet. Fill in results and re-run.")
        return 0

    by_harness: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_harness[r["harness"]].append(r)

    def summarize(items: list[dict]) -> dict:
        n = len(items)
        resolved = sum(1 for x in items if x["resolved"])
        avg_score = sum(x["total_score"] for x in items) / n if n else 0.0
        total_cost = sum(x["cost"] for x in items)
        cost_per_resolved = (total_cost / resolved) if resolved else float("inf")
        total_input = sum(x["nc_in"] + x["cw"] + x["cr"] for x in items)
        total_cr = sum(x["cr"] for x in items)
        total_out = sum(x["out"] for x in items)
        cache_hit = (total_cr / total_input * 100.0) if total_input > 0 else 0.0
        total_dur_min = sum(x["dur"] for x in items) / 60.0
        total_retries = int(sum(x["retries"] for x in items))
        total_interventions = int(sum(x["interventions"] for x in items))
        return {
            "n": n,
            "resolved": resolved,
            "avg_score": avg_score,
            "total_cost": total_cost,
            "cost_per_resolved": cost_per_resolved,
            "total_input": int(total_input),
            "total_out": int(total_out),
            "cache_hit": cache_hit,
            "total_dur_min": total_dur_min,
            "total_retries": total_retries,
            "total_interventions": total_interventions,
        }

    harnesses = sorted(by_harness.keys())
    stats = {h: summarize(by_harness[h]) for h in harnesses}

    lines = [
        "# WorkBuddy vs Claude Code 评测汇总报告",
        "",
        "## 一、核心指标总览",
        "",
        "| 指标 | " + " | ".join(harnesses) + " |",
        "| :--- | " + " | ".join([":---:" for _ in harnesses]) + " |",
    ]

    def row_line(label: str, fn) -> str:
        return "| **" + label + "** | " + " | ".join(fn(stats[h]) for h in harnesses) + " |"

    lines.append(row_line("已评测题数", lambda s: f"{s['n']}"))
    lines.append(row_line("达标通过题数 (≥80分且功能≥35)", lambda s: f"{s['resolved']} / {s['n']}"))
    lines.append(row_line("平均质量分 (满分100)", lambda s: f"{s['avg_score']:.2f}"))
    lines.append(row_line("总真实费用 (USD)", lambda s: f"\\${s['total_cost']:.4f}"))
    lines.append(
        row_line(
            "单达标任务成本 (Cost / Resolved)",
            lambda s: f"\\${s['cost_per_resolved']:.4f}" if s["resolved"] else "N/A",
        )
    )
    lines.append(row_line("总输入 Token (含缓存)", lambda s: f"{s['total_input']:,}"))
    lines.append(row_line("总输出 Token", lambda s: f"{s['total_out']:,}"))
    lines.append(row_line("综合 Cache 命中率", lambda s: f"{s['cache_hit']:.1f}%"))
    lines.append(row_line("总纯执行耗时 (分钟)", lambda s: f"{s['total_dur_min']:.2f} min"))
    lines.append(row_line("工具报错与编辑重试总数", lambda s: f"{s['total_retries']}"))
    lines.append(row_line("人工救场介入总次数", lambda s: f"{s['total_interventions']}"))

    lines.extend(["", "## 二、分场景维度对比（平均质量分 / 真实费用）", ""])
    lines.append("| 场景维度 | " + " | ".join(harnesses) + " |")
    lines.append("| :--- | " + " | ".join([":---:" for _ in harnesses]) + " |")
    for cat_key, cat_label in CATEGORY_LABELS.items():
        cells = []
        for h in harnesses:
            cat_items = [x for x in by_harness[h] if x["category"] == cat_key]
            if not cat_items:
                cells.append("-")
            else:
                cs = summarize(cat_items)
                cells.append(f"{cs['avg_score']:.1f}分 / \\${cs['total_cost']:.3f} / {cs['total_dur_min']:.1f}m")
        lines.append(f"| {cat_label} | " + " | ".join(cells) + " |")

    lines.extend(["", "## 三、逐题明细对照", ""])
    lines.append("| 题号 | " + " | ".join(f"{h} (分/费/时/重试)" for h in harnesses) + " |")
    lines.append("| :---: | " + " | ".join([":---:" for _ in harnesses]) + " |")
    all_tasks = sorted({r["task_id"] for r in rows})
    lookup = {(r["harness"], r["task_id"]): r for r in rows}
    for tid in all_tasks:
        cells = []
        for h in harnesses:
            item = lookup.get((h, tid))
            if not item:
                cells.append("-")
            else:
                mark = "PASS" if item["resolved"] else "FAIL"
                cells.append(
                    f"**{item['total_score']:.0f}** ({mark}) / \\${item['cost']:.3f} / {item['dur']:.0f}s / {int(item['retries'])}次"
                )
        lines.append(f"| {tid} | " + " | ".join(cells) + " |")

    report_text = "\n".join(lines) + "\n"
    OUT_MD.write_text(report_text, encoding="utf-8")
    print(f"[DONE] Report written to {OUT_MD}")
    print()
    print(report_text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
