# Week 10 - AI-Native Teams: Gateway, Routing & Cost

**Author:** Betul Yildiz  
**Benchmark date:** December 5, 2026  
**Gateway:** LiteLLM 1.111.0

## 1. Overview

This project implements a centralized LLM gateway that routes
requests according to task complexity. It compares task-aware
routing with an always-strong-model strategy using real API
responses, measured latency, token consumption, estimated
provider costs, and response quality.

## 2. Architecture and Model Configuration

| Role | Model | Responsibility |
|---|---|---|
| EASY_MODEL | gemini/gemini-3.1-flash-lite | Sentiment classification |
| HARD_MODEL | gemini/gemini-3.5-flash | Bug explanation |
| FALLBACK_MODEL | gemini/gemini-3.5-flash-lite | Failure recovery |

All model requests pass through the same `call_model()` gateway.

Routing rules:

- Easy tasks use EASY_MODEL.
- Hard tasks use HARD_MODEL.
- Invalid task types are rejected.
- Primary errors, timeouts, and empty responses trigger fallback.
- Each distinct model is attempted at most once.
- A request has a maximum of two gateway attempts.
- The timeout is 30 seconds per attempt.
- Automatic LiteLLM retries are disabled.
- API credentials are provided through environment variables.

The fallback uses the same provider, so it does not guarantee
recovery from provider-wide outages or shared quota exhaustion.

## 3. Experimental Methodology

The benchmark was executed on December 5, 2026, using live
Gemini API requests through LiteLLM.

The experiment consisted of:

- 10 sentiment requests routed to the inexpensive model.
- 10 bug-explanation requests routed to the stronger model.
- 10 additional sentiment requests using the stronger model
  as the comparison baseline.

The same sentiment inputs and prompts were used for both models.
Requests were executed sequentially with a five-second delay
between requests.

Latency was measured using Python's monotonic performance
counter, excluding the artificial delay between requests.

Token consumption was obtained from actual API responses.
Costs were estimated using LiteLLM's `completion_cost()`
and its provider pricing information.

These costs represent estimated standard API rates, not
verified invoice charges. Free-tier benefits, discounts,
and account-specific billing are not included.

## 4. Benchmark Results

### Required 20 Routed Requests

| Route | Requests | Success | Mean latency (s) | Mean cost/request (USD) | Total cost (USD) |
|---|---:|---:|---:|---:|---:|
| Easy | 10 | 10/10 | 1.388254 | 0.000006275 | 0.00006275 |
| Hard | 10 | 10/10 | 5.094845 | 0.002488575 | 0.02488575 |
| Total | 20 | 20/20 | 3.241550 | 0.001247425 | 0.02494850 |

### Additional Strong-Model Baseline

| Route | Requests | Success | Mean latency (s) | Mean cost/request (USD) | Total cost (USD) |
|---|---:|---:|---:|---:|---:|
| Strong model on sentiment | 10 | 10/10 | 5.818896 | 0.000590325 | 0.00590325 |

All 30 benchmark requests completed successfully.
No fallback was needed during the benchmark.

## 5. Response Quality

### Sentiment Classification

Both models correctly classified all ten sentiment inputs.

| Model | Correct | Accuracy |
|---|---:|---:|
| Gemini 3.1 Flash-Lite | 10/10 | 100% |
| Gemini 3.5 Flash | 10/10 | 100% |

The inexpensive model achieved the same observed accuracy
while reducing average sentiment latency by approximately
76.14% and estimated sentiment cost by approximately 98.94%.

These results apply only to the ten evaluated inputs and
should not be interpreted as general model accuracy.

### Bug Explanation

The ten generated explanations were manually reviewed
against predefined expected diagnoses and fixes.

| Case | Diagnosis | Fix completeness |
|---|---|---|
| hard-01 | Correct | Complete |
| hard-02 | Correct | Complete |
| hard-03 | Correct | Complete |
| hard-04 | Correct | Complete |
| hard-05 | Correct | Partial |
| hard-06 | Correct | Complete |
| hard-07 | Correct | Partial |
| hard-08 | Correct | Complete |
| hard-09 | Correct | Complete |
| hard-10 | Correct | Complete |

All ten primary bugs were correctly identified.
Eight proposed fixes fully satisfied the expected criteria.

Case hard-05 corrected the type mismatch but omitted input
validation. Case hard-07 added a recursive base case but did
not reject negative arguments.

All ten responses addressed the main problem, although two
required additional validation.

This was a manual content review, not an execution-based
validation of generated patches.

## 6. Fallback and Reliability

Nine automated unit tests passed, covering:

1. Easy routing.
2. Hard routing.
3. Primary error fallback.
4. Timeout fallback.
5. Double failure without loops.
6. Prevention of repeated fallback attempts.
7. Invalid task validation.
8. Cost and latency recording.
9. Pricing error handling without duplicate requests.

A separate live fallback experiment used an intentionally
invalid primary model.

| Attempt | Result | Latency (s) |
|---|---|---:|
| Invalid primary model | NotFoundError | 0.838613 |
| Gemini 3.5 Flash-Lite | Success | 6.515328 |

The recovered response was "OK".
Total end-to-end recovery latency was 7.354195 seconds.

The successful fallback response had an estimated cost
of $0.00000460. The failed attempt's cost was unavailable,
so the full recovery cost is not claimed.

Timeout recovery was tested with a controlled simulated
timeout. The live experiment verified provider-error recovery.

## 7. Cost Comparison and Recommended Routing Policy

The always-strong baseline combines the ten measured
strong-model sentiment requests with the same ten
strong-model bug-explanation requests.

Routed cost:

    0.00006275 + 0.02488575 = $0.02494850

Always-strong cost:

    0.00590325 + 0.02488575 = $0.03078900

Estimated savings:

    0.03078900 - 0.02494850 = $0.00584050

Savings percentage:

    (0.00584050 / 0.03078900) * 100 = 18.97%

For the evaluated 50/50 task distribution, task-aware routing
reduces estimated overall model costs by 18.97%.

The recommended policy is to use the inexpensive model for
well-defined, low-complexity classification tasks and reserve
the stronger model for technical reasoning.

Ambiguous inputs or invalid low-cost outputs should be
escalated to a stronger model in a production deployment.
Such quality-based escalation is a proposed enhancement,
not a feature implemented in the current gateway.

Fallback should remain bounded, and technical outputs
should undergo additional validation where correctness matters.

### Production Cost Projection

For 100,000 monthly requests with a 50/50 task distribution:

| Policy | Estimated monthly cost |
|---|---:|
| Always strong | $153.9450 |
| Task-aware routing | $124.7425 |
| Estimated savings | $29.2025 |

This is a linear projection using measured average costs,
not a forecast of actual billing. Workload distribution,
token lengths, caching, pricing changes, and failures may
affect production costs.

## 8. Limitations

- The evaluation contains only twenty required inputs and
  ten additional baseline requests.
- Bug explanations were manually reviewed, not executed.
- The expensive model was not compared with the inexpensive
  model on the hard task.
- All three models use the same provider.
- The benchmark is sequential rather than concurrent.
- Estimated API costs may differ from actual billing.

## 9. What I Learned

Treating model calls as shared team infrastructure makes
routing, monitoring, and failure recovery easier to manage
consistently across applications. I learned that selecting
the strongest model for every request can introduce unnecessary
cost and latency without improving simple-task accuracy.
Fallback mechanisms improve reliability when their retry
boundaries are explicitly controlled. Finally, routing
decisions should be based on measured cost, latency, and
quality rather than assumptions about model capabilities.

## 10. Reproducibility and Evidence

Run identifier: `20261205T024129532637Z`

- `results/20261205T024129532637Z/benchmark.csv`
- `results/20261205T024129532637Z/benchmark_summary.json`
- `results/20261205T024129532637Z/requests.jsonl`
- `results/unit_tests.txt`
- `results/live_fallback.json`
- `results/quality_review.csv`

## References

- LiteLLM documentation: https://docs.litellm.ai/
- Gemini API pricing: https://ai.google.dev/gemini-api/docs/pricing
- Course starter: https://github.com/scottyUX/Software-engineering-in-the-age-of-ai/tree/main/assignments/10-ai-native-engineering-teams/starter
