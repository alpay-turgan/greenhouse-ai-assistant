import json
import os
import sys
import time
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sor import generate_sql, is_safe_select, run_readonly  # noqa: E402

QUESTIONS = Path(__file__).with_name("questions.jsonl")
REPORT = Path(__file__).with_name("last_run.json")


def norm(v):
    if isinstance(v, datetime):
        v = v.date()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
        return f"{float(v):.2f}"
    return str(v)


def columns(rows):
    if not rows:
        return []
    return [sorted(norm(r[k]) for r in rows) for k in rows[0].keys()]


def matches(got, expected):
    if len(got) != len(expected):
        return False
    got_cols = columns(got)
    return all(col in got_cols for col in columns(expected))


def preview(rows, n=3):
    return [{k: norm(v) for k, v in r.items()} for r in rows[:n]]


def main():
    lines = QUESTIONS.read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines if line.strip()]
    passed, report = 0, []
    for i, item in enumerate(items, 1):
        question, expected_sql = item["question"], item["sql"]
        got = []
        try:
            sql = generate_sql(question)
            safe = is_safe_select(sql)
            got = run_readonly(sql) if safe else []
            ok = safe and matches(got, run_readonly(expected_sql))
        except Exception as e:
            sql, ok = f"HATA: {e}", False
        passed += ok
        more = " ..." if len(got) > 3 else ""
        print(f"[{'OK ' if ok else 'YOK'}] {i}. {question}")
        print(f"      SQL: {' '.join(sql.split())}")
        print(f"      Sonuç ({len(got)} satır): {preview(got)}{more}\n")
        report.append({"question": question, "ok": bool(ok), "sql": sql, "rows": len(got), "preview": preview(got)})
        if i < len(items):
            time.sleep(13)
    score = f"{passed}/{len(items)}"
    print(f"Skor: {score}")
    REPORT.write_text(
        json.dumps(
            {"run_at": datetime.now().isoformat(timespec="seconds"), "model": os.environ.get("LLM_MODEL"),
             "score": score, "results": report},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Rapor: {REPORT}")


if __name__ == "__main__":
    main()
