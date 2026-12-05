"""Live fallback verification using a deliberately invalid model."""

import json
from pathlib import Path

import gateway_app as app

invalid_model = "gemini/week10-nonexistent-model"

output = app.call_model(
    invalid_model,
    "Reply with one word: OK"
)

record = app.CALL_HISTORY[-1]

assert record["fallback_used"] is True
assert record["actual_model"] == app.FALLBACK_MODEL
assert len(record["attempts"]) == 2
assert record["attempts"][0]["status"] == "failed"
assert record["attempts"][1]["status"] == "success"

evidence = {
    "test": "Live fallback verification",
    "output": output,
    **record,
}

Path("results/live_fallback.json").write_text(
    json.dumps(evidence, indent=2),
    encoding="utf-8",
)

print(json.dumps(evidence, indent=2))
print("LIVE FALLBACK TEST PASSED")
