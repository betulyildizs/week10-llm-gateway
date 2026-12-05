"""Week 10 - Task-aware LLM gateway."""

import os
import time
import litellm

EASY_MODEL = os.getenv(
    "EASY_MODEL", "gemini/gemini-3.1-flash-lite"
)
HARD_MODEL = os.getenv(
    "HARD_MODEL", "gemini/gemini-3.5-flash"
)
FALLBACK_MODEL = os.getenv(
    "FALLBACK_MODEL", "gemini/gemini-3.5-flash-lite"
)

TIMEOUT = 30
CALL_HISTORY = []


def call_model(model: str, prompt: str) -> str:
    """Single gateway for model calls and bounded fallback."""
    started = time.perf_counter()
    attempts = []

    candidates = list(dict.fromkeys([model, FALLBACK_MODEL]))

    for candidate in candidates:
        attempt_started = time.perf_counter()

        try:
            response = litellm.completion(
                model=candidate,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                timeout=TIMEOUT,
                num_retries=0,
            )

            content = response.choices[0].message.content

            if not content or not content.strip():
                raise ValueError("Empty model response")

        except Exception as exc:
            attempts.append({
                "model": candidate,
                "status": "failed",
                "error": type(exc).__name__,
                "latency_s": time.perf_counter() - attempt_started,
                "cost_usd": None,
            })

            print(
                f"[gateway] {candidate} failed: "
                f"{type(exc).__name__}"
            )
            continue

        try:
            cost = float(litellm.completion_cost(
                completion_response=response
            ))
        except Exception:
            cost = None

        usage = response.usage

        attempts.append({
            "model": candidate,
            "status": "success",
            "latency_s": time.perf_counter() - attempt_started,
            "cost_usd": cost,
        })

        record = {
            "requested_model": model,
            "actual_model": candidate,
            "fallback_used": candidate != model,
            "latency_s": time.perf_counter() - started,
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
            "cost_usd": cost,
            "cost_complete": len(attempts) == 1 and cost is not None,
            "status": "success",
            "attempts": attempts,
        }

        CALL_HISTORY.append(record)
        return content.strip()

    CALL_HISTORY.append({
        "requested_model": model,
        "actual_model": None,
        "fallback_used": len(attempts) > 1,
        "latency_s": time.perf_counter() - started,
        "cost_usd": None,
        "cost_complete": False,
        "status": "failed",
        "attempts": attempts,
    })

    raise RuntimeError("All gateway attempts failed")


def route(task: str, prompt: str) -> str:
    """Select a model according to task difficulty."""
    models = {
        "easy": EASY_MODEL,
        "hard": HARD_MODEL,
    }

    if task not in models:
        raise ValueError(f"Unknown task: {task}")

    output = call_model(models[task], prompt)
    result = CALL_HISTORY[-1]

    print(
        f"[{task}] "
        f"model={result['actual_model']} "
        f"latency={result['latency_s']:.3f}s "
        f"cost=${result['cost_usd']} "
        f"fallback={result['fallback_used']}"
    )

    return output


def sentiment_prompt(review: str) -> str:
    return (
        "Reply with one word "
        "(positive/negative/neutral): "
        f"{review}"
    )


def bug_prompt(code: str) -> str:
    return (
        "Explain the bug in this code and suggest a fix. "
        "Use at most 100 words.\n"
        f"{code}"
    )


def classify_sentiment(review: str) -> str:
    return route("easy", sentiment_prompt(review))


def explain_bug(code: str) -> str:
    return route("hard", bug_prompt(code))


if __name__ == "__main__":
    print(classify_sentiment(
        "This product totally changed my morning routine!"
    ))
    print(explain_bug(
        "def avg(xs): return sum(xs) / len(xs)  # crashes on []"
    ))
