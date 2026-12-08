"""Empirical time-complexity benchmarks for Campus Thrift.

Run from the project folder:   python -m benchmarks.benchmark
Writes benchmarks/results.csv, benchmarks/summary.json, and benchmarks/chart_*.png
"""
import csv
import heapq
import json
import os
import platform
import random
import statistics
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta

import numpy as np

from campus_thrift import config
config.PBKDF2_ITERATIONS = 1000                      # irrelevant to what we measure, keeps setup fast

from campus_thrift.domain.enums import Category, ItemType, RequestStatus
from campus_thrift.domain.items import ItemFactory
from campus_thrift.domain.search import SearchCriteria
from campus_thrift.repositories.database import Database
from campus_thrift.repositories.sqlite_repositories import (
    SqliteItemRepository, SqliteNotificationRepository, SqliteRequestRepository, SqliteUserRepository)
from campus_thrift.services.matching_service import MatchingService
from campus_thrift.services.notification_service import NotificationService
from campus_thrift.services.request_service import RequestService
from campus_thrift.services.search_service import SearchService

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = [1_000, 5_000, 10_000, 25_000, 50_000, 100_000]
RNG = random.Random(2026)
VOCAB = [f"w{i:03d}" for i in range(200)]
PLACES = [f"place{i}" for i in range(20)]
CATS = [c.value for c in Category]
STATUS_BY_TYPE = {"LOST": ["Open"] * 9 + ["Closed"], "FOUND": ["Available"] * 8 + ["Reserved", "Claimed"],
                  "SECONDHAND": ["Available"] * 8 + ["Reserved", "Sold"]}
ROWS = []                                            # (experiment, n, seconds)


def timeit(fn, repeats=5):
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - start)
    return statistics.median(samples)


def record(experiment, n, seconds):
    ROWS.append((experiment, n, seconds))
    print(f"  {experiment:<28} n={n:>7,}  {seconds * 1000:10.3f} ms", flush=True)


def build_database(n_items, n_users=50):
    db = Database()
    users = [(f"STU-{i:04d}", "STUDENT", f"User {i}", f"u{i}@sfbu.edu", "x", "00", "Active")
             for i in range(1, n_users + 1)]
    db.execute("BEGIN")
    db._conn.executemany("INSERT INTO users VALUES (?,?,?,?,?,?,?)", users)
    base = datetime(2026, 9, 1)
    rows = []
    for i in range(n_items):
        kind = RNG.choice(["LOST", "FOUND", "SECONDHAND"])
        status = RNG.choice(STATUS_BY_TYPE[kind])
        prefix = {"LOST": "LST", "FOUND": "FND", "SECONDHAND": "SEC"}[kind]
        words = RNG.sample(VOCAB, 3)
        secondhand = kind == "SECONDHAND"
        rows.append((f"{prefix}-{i + 1:06d}", kind, f"STU-{RNG.randint(1, n_users):04d}",
                     f"{words[0]} {words[1]}", RNG.choice(CATS), "", ", ".join(words),
                     RNG.choice(PLACES), (date(2026, 9, 1) + timedelta(days=RNG.randint(0, 80))).isoformat(),
                     status, "Good" if secondhand else None, round(RNG.uniform(1, 100), 2) if secondhand else None,
                     (base + timedelta(seconds=i)).isoformat()))
    db._conn.executemany("INSERT INTO items VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    db.execute("COMMIT")
    return db


def tokens(item):
    return set(item.keywords) | set(item.title.lower().split())


class CountingNotifier:
    def __init__(self):
        self.count = 0

    def notify(self, *args, **kwargs):
        self.count += 1


# --------------------------------------------------------------------- experiments
def exp_search_and_matching():
    print("\n[1] Search, matching, reverse matching, inverted index  (vs number of items n)")
    for n in SIZES:
        db = build_database(n)
        items = SqliteItemRepository(db)
        search = SearchService(items)
        crit = SearchCriteria(keyword="w017")
        repeats = 3 if n >= 50_000 else 5

        record("search total", n, timeit(lambda: search.search(crit), repeats))
        record("search: load items", n, timeit(items.find_searchable, repeats))
        loaded = items.find_searchable()
        record("search: filter", n, timeit(lambda: [i for i in loaded if i.matches(crit)], repeats))
        hits = [i for i in loaded if i.matches(crit)]
        pattern = "%w017%"

        def sql_search():
            rows = db.query(
                "SELECT * FROM items WHERE status != 'Removed' AND (lower(title) LIKE ? OR "
                "lower(description) LIKE ? OR lower(keywords) LIKE ? OR lower(category) LIKE ? "
                "OR lower(location) LIKE ?)", (pattern,) * 5)
            found = [SqliteItemRepository._to_item(r) for r in rows]
            found.sort(key=lambda i: (i.matching_fields(crit), i.created_at), reverse=True)
            return found

        record("search (SQL filter)", n, timeit(sql_search, repeats))
        record("search: sort hits", n, timeit(
            lambda: sorted(hits, key=lambda i: (i.matching_fields(crit), i.created_at), reverse=True), repeats))

        lost = ItemFactory.create(ItemType.LOST, "LST-X", "STU-0001", "Test", "Electronics", "",
                                  "w001, w002, w003", "place3", date(2026, 11, 1))
        matcher = MatchingService(items, CountingNotifier())
        record("matching (top 10)", n, timeit(lambda: matcher.find_matches(lost), repeats))

        found = ItemFactory.create(ItemType.FOUND, "FND-X", "STU-0001", "Test", "Electronics", "",
                                   "w001, w002, w003", "place3", date(2026, 11, 1))
        record("reverse matching", n, timeit(lambda: matcher.notify_possible_owners(found), repeats))

        # inverted index: build once, then answer keyword queries by dictionary lookup
        def build():
            index = defaultdict(list)
            for item in loaded:
                for word in tokens(item):
                    index[word].append(item)
            return index

        record("index build", n, timeit(build, 3))
        index = build()
        record("index query", n, timeit(lambda: [i for i in index.get("w017", [])
                                                 if i.status.value != "Removed"], 20))
        record("scan query (in memory)", n, timeit(lambda: [i for i in loaded if "w017" in tokens(i)], repeats))
        db.close()


def exp_email_lookup():
    print("\n[2] Account lookup by email: indexed query vs scanning every account  (vs number of users)")
    for n in SIZES:
        db = Database()
        db.execute("BEGIN")
        db._conn.executemany("INSERT INTO users VALUES (?,?,?,?,?,?,?)",
                             [(f"STU-{i:06d}", "STUDENT", f"U{i}", f"u{i}@sfbu.edu", "x", "00", "Active")
                              for i in range(1, n + 1)])
        db.execute("COMMIT")
        users = SqliteUserRepository(db)
        targets = [f"u{RNG.randint(1, n)}@sfbu.edu" for _ in range(50)]
        record("email lookup (indexed)", n, timeit(lambda: [users.find_by_email(t) for t in targets], 5) / 50)
        target = targets[0]
        record("email lookup (full scan)", n, timeit(
            lambda: [u for u in users.list_all() if u.email == target], 3 if n >= 50_000 else 5))
        db.close()


def exp_accept_vs_pending():
    print("\n[3] Accepting a request: cost grows with the other Pending requests (r)")
    for r in [10, 100, 500, 1000, 2000, 5000]:
        samples = []
        for _ in range(3):
            db = build_database(0, 5)
            users, items = SqliteUserRepository(db), SqliteItemRepository(db)
            requests, notes = SqliteRequestRepository(db), SqliteNotificationRepository(db)
            owner = users.find_by_id("STU-0001")
            found = ItemFactory.create(ItemType.FOUND, "FND-000001", "STU-0001", "Wallet", "Keys", "", "", "Gym")
            items.add(found)
            now = datetime.now().isoformat()
            db.execute("BEGIN")
            db._conn.executemany(
                "INSERT INTO requests VALUES (?,?,?,?,?,?,?,?,?,?)",
                [(f"CLM-{i:06d}", "CLAIM", f"STU-{2 + i % 4:04d}", "FND-000001", "Pending", "proof", "", "", now, now)
                 for i in range(r)])
            db.execute("COMMIT")
            service = RequestService(db, requests, items)
            service.subscribe(NotificationService(notes))
            start = time.perf_counter()
            service.accept(owner, "CLM-000000", "Gym", "2pm")
            samples.append(time.perf_counter() - start)
            db.close()
        record("accept request", r, statistics.median(samples))


def exp_top_k():
    print("\n[4] Choosing the top 10 of m scored candidates: heap vs full sort (vs m)")
    for m in [1_000, 10_000, 100_000, 1_000_000]:
        scores = [(RNG.randint(0, 20), i) for i in range(m)]
        record("top 10: heapq.nlargest", m, timeit(lambda: heapq.nlargest(10, scores), 5))
        record("top 10: sorted()[:10]", m, timeit(lambda: sorted(scores, reverse=True)[:10], 3))


# --------------------------------------------------------------------- reporting
def slope(experiment):
    points = [(n, s) for e, n, s in ROWS if e == experiment and n > 0 and s > 0]
    if len(points) < 3:
        return None
    xs = np.log10([p[0] for p in points])
    ys = np.log10([p[1] for p in points])
    return float(np.polyfit(xs, ys, 1)[0])


def series(experiment):
    pts = sorted((n, s) for e, n, s in ROWS if e == experiment)
    return [p[0] for p in pts], [p[1] * 1000 for p in pts]


def charts():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def draw(name, title, curves, xlabel, log=True):
        fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
        for label, experiment in curves:
            x, y = series(experiment)
            k = slope(experiment)
            ax.plot(x, y, marker="o", label=f"{label} (slope {k:.2f})" if k is not None else label)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("time (ms)")
        ax.set_title(title)
        if log:
            ax.set_xscale("log")
            ax.set_yscale("log")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(os.path.join(HERE, name))
        plt.close(fig)

    draw("chart_search.png", "Keyword search vs number of items (log-log)",
         [("load all, filter in Python (current)", "search total"), ("  of which: load + build objects", "search: load items"),
          ("  of which: filter", "search: filter"), ("  of which: sort hits", "search: sort hits"),
          ("filter inside SQLite (improved)", "search (SQL filter)")], "items n")
    draw("chart_matching.png", "Matching and reverse matching vs number of items (log-log)",
         [("match suggestions (top 10)", "matching (top 10)"), ("reverse matching", "reverse matching")], "items n")
    draw("chart_email.png", "Account lookup: indexed vs full scan (log-log)",
         [("indexed (B-tree)", "email lookup (indexed)"), ("full scan", "email lookup (full scan)")], "users n")
    draw("chart_accept.png", "Accepting a request vs other Pending requests (log-log)",
         [("accept request", "accept request")], "pending requests r")
    draw("chart_topk.png", "Top 10 of m candidates: heap vs full sort (log-log)",
         [("heapq.nlargest(10)", "top 10: heapq.nlargest"), ("sorted()[:10]", "top 10: sorted()[:10]")], "candidates m")
    draw("chart_index.png", "Keyword query: scan vs inverted index (log-log)",
         [("scan every item", "scan query (in memory)"), ("inverted index lookup", "index query"),
          ("index build (one time)", "index build")], "items n")


def main():
    print(f"Python {platform.python_version()} on {platform.system()} {platform.machine()}")
    exp_search_and_matching()
    exp_email_lookup()
    exp_accept_vs_pending()
    exp_top_k()
    with open(os.path.join(HERE, "results.csv"), "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["experiment", "n", "seconds"])
        writer.writerows(ROWS)
    experiments = sorted({e for e, _, _ in ROWS})
    summary = {"python": platform.python_version(), "machine": f"{platform.system()} {platform.machine()}",
               "sizes": SIZES, "slopes": {e: slope(e) for e in experiments}}
    with open(os.path.join(HERE, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    charts()
    print("\nEmpirical log-log slopes (about 1.0 means linear growth, 0 means constant, ~log means near 0):")
    for e in experiments:
        k = summary["slopes"][e]
        print(f"  {e:<28} {k:.2f}" if k is not None else f"  {e:<28} n/a")


if __name__ == "__main__":
    main()
