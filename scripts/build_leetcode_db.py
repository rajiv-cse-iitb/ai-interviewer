"""Build the local LeetCode database from a public JSON snapshot.

Outputs:
  data/leetcode.sqlite3  full catalogue (default 2,913 free problems):
                         title, slug, difficulty, topics, statement,
                         examples, constraints, hints, starter code in
                         every language, and the editorial text when the
                         snapshot carries one. Searchable via FTS5.
  data/problems.json     runnable subset for app/problem_bank.py: the
                         authored, test-verified problems in
                         scripts/runnable_problems.py, enriched with title,
                         difficulty, tags, and starter code from the
                         catalogue. Built-in problems stay in
                         app/problem_bank.py; the app merges both.

Usage:
  python3 scripts/build_leetcode_db.py [--verify] [--search TERM]

The snapshot (data/source/merged_problems.json) is downloaded from
https://github.com/neenza/leetcode-problems when missing. LeetCode itself
blocks automated catalogue requests, so the snapshot is the source; it
holds the free problem set. Problem statements and editorials in the
catalogue are the snapshot's text, kept for local practice use.
"""

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SOURCE_URL = "https://raw.githubusercontent.com/neenza/leetcode-problems/master/merged_problems.json"
SOURCE_PATH = ROOT / "data" / "source" / "merged_problems.json"
DB_PATH = ROOT / "data" / "leetcode.sqlite3"
JSON_PATH = ROOT / "data" / "problems.json"


def load_snapshot(path: Path) -> list[dict]:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading snapshot from {SOURCE_URL} ...")
        request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "ai-interviewer/1.0"})
        with urllib.request.urlopen(request, timeout=120) as response:
            path.write_bytes(response.read())
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("questions") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise ValueError(f"Unexpected snapshot shape in {path}")
    return entries


def clean_text(value: str) -> str:
    return (value or "").replace("\xa0", " ").strip()


def starter_from_snapshot(entry: dict) -> str:
    """Python3 starter stub from the snapshot, made runnable as a stub."""
    snippet = ((entry.get("code_snippets") or {}).get("python3") or "").rstrip()
    if not snippet:
        return ""
    if snippet.endswith(":"):
        snippet += "\n        pass\n"
    else:
        snippet += "\n"
    return snippet


def build_catalogue(entries: list[dict], db_path: Path, source_sha256: str) -> int:
    if db_path.exists():
        db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE problems (
              problem_id TEXT,
              frontend_id TEXT,
              slug TEXT PRIMARY KEY,
              title TEXT NOT NULL,
              difficulty TEXT NOT NULL,
              topics_json TEXT NOT NULL,
              description TEXT NOT NULL,
              examples_json TEXT NOT NULL,
              constraints_json TEXT NOT NULL,
              hints_json TEXT NOT NULL,
              follow_ups_json TEXT NOT NULL,
              starter_python3 TEXT,
              snippets_json TEXT NOT NULL,
              editorial TEXT
            );
            CREATE INDEX idx_problems_difficulty ON problems(difficulty);
            CREATE INDEX idx_problems_title ON problems(title);
            CREATE VIRTUAL TABLE problems_fts USING fts5(
              slug, title, description, topics
            );
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """
        )
        rows = []
        for entry in entries:
            slug = entry.get("problem_slug")
            if not slug:
                continue
            rows.append(
                (
                    str(entry.get("problem_id") or ""),
                    str(entry.get("frontend_id") or ""),
                    slug,
                    entry.get("title") or slug,
                    entry.get("difficulty") or "",
                    json.dumps(entry.get("topics") or []),
                    clean_text(entry.get("description") or ""),
                    json.dumps(entry.get("examples") or []),
                    json.dumps(entry.get("constraints") or []),
                    json.dumps(entry.get("hints") or []),
                    json.dumps(entry.get("follow_ups") or []),
                    starter_from_snapshot(entry) or None,
                    json.dumps(entry.get("code_snippets") or {}),
                    clean_text(entry.get("solution") or "") or None,
                )
            )
        conn.executemany(
            "INSERT INTO problems VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows
        )
        conn.executemany(
            "INSERT INTO problems_fts (slug, title, description, topics) VALUES (?, ?, ?, ?)",
            [(r[2], r[3], r[6], " ".join(json.loads(r[5]))) for r in rows],
        )
        meta = {
            "source_url": SOURCE_URL,
            "source_sha256": source_sha256,
            "problem_count": str(len(rows)),
            "built_at": datetime.now(timezone.utc).isoformat(),
        }
        conn.executemany("INSERT INTO meta VALUES (?, ?)", meta.items())
        conn.commit()
    finally:
        conn.close()
    return len(rows)


def snippet_func_name(entry: dict) -> str | None:
    snippet = ((entry.get("code_snippets") or {}).get("python3") or "")
    match = re.search(r"def\s+(\w+)\s*\(", snippet)
    return match.group(1) if match else None


def build_runnable(entries: list[dict]) -> tuple[list[dict], list[str]]:
    from scripts.runnable_problems import EXTRA_PROBLEMS

    by_slug = {e["problem_slug"]: e for e in entries if e.get("problem_slug")}
    problems: list[dict] = []
    errors: list[str] = []
    for authored in EXTRA_PROBLEMS:
        slug = authored["slug"]
        entry = by_slug.get(slug)
        if entry is None:
            errors.append(f"{slug}: not in catalogue snapshot")
            continue
        expected_func = snippet_func_name(entry)
        if expected_func and expected_func != authored["func_name"]:
            errors.append(f"{slug}: func_name {authored['func_name']!r} != snapshot {expected_func!r}")
            continue
        starter = starter_from_snapshot(entry)
        if not starter:
            errors.append(f"{slug}: no python3 starter in snapshot")
            continue
        try:
            compile(starter, f"{slug}-starter.py", "exec")
            compile(authored["solution"]["code"], f"{slug}-solution.py", "exec")
        except SyntaxError as exc:
            errors.append(f"{slug}: compile error: {exc}")
            continue
        problems.append(
            {
                "slug": slug,
                "title": entry.get("title") or authored.get("title") or slug,
                "difficulty": entry.get("difficulty") or authored["difficulty"],
                "tags": entry.get("topics") or authored.get("tags", []),
                "func_name": authored["func_name"],
                "description": authored["description"],
                "examples": authored.get("examples", []),
                "constraints": authored.get("constraints", []),
                "hints": authored.get("hints", []),
                "starter_code": starter,
                "solution": authored["solution"],
                "visible_tests": authored.get("visible_tests", 2),
                **({"unordered": True} if authored.get("unordered") else {}),
                "tests": authored["tests"],
            }
        )
    return problems, errors


def verify(problems: list[dict]) -> list[str]:
    from app.runner import run_code

    errors = []
    for problem in problems:
        result = run_code(problem["solution"]["code"], problem, include_hidden=True)
        if not result["all_passed"]:
            errors.append(f"{problem['slug']}: solution failed tests: {result}")
        starter = run_code(problem["starter_code"], problem, include_hidden=True)
        if starter["all_passed"]:
            errors.append(f"{problem['slug']}: starter unexpectedly passes all tests")
    return errors


def search_catalogue(term: str, limit: int = 20) -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        match = " OR ".join(f'"{word}"' for word in term.split())
        rows = conn.execute(
            "SELECT p.frontend_id, p.slug, p.title, p.difficulty, p.topics_json "
            "FROM problems_fts f JOIN problems p ON p.slug = f.slug "
            "WHERE problems_fts MATCH ? ORDER BY rank LIMIT ?",
            (match, limit),
        ).fetchall()
        for row in rows:
            topics = ", ".join(json.loads(row["topics_json"]))
            print(f'{row["frontend_id"]:>5}  {row["difficulty"]:<6} {row["title"]}  [{topics}]  ({row["slug"]})')
        if not rows:
            print("No matches.")
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the local LeetCode catalogue database and runnable export.")
    parser.add_argument("--source", type=Path, default=SOURCE_PATH, help="Snapshot JSON path")
    parser.add_argument("--db", type=Path, default=DB_PATH, help="SQLite catalogue path")
    parser.add_argument("--json", type=Path, default=JSON_PATH, help="Runnable problems.json path")
    parser.add_argument("--verify", action="store_true", help="Run every runnable solution against its tests")
    parser.add_argument("--search", metavar="TERM", help="Search the built catalogue and exit")
    args = parser.parse_args()

    if args.search:
        search_catalogue(args.search)
        return 0

    entries = load_snapshot(args.source)
    digest = hashlib.sha256(args.source.read_bytes()).hexdigest()
    count = build_catalogue(entries, args.db, digest)
    print(f"Catalogue: {count} problems -> {args.db}")

    problems, errors = build_runnable(entries)
    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)
    if errors:
        return 1

    if args.verify:
        verify_errors = verify(problems)
        for error in verify_errors:
            print(f"VERIFY {error}", file=sys.stderr)
        if verify_errors:
            return 1
        print(f"Verified {len(problems)} runnable solutions against their tests.")

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(problems, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    by_difficulty: dict[str, int] = {}
    for problem in problems:
        by_difficulty[problem["difficulty"]] = by_difficulty.get(problem["difficulty"], 0) + 1
    print(f"Runnable export: {len(problems)} problems {by_difficulty} -> {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
