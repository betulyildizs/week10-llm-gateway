# Week 10 - Task-Aware LLM Gateway

A centralized LiteLLM gateway implementing cost-aware model
routing, bounded fallback, and reproducible benchmarking.

## Results

| Metric | Result |
|---|---:|
| Required benchmark requests | 20/20 successful |
| Additional baseline requests | 10/10 successful |
| Automated tests | 9/9 passed |
| Live fallback | Passed |
| Easy-task sentiment accuracy | 100% |
| Hard-task bug identification | 100% |
| Fully satisfactory bug fixes | 80% |
| Estimated overall cost savings | 18.97% |

## Architecture

```mermaid
flowchart TD
    A[Application] --> B[LiteLLM Gateway]
    B --> C{Task type}
    C -->|Easy| D[Gemini 3.1 Flash-Lite]
    C -->|Hard| E[Gemini 3.5 Flash]
    D -->|Error or timeout| F[Gemini 3.5 Flash-Lite]
    E -->|Error or timeout| F
    D -->|Success| G[Response and metrics]
    E -->|Success| G
    F -->|Success| G
    F -->|Failure| H[Controlled error]
```

## Setup

Requires Python 3.11+ and a Gemini API key with access
to the configured models.

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Set the API key through your environment without committing it.

```powershell
$secret = Read-Host "Gemini API key" -AsSecureString
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
Remove-Variable secret
```

## Run

```powershell
python gateway_app.py
```

## Tests and Benchmark

```powershell
python -m unittest test_gateway -v
python model_check.py
python fallback_check.py
python benchmark.py --baseline --delay 5
```

Unit tests use mocks and do not consume API credits.
Model checks, live fallback verification, and benchmarks
make real API calls.

The baseline flag adds ten strong-model sentiment requests
to the twenty required routed requests.

Model configuration can be overridden through environment
variables. See `.env.example` for the supported names.

## Repository Structure

```text
gateway_app.py       Central gateway and task routing
benchmark.py         Real benchmark and cost comparison
test_gateway.py      Offline unit tests
model_check.py       Live model availability check
fallback_check.py    Live fallback verification
requirements.txt    Pinned LiteLLM dependency
.env.example        Environment variable template
writeup.md           Experimental report and routing policy
results/             Measured results and test evidence
```

## Security

API keys are never hardcoded. Local environment files and
virtual environments are excluded from version control.

## Report

See [writeup.md](writeup.md) for the complete methodology,
measured results, quality assessment, limitations, and
recommended routing policy.

All cost figures are estimated standard API costs rather
than verified invoice charges.
