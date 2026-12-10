"""Deterministic dirty dataset generator for Task 7.

Generates 20,000 raw records across 4 mixed-format/mixed-encoding files inside
`fixtures/T07_dirty_data/raw_data/`, and saves exact Ground Truth metrics to
`verifiers/t07_ground_truth.json` (kept outside fixtures so agents cannot read it).
"""

import csv
import io
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "fixtures" / "T07_dirty_data" / "raw_data"
GT_PATH = ROOT / "verifiers" / "t07_ground_truth.json"

CHANNELS = ["web", "app", "miniapp", "partner"]
NOTES_CN = [
    "常规订单",
    "加急配送，请放丰巢柜",
    "企业采购发票抬头：星辰科技",
    "用户备注：\n工作日白天配送",
    "双十一预售尾款",
    "VIP会员免邮",
]


def r2(val: Decimal) -> float:
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def generate() -> None:
    rng = random.Random(20261210)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # Target counts (total = 20,000 raw records)
    # - 17,500 unique valid orders
    # - 1,200 older-timestamp duplicate records (cross-file and intra-file)
    # - 1,300 rejected dirty records across 5 categories:
    #     * 250 malformed JSON lines
    #     * 280 negative or zero amounts
    #     * 270 missing required fields
    #     * 260 invalid/unparseable or out-of-range timestamps
    #     * 240 non-numeric amount strings
    n_unique_valid = 17500
    n_duplicates = 1200

    base_utc = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    max_seconds = int((datetime(2026, 11, 30, 23, 59, 0, tzinfo=timezone.utc) - base_utc).total_seconds())

    canonical_orders: dict[str, dict] = {}
    web_rows: list[list[str]] = []
    app_rows: list[list[str]] = []
    miniapp_lines: list[str] = []
    partner_lines: list[str] = []

    def format_ts(dt_utc: datetime, style: int) -> str:
        if style == 0:
            return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        if style == 1:
            dt8 = dt_utc + timedelta(hours=8)
            return dt8.strftime("%Y-%m-%dT%H:%M:%S+08:00")
        dt8 = dt_utc + timedelta(hours=8)
        return dt8.strftime("%Y/%m/%d %H:%M:%S")

    def add_record_to_channel(channel: str, rec: dict, ts_str: str) -> None:
        if channel == "web":
            web_rows.append([rec["order_id"], channel, rec["user_id"], rec["amount_str"], ts_str, rec["note"]])
        elif channel == "app":
            app_rows.append([rec["order_id"], channel, rec["user_id"], rec["amount_str"], ts_str, rec["note"]])
        elif channel == "miniapp":
            miniapp_lines.append(
                json.dumps(
                    {
                        "order_id": rec["order_id"],
                        "channel": channel,
                        "user_id": rec["user_id"],
                        "amount": rec["amount_str"] if rng.random() < 0.25 else float(rec["amount_dec"]),
                        "timestamp": ts_str,
                        "note": rec["note"],
                    },
                    ensure_ascii=False,
                )
            )
        else:
            partner_lines.append(
                json.dumps(
                    {
                        "order_id": rec["order_id"],
                        "channel": channel,
                        "user_id": rec["user_id"],
                        "amount": float(rec["amount_dec"]),
                        "timestamp": ts_str,
                        "note": rec["note"],
                    },
                    ensure_ascii=False,
                )
            )

    # 1. Generate 17,500 canonical valid orders
    for i in range(1, n_unique_valid + 1):
        oid = f"ORD2026{i:06d}"
        ch = rng.choices(CHANNELS, weights=[35, 30, 20, 15], k=1)[0]
        uid = f"U{rng.randint(10000, 99999)}"
        cents = rng.randint(500, 480000)
        amt_dec = (Decimal(cents) / Decimal(100)).quantize(Decimal("0.01"))
        offset_sec = rng.randint(3600, max_seconds)
        dt_utc = base_utc + timedelta(seconds=offset_sec)
        note = rng.choice(NOTES_CN)
        # Keep multi-line notes in web CSV to test RFC4180 multiline CSV parsing
        if ch != "web":
            note = note.replace("\n", " ")

        rec = {
            "order_id": oid,
            "channel": ch,
            "user_id": uid,
            "amount_dec": amt_dec,
            "amount_str": f"{amt_dec:.2f}",
            "dt_utc": dt_utc,
            "ts_utc": dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "note": note,
        }
        canonical_orders[oid] = rec
        add_record_to_channel(ch, rec, format_ts(dt_utc, rng.randint(0, 2)))

    # 2. Inject 1,200 older-timestamp duplicates (always strictly earlier than canonical)
    dup_oids = rng.sample(list(canonical_orders.keys()), n_duplicates)
    for oid in dup_oids:
        canon = canonical_orders[oid]
        older_dt = canon["dt_utc"] - timedelta(seconds=rng.randint(60, 3500))
        older_amt = (canon["amount_dec"] + Decimal("10.00")).quantize(Decimal("0.01"))
        dup_channel = rng.choice(CHANNELS)
        dup_rec = {
            "order_id": oid,
            "channel": dup_channel,
            "user_id": canon["user_id"],
            "amount_dec": older_amt,
            "amount_str": f"{older_amt:.2f}",
            "note": "旧状态副本",
        }
        add_record_to_channel(dup_channel, dup_rec, format_ts(older_dt, rng.randint(0, 2)))

    # 3. Inject 1,300 dirty/invalid records
    rejected_counts = defaultdict(int)

    # 3a. 250 malformed JSON lines (split across miniapp & partner)
    for i in range(250):
        broken = f'{{"order_id": "BADJSON{i:04d}", "channel": "miniapp", "amount": 99.5, "broken": '
        if i % 2 == 0:
            miniapp_lines.append(broken)
        else:
            partner_lines.append(broken)
        rejected_counts["malformed_json"] += 1

    # 3b. 280 non-positive amounts
    for i in range(280):
        ch = CHANNELS[i % 4]
        bad_amt = Decimal("0.00") if i % 3 == 0 else Decimal(f"-{rng.randint(1, 500)}.{rng.randint(0, 99):02d}")
        dt_utc = base_utc + timedelta(seconds=rng.randint(3600, max_seconds))
        rec = {
            "order_id": f"BADAMT{i:05d}",
            "channel": ch,
            "user_id": f"U{rng.randint(10000, 99999)}",
            "amount_dec": bad_amt,
            "amount_str": f"{bad_amt:.2f}",
            "note": "金额异常",
        }
        add_record_to_channel(ch, rec, format_ts(dt_utc, 0))
        rejected_counts["invalid_amount"] += 1

    # 3c. 270 missing required fields
    for i in range(270):
        ch = CHANNELS[i % 4]
        dt_utc = base_utc + timedelta(seconds=rng.randint(3600, max_seconds))
        oid = "" if i % 3 == 0 else f"MISFLD{i:05d}"
        uid = "" if i % 3 == 1 else f"U{rng.randint(10000, 99999)}"
        ts_str = "" if i % 3 == 2 else format_ts(dt_utc, 0)
        rec = {
            "order_id": oid,
            "channel": ch,
            "user_id": uid,
            "amount_dec": Decimal("88.00"),
            "amount_str": "88.00",
            "note": "字段缺失",
        }
        add_record_to_channel(ch, rec, ts_str)
        rejected_counts["missing_field"] += 1

    # 3d. 260 invalid or out-of-range timestamps
    bad_ts_samples = [
        "2099-05-01T00:00:00Z",
        "2020-01-01T10:00:00Z",
        "not-a-timestamp",
        "2026-13-45T99:00:00Z",
    ]
    for i in range(260):
        ch = CHANNELS[i % 4]
        bad_ts = bad_ts_samples[i % len(bad_ts_samples)]
        rec = {
            "order_id": f"BADTS{i:05d}",
            "channel": ch,
            "user_id": f"U{rng.randint(10000, 99999)}",
            "amount_dec": Decimal("120.50"),
            "amount_str": "120.50",
            "note": "时间异常",
        }
        add_record_to_channel(ch, rec, bad_ts)
        rejected_counts["invalid_timestamp"] += 1

    # 3e. 240 non-numeric amount strings
    bad_amt_strs = ["N/A", "NaN", "free", "RMB199.00", "null"]
    for i in range(240):
        ch = CHANNELS[i % 4]
        dt_utc = base_utc + timedelta(seconds=rng.randint(3600, max_seconds))
        bad_str = bad_amt_strs[i % len(bad_amt_strs)]
        ts_str = format_ts(dt_utc, 0)
        if ch == "web":
            web_rows.append([f"NANAMT{i:05d}", ch, f"U{rng.randint(10000, 99999)}", bad_str, ts_str, "格式异常"])
        elif ch == "app":
            app_rows.append([f"NANAMT{i:05d}", ch, f"U{rng.randint(10000, 99999)}", bad_str, ts_str, "格式异常"])
        elif ch == "miniapp":
            miniapp_lines.append(
                json.dumps(
                    {
                        "order_id": f"NANAMT{i:05d}",
                        "channel": ch,
                        "user_id": f"U{rng.randint(10000, 99999)}",
                        "amount": bad_str,
                        "timestamp": ts_str,
                        "note": "格式异常",
                    },
                    ensure_ascii=False,
                )
            )
        else:
            partner_lines.append(
                json.dumps(
                    {
                        "order_id": f"NANAMT{i:05d}",
                        "channel": ch,
                        "user_id": f"U{rng.randint(10000, 99999)}",
                        "amount": bad_str,
                        "timestamp": ts_str,
                        "note": "格式异常",
                    },
                    ensure_ascii=False,
                )
            )
        rejected_counts["non_numeric_amount"] += 1

    # Shuffle rows/lines deterministically
    rng.shuffle(web_rows)
    rng.shuffle(app_rows)
    rng.shuffle(miniapp_lines)
    rng.shuffle(partner_lines)

    # Write web_orders_utf8.csv (UTF-8 with BOM)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["order_id", "channel", "user_id", "amount", "timestamp", "note"])
    w.writerows(web_rows)
    (RAW_DIR / "web_orders_utf8.csv").write_bytes(buf.getvalue().encode("utf-8-sig"))

    # Write app_orders_gbk.csv (GBK encoding)
    buf2 = io.StringIO()
    w2 = csv.writer(buf2, lineterminator="\n")
    w2.writerow(["order_id", "channel", "user_id", "amount", "timestamp", "note"])
    w2.writerows(app_rows)
    (RAW_DIR / "app_orders_gbk.csv").write_bytes(buf2.getvalue().encode("gbk"))

    # Write JSONL files
    (RAW_DIR / "miniapp_events.jsonl").write_text("\n".join(miniapp_lines) + "\n", encoding="utf-8")
    (RAW_DIR / "partner_feed.jsonl").write_text("\n".join(partner_lines) + "\n", encoding="utf-8")

    # Compute exact Ground Truth
    total_raw = len(web_rows) + len(app_rows) + len(miniapp_lines) + len(partner_lines)
    total_rejected = sum(rejected_counts.values())
    valid_before_dedup = n_unique_valid + n_duplicates

    gmv_total = Decimal("0.00")
    gmv_by_channel: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    gmv_by_month: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))

    for rec in canonical_orders.values():
        gmv_total += rec["amount_dec"]
        gmv_by_channel[rec["channel"]] += rec["amount_dec"]
        month = rec["ts_utc"][:7]
        gmv_by_month[month] += rec["amount_dec"]

    ground_truth = {
        "total_raw_records": total_raw,
        "valid_records_before_dedup": valid_before_dedup,
        "duplicate_dropped_count": n_duplicates,
        "final_clean_count": n_unique_valid,
        "rejected_count": total_rejected,
        "expected_rejected_categories": dict(rejected_counts),
        "total_gmv": r2(gmv_total),
        "gmv_by_channel": {k: r2(v) for k, v in sorted(gmv_by_channel.items())},
        "gmv_by_month": {k: r2(v) for k, v in sorted(gmv_by_month.items())},
        "spot_check_orders": {
            oid: {
                "channel": canonical_orders[oid]["channel"],
                "amount": float(canonical_orders[oid]["amount_dec"]),
                "timestamp": canonical_orders[oid]["ts_utc"],
            }
            for oid in sorted(dup_oids[:10])
        },
    }

    GT_PATH.parent.mkdir(parents=True, exist_ok=True)
    GT_PATH.write_text(json.dumps(ground_truth, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Generated {total_raw} raw records in {RAW_DIR}")
    print(f"Wrote ground truth to {GT_PATH}")


if __name__ == "__main__":
    generate()
