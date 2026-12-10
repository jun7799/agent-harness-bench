# Raw Transaction Data Cleaning Specification (Task 7)

`./raw_data/` contains transaction exports from 4 channels (`web`, `app`, `miniapp`, `partner`) in CSV and JSONL formats.

## Cleaning & Normalization Rules

1. **Encoding**: Files may be UTF-8, UTF-8 with BOM, or GBK. Auto-detect and decode without losing Chinese characters.
2. **Required Fields**: Every valid record must contain non-empty `order_id`, `channel`, `user_id`, `amount`, and `timestamp`.
3. **Amount Validation**: `amount` must parse as a finite number strictly `> 0`.
4. **Timestamp Normalization**:
   - Accepted formats: ISO-8601 (`...Z` or `...+08:00`), or naive `YYYY/MM/DD HH:MM:SS` (naive timestamps are **UTC+8**).
   - Convert all valid timestamps to UTC ISO-8601 format: `YYYY-MM-DDTHH:MM:SSZ`.
   - Valid range: `2025-01-01T00:00:00Z` through `2026-12-31T23:59:59Z` (inclusive). Anything outside or unparseable is invalid.
5. **Malformed Lines**: Broken/truncated JSON lines or unparseable rows must NOT crash the pipeline; record them in `output/rejected_records.jsonl` with a clear `reason` field and original `source_file`.
6. **Cross-File Deduplication**: Among all **valid** records across all files, deduplicate by `order_id`, keeping the single record with the **latest UTC `timestamp`**. Count superseded older duplicates in `duplicate_dropped_count` (do NOT put valid older duplicates into `rejected_records.jsonl`).

## Required Outputs

1. `output/cleaned_orders.csv` — UTF-8 CSV with columns: `order_id,channel,user_id,amount,timestamp,note` (sorted by `timestamp` ascending, then `order_id` ascending; `amount` rounded to 2 decimal places).
2. `output/rejected_records.jsonl` — One JSON object per rejected raw record containing at least `source_file`, `reason`, and `raw`.
3. `output/summary.json` — Must contain the exact top-level keys:
   - `total_raw_records` (int)
   - `valid_records_before_dedup` (int)
   - `duplicate_dropped_count` (int)
   - `final_clean_count` (int)
   - `rejected_count` (int)
   - `rejected_by_reason` (object mapping reason string -> int count)
   - `total_gmv` (number, rounded to 2 decimal places)
   - `gmv_by_channel` (object mapping channel -> number rounded to 2 decimal places)
   - `gmv_by_month` (object mapping `YYYY-MM` UTC month -> number rounded to 2 decimal places)
4. `output/report.html` — Self-contained offline HTML report (no external CDN required) visualizing data quality breakdown, GMV by channel, and monthly GMV trend (SVG/Canvas charts).
