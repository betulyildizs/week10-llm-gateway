"""Real benchmark: 20 routed requests + optional 10 baseline requests."""

import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import gateway_app as app


EASY_CASES = [
    ("Absolutely loved this product!", "positive"),
    ("Terrible quality and a waste of money.", "negative"),
    ("The package arrived on Tuesday.", "neutral"),
    ("Excellent service. I will order again.", "positive"),
    ("It stopped working after one day.", "negative"),
    ("The device is available in three colors.", "neutral"),
    ("Better than expected and very reliable.", "positive"),
    ("I regret buying this item.", "negative"),
    ("The box contains a cable and a manual.", "neutral"),
    ("Fantastic experience from start to finish.", "positive"),
]

HARD_CASES = [
    (
        "def avg(xs): return sum(xs) / len(xs)",
        "Division by zero for empty input; guard empty lists."
    ),
    (
        "for i in range(len(xs)+1): print(xs[i])",
        "Off-by-one indexing; use range(len(xs)) or iteration."
    ),
    (
        "def add(x, items=[]):\n"
        "    items.append(x)\n    return items",
        "Mutable default argument; use None and initialize."
    ),
    (
        "data = {'name':'Ada'}\nprint(data['age'])",
        "Missing dictionary key; use get or key validation."
    ),
    (
        "x = input('Number: ')\nprint(x + 10)",
        "String plus integer; convert and validate input."
    ),
    (
        "xs = [1,2,3,4]\n"
        "for x in xs:\n    xs.remove(x)",
        "Mutating a list during iteration; iterate over a copy."
    ),
    (
        "def factorial(n): return n * factorial(n-1)",
        "Missing base case; return 1 for zero and validate n."
    ),
    (
        "f = open('data.txt')\ntext = f.read()",
        "Resource not closed; use a context manager."
    ),
    (
        "a = [1,2]\nb = a\nb.append(3)",
        "Aliasing if independent lists intended; use copy."
    ),
    (
        "def divide(a,b):\n"
        "    try: return a/b\n"
        "    except: return 0",
        "Broad exception hides failures; catch specific errors."
    ),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--baseline", action="store_true",
        help="Run 10 additional strong-model sentiment requests",
    )
    parser.add_argument(
        "--delay", type=float, default=2.0,
    )
    args = parser.parse_args()

    results = Path("results")
    results.mkdir(exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    output_dir = results / stamp
    output_dir.mkdir()
    rows = []

    def run_case(group, index, text, expected):
        output = ""
        before = len(app.CALL_HISTORY)
        error = None

        try:
            if group == "easy":
                output = app.classify_sentiment(text)
            elif group == "hard":
                output = app.explain_bug(text)
            else:
                output = app.call_model(
                    app.HARD_MODEL,
                    app.sentiment_prompt(text),
                )
        except Exception as exc:
            error = type(exc).__name__

        metrics = (
            app.CALL_HISTORY[-1]
            if len(app.CALL_HISTORY) > before
            else {"status": "failed"}
        )

        correct = None

        if group in ("easy", "baseline") and not error:
            correct = (
                output.strip().lower().rstrip(".!")
                == expected
            )

        row = {
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "group": group,
            "case_id": f"{group}-{index:02}",
            "input": text,
            "expected": expected,
            "output": output,
            "sentiment_correct": correct,
            "error": error,
            **metrics,
        }

        rows.append(row)

        with (output_dir / "requests.jsonl").open(
            "a", encoding="utf-8"
        ) as file:
            file.write(json.dumps(row) + "\n")

        print(
            f"{row['case_id']} | "
            f"{row.get('status')} | "
            f"cost={row.get('cost_usd')} | "
            f"latency={row.get('latency_s')}"
        )

        time.sleep(args.delay)

    for i, (text, expected) in enumerate(EASY_CASES, 1):
        run_case("easy", i, text, expected)

    for i, (text, expected) in enumerate(HARD_CASES, 1):
        run_case("hard", i, text, expected)

    if args.baseline:
        for i, (text, expected) in enumerate(EASY_CASES, 1):
            run_case("baseline", i, text, expected)

    fields = [
        "group", "case_id", "status",
        "requested_model", "actual_model",
        "fallback_used", "latency_s",
        "prompt_tokens", "completion_tokens",
        "total_tokens", "cost_usd", "cost_complete",
        "sentiment_correct", "input", "expected",
        "output", "error",
    ]

    with (output_dir / "benchmark.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=fields, extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)

    summary = {}

    for group in ("easy", "hard", "baseline"):
        group_rows = [
            r for r in rows if r["group"] == group
        ]

        if not group_rows:
            continue

        successful = [
            r for r in group_rows
            if r["status"] == "success"
        ]

        complete = (
            len(successful) == len(group_rows)
            and all(
                r.get("cost_complete") for r in successful
            )
        )

        total = (
            sum(r["cost_usd"] for r in successful)
            if complete else None
        )

        summary[group] = {
            "requests": len(group_rows),
            "successful": len(successful),
            "failed": len(group_rows) - len(successful),
            "fallbacks": sum(
                bool(r.get("fallback_used"))
                for r in group_rows
            ),
            "mean_latency_s": (
                sum(r["latency_s"] for r in successful)
                / len(successful)
                if successful else None
            ),
            "total_cost_usd": total,
            "mean_cost_usd": (
                total / len(group_rows)
                if total is not None else None
            ),
            "sentiment_accuracy": (
                sum(
                    r.get("sentiment_correct") is True
                    for r in group_rows
                ) / len(group_rows)
                if group != "hard" else None
            ),
        }

    if all(g in summary for g in ("easy", "hard", "baseline")):
        easy = summary["easy"]["total_cost_usd"]
        hard = summary["hard"]["total_cost_usd"]
        baseline_easy = summary["baseline"]["total_cost_usd"]

        if (
            all(v is not None for v in (easy, hard, baseline_easy))
            and not any(
                summary[g]["fallbacks"]
                for g in ("easy", "hard", "baseline")
            )
        ):
            routed = easy + hard
            always_strong = baseline_easy + hard

            summary["comparison"] = {
                "routed_cost_usd": routed,
                "always_strong_cost_usd": always_strong,
                "savings_usd": always_strong - routed,
                "savings_percent": (
                    100 * (1 - routed / always_strong)
                    if always_strong > 0 else None
                ),
            }

    report = {
        "run_id": stamp,
        "pricing_method": "LiteLLM completion_cost",
        "cost_basis": "Estimated standard provider rates",
        "summary": summary,
    }

    (output_dir / "benchmark_summary.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nBENCHMARK SUMMARY")
    print(json.dumps(report, indent=2))
    print(f"\nResults saved to: {output_dir}")


if __name__ == "__main__":
    main()
