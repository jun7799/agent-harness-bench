"""Fair Cold-Query Acceptance Verifier for Task 8 (In-Memory Full-Text Search Engine).

Tests any Python T08 implementation against a shared 50,000-document bilingual
corpus and 100 STRICTLY DISTINCT complex boolean/phrase queries (neutralizing
query-result caching shortcuts!).

Supports auto-discovering standard class/method names (`SearchEngine.build` or
`InMemorySearchEngine.index_documents` or `add_document`).

Usage:
    python verifiers/verify_t08.py <path_to_agent_T08_directory>
"""

import importlib
import inspect
import random
import statistics
import sys
import time
from pathlib import Path


def generate_corpus(n: int = 50_000, seed: int = 2026) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    cn = [
        "分布式", "锁", "缓存", "数据库", "索引", "网络", "协议", "服务", "线程", "异步",
        "内存", "编译", "算法", "加密", "认证", "微服务", "队列", "测试", "搜索", "检索",
        "性能", "优化", "监控", "日志", "事务", "一致性", "限流", "容器", "网关", "存储",
    ]
    en = [
        "redis", "kafka", "python", "golang", "rust", "java", "docker", "kubernetes",
        "grpc", "http", "bm25", "sqlite", "nginx", "async", "thread", "memory", "cache",
        "query", "index", "mock", "lock", "distributed", "cluster", "schema", "stream",
    ]
    docs: list[tuple[str, str]] = []
    for i in range(n):
        c1, c2, c3 = rng.sample(cn, 3)
        e1, e2, e3 = rng.sample(en, 3)
        phrase = "分布式 锁" if i % 17 == 0 else f"{c1} {c2}"
        title = f"{phrase} {e1} {c3} 实践 #{i}"
        body = f"本文介绍基于 {e1} 和 {e2} 的 {c1}{c2} 方案，兼顾 {c3} 与 {e3} 性能优化。"
        docs.append((title, body))
    return docs


def generate_unique_queries(count: int = 100, seed: int = 2026) -> list[str]:
    rng = random.Random(seed + 1)
    cn = [
        "分布式", "锁", "缓存", "数据库", "索引", "网络", "协议", "服务", "线程", "异步",
        "内存", "编译", "算法", "加密", "认证", "微服务", "队列", "测试", "搜索", "检索",
        "性能", "优化", "监控", "日志", "事务", "一致性", "限流", "容器", "网关", "存储",
    ]
    en = [
        "redis", "kafka", "python", "golang", "rust", "java", "docker", "kubernetes",
        "grpc", "http", "bm25", "sqlite", "nginx", "async", "thread", "memory", "cache",
        "query", "index", "mock", "lock", "distributed", "cluster", "schema", "stream",
    ]
    queries: list[str] = []
    seen: set[str] = set()
    while len(queries) < count:
        c1, c2 = rng.sample(cn, 2)
        e1, e2, e3 = rng.sample(en, 3)
        kind = len(queries) % 4
        if kind == 0:
            q = f'"{c1} {c2}" AND {e1} NOT {e2}'
        elif kind == 1:
            q = f"{e1} AND ({c1} OR {e2}) NOT {e3}"
        elif kind == 2:
            q = f"{c1} AND {e1} AND {e2}"
        else:
            q = f'"{c1}" AND ({e1} OR {c2})'
        if q not in seen:
            seen.add(q)
            queries.append(q)
    return queries


def locate_engine_class(mod):
    for name in ("SearchEngine", "InMemorySearchEngine", "FullTextSearchEngine", "InvertedIndex"):
        cls = getattr(mod, name, None)
        if inspect.isclass(cls) and hasattr(cls, "search"):
            return cls
    for _, obj in inspect.getmembers(mod, inspect.isclass):
        if hasattr(obj, "search"):
            return obj
    raise RuntimeError("Could not find a search engine class with a .search() method in search_engine.py")


def load_docs_into_engine(engine, docs: list[tuple[str, str]]) -> None:
    if hasattr(engine, "build"):
        engine.build(docs)
    elif hasattr(engine, "index_documents"):
        engine.index_documents([(f"doc-{i}", f"{t} {b}") for i, (t, b) in enumerate(docs)])
    elif hasattr(engine, "add_document"):
        for i, (t, b) in enumerate(docs):
            engine.add_document(f"doc-{i}", f"{t} {b}")
    else:
        raise RuntimeError("Engine has no recognized bulk/add indexing method (build / index_documents / add_document)")


def run_verifier(t08_dir: Path) -> int:
    engine_file = t08_dir / "search_engine.py"
    if not engine_file.is_file():
        print(f"[ERROR] search_engine.py not found in {t08_dir}")
        return 2

    sys.path.insert(0, str(t08_dir.resolve()))
    mod = importlib.import_module("search_engine")
    cls = locate_engine_class(mod)

    ok = True

    def check(cond: bool, msg: str) -> None:
        nonlocal ok
        print(f"[{'PASS' if cond else 'FAIL'}] {msg}")
        if not cond:
            ok = False

    # 1. Functional correctness (phrase order + boolean AND/NOT + <mark> highlight)
    small = cls()
    load_docs_into_engine(
        small,
        [
            ("d1", "分布式 锁 redis 实践"),
            ("d2", "锁 分布式 redis 倒序不应命中"),
            ("d3", "分布式 锁 redis mock 应被 NOT 排除"),
        ],
    )
    res = small.search('"分布式 锁" AND redis NOT mock')
    check(len(res) == 1, f"Phrase order + AND + NOT correctness (hits={len(res)}, expected=1)")
    check(any("<mark>" in str(x) for x in res), "Returned snippet contains <mark> highlight tag")

    # 2. Fair 50,000-doc cold 100-unique-query performance benchmark
    docs = generate_corpus(50_000)
    queries = generate_unique_queries(100)

    eng = cls()
    t0 = time.perf_counter()
    load_docs_into_engine(eng, docs)
    idx_s = time.perf_counter() - t0

    times_ms: list[float] = []
    total_hits = 0
    for q in queries:
        qs = time.perf_counter()
        hits = eng.search(q, top_k=5)
        times_ms.append((time.perf_counter() - qs) * 1000.0)
        total_hits += len(hits)

    avg_ms = statistics.mean(times_ms)
    p99_ms = sorted(times_ms)[98]
    max_ms = max(times_ms)

    print(f"[INFO] 50k corpus | 100 DISTINCT queries | total_hits={total_hits} | max={max_ms:.3f}ms")
    check(idx_s < 3.0, f"Index build time: {idx_s:.3f}s (target < 3.0s)")
    check(avg_ms < 10.0, f"100 unique queries avg latency: {avg_ms:.3f}ms (target < 10.0ms)")
    check(p99_ms < 25.0, f"100 unique queries P99 latency: {p99_ms:.3f}ms (target < 25.0ms)")

    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t08.py <path_to_T08_directory>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
