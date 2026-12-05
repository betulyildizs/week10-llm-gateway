import time
import litellm

models = [
    "gemini/gemini-3.5-flash-lite",
    "gemini/gemini-3.5-flash",
    "gemini/gemini-3.1-flash-lite",
]

for model in models:
    started = time.perf_counter()
    try:
        response = litellm.completion(
            model=model,
            messages=[
                {"role": "user", "content": "Reply with one word: OK"}
            ],
            timeout=30,
            num_retries=0,
        )

        elapsed = time.perf_counter() - started

        print(f"\nMODEL: {model}")
        print(f"STATUS: SUCCESS")
        print(f"RESPONSE: {response.choices[0].message.content}")
        print(f"LATENCY: {elapsed:.3f}s")
        print(f"USAGE: {response.usage}")

        try:
            cost = litellm.completion_cost(
                completion_response=response
            )
            print(f"ESTIMATED COST: ${cost:.8f}")
        except Exception:
            print("COST: Requires provider pricing calculation")

    except Exception as exc:
        print(f"\nMODEL: {model}")
        print(f"STATUS: FAILED")
        print(f"ERROR TYPE: {type(exc).__name__}")

