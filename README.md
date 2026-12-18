# Abby Care Intake Guard

Flags Medicaid intake packet inconsistencies with cited evidence and routes exceptions to human review queues.

**Status:** Working prototype | **Stack:** Python, SQLite, FastAPI optional | **Run:** `PYTHONPATH=src python3 -m intake_guard.cli packet_0001`

[Problem](#problem-and-use-case) · [Architecture](#system-architecture) · [Capabilities](#core-capabilities) · [Quickstart](#quickstart) · [Benchmarks](#benchmarks-and-evaluation) · [Limits](#limits-and-next-steps)

## Problem And Use Case

Family caregiver intake packets combine eligibility letters, care plans, caregiver certification, prior authorization, and visit logs. A packet can look complete while billed hours exceed authorized hours, certification has expired, or visit dates fall outside the authorization window. Operations, nursing, and billing teams each own a different slice of that risk.

* **Primary user**: Intake, operations, nurse review, and billing teams handling Medicaid family caregiver packets
* **Decision supported**: Whether a packet can clear automatically, or which human queue should review a specific inconsistency before billing
* **Edge cases planted**: Expired certification, hours above authorization, overlapping visits, dates outside the authorization window, identity mismatch, missing signature, diagnosis mismatch, visit verification gaps, stale rule version
* **Success measure**: Planted error recall by type, false flag rate on clean packets, routing accuracy, citation span precision, and review latency

## Visual Demo

![Animated workflow from a Medicaid intake packet to a routed review decision](docs/demo.gif)

| View | What Happens |
| --- | --- |
| Current problem | Intake packets hide billing and compliance risk across eligibility, care plan, certification, authorization, and visit records |
| What I built | Field extraction with source spans, versioned state rule packs, cross document checks, risk scoring, and queue routing |
| Result | Synthetic fixture planted error recall reached 100.0 percent with 0.0 percent false flags across 100 packets |

## System Architecture

```text
Synthetic Intake Packet
  |
  v
Eligibility And Care Plan And Certification
  |
  v
Prior Authorization And Visit Log
  |
  +------------------------------+
  |                              |
  v                              v
Field Extraction           State Rule Pack
  |                              |
  v                              v
Source Spans               Versioned Rules
  |                              |
  +--------------+---------------+
                 |
                 v
      Consistency Checks
                 |
                 v
        Risk Scoring
                 |
                 v
      Exception Routing
                 |
                 v
  Auto Clear Or Human Review Queue
```

Extraction finds labeled fields and visit rows with exact source spans. Versioned state rule packs supply review thresholds. Deterministic checks compare documents against each other and against the rule pack. Flags route work to humans and never make a clinical or coverage decision.

## Core Capabilities

* **Cross document consistency**: Patient and caregiver identity, diagnosis code, authorized hours, billed hours, and authorization window get compared across all five packet documents.
* **Versioned state rule packs**: Colorado, Pennsylvania, New Jersey, and Florida fixtures carry current and prior rule versions, certification grace days, and overlap tolerance values.
* **Electronic visit verification checks**: Missing check in time, missing check out time, and missing verified location raise a cited flag for operations review.
* **Billing risk detection**: Expired certification, hours above authorization, overlapping visits, and service dates outside the authorization window route to billing hold.
* **Exception routing queues**: Packets land in auto clear, operations review, nurse review, or billing hold by flag severity and queue priority.
* **Cited evidence on every flag**: Each flag carries a rule id, severity, plain reason, and evidence spans that contain the cited values.
* **Offline benchmark**: The full suite runs with the Python standard library, a fixed seed, and no API key.

## Failure Modes And Guardrails

* **Complete packet with wrong values**: Cross document checks compare fields across the full packet instead of trusting one document at a time
* **State rule drift**: Versioned rule packs record which synthetic rule version judged each packet
* **Billing before review**: High severity billing risks route to billing hold instead of auto clear
* **Clinical overreach**: The system routes exceptions for human review and makes no clinical or coverage decision
* **Evidence free flags**: Every flag carries a rule id, a plain reason, and exact source spans
* **Clean packet friction**: False flag rate on clean packets is measured as a first class metric

## Tech Stack

| Layer | Choice | Reason |
|---|---|---|
| Language | Python 3.11 plus | Standard library core keeps runs reproducible |
| Extraction | Pattern matching with spans | Every field carries exact citation offsets |
| Rules | Versioned state rule packs | State policy changes stay explicit and testable |
| Storage | SQLite | Packets and reviews persist with zero setup |
| API | FastAPI optional extra | Typed service surface for operations tooling |
| Tests | unittest | Eighteen tests run with no downloads |
| Data | Synthetic fixtures | Planted errors carry known ground truth |

## Quickstart

### Prerequisites

Python 3.11 or later. No API key and no network access are required for the core system, tests, or benchmark.

### Local Setup

```bash
git clone https://github.com/stack-overflow-survivor/abby-care-intake-guard.git
cd abby-care-intake-guard
python3 data/generate_fixtures.py
PYTHONPATH=src python3 -m unittest discover -s tests
python3 evals/run_benchmark.py
PYTHONPATH=src python3 -m intake_guard.cli packet_0001
PYTHONPATH=src python3 -m intake_guard.cli --queues
```

### API Server

```bash
pip install -e ".[api]"
PYTHONPATH=src uvicorn intake_guard.api:app --reload
```

## Benchmarks and Evaluation

The synthetic intake file holds 100 packets and 500 documents across four states, with 25 packets per state. Clean packets total 28. Planted errors total 72 across nine error types, with 8 packets per type.

Planted cases cover expired certification, billed hours above authorization, overlapping visits, service dates outside the authorization window, identity mismatch, missing nurse signature, diagnosis mismatch, electronic visit verification gaps, and stale rule pack version.

| Variant | Error Recall | False Flag Rate | Routing Accuracy | Citation Precision | p95 Latency |
|---|---|---|---|---|---|
| Keyword scan | 22.2 percent | 0.0 percent | 44.0 percent | 100.0 percent | 0.11 ms |
| Single document rules | 55.6 percent | 0.0 percent | 68.0 percent | 100.0 percent | 0.23 ms |
| Full system | 100.0 percent | 0.0 percent | 100.0 percent | 100.0 percent | 0.15 ms |

Keyword scan catches only literal missing signature and visit verification text. Single document rules add expiry, overlap, and stale version checks, then miss all four cross document error types. The full system catches all nine planted types because identity, diagnosis, hours, and window checks compare documents against each other.

Queue outcomes across the fixture land at 28 auto clear, 32 operations review, 8 nurse review, and 32 billing hold.

* **Honest limit**: Synthetic documents use regular labeled phrasing, so pattern extraction faces an easier test than scanned letters, faxed care plans, and plan portal exports.
* **Honest limit**: Rule pack values are fictional fixtures for evaluation and make no claim about real Medicaid policy or accuracy in any state.
* **Honest limit**: Perfect scores prove check logic on planted errors, not performance on messy identity variants, amended authorizations, or partial visit records.
* **Next test**: Layout aware document parsing, entity matching across name variants, and reviewer feedback loops that tune severity and routing thresholds.

Full machine readable results live in `evals/report.json`. Sample input and output live in `examples/sample_query.json` and `examples/sample_response.json`.

## Project Structure

```text
care_intake_guard/
  README.md
  pyproject.toml
  src/
    intake_guard/
      agent.py
      api.py
      checks.py
      cli.py
      dataset.py
      extract.py
      routing.py
      rules.py
      schemas.py
      store.py
  data/
    generate_fixtures.py
    fixtures/
  evals/
    baselines.py
    report.json
    run_benchmark.py
  examples/
    sample_query.json
    sample_response.json
  tests/
```

## Limits And Next Steps

* **Synthetic evidence**: Packets use labeled phrasing and fictional rule values, so scores prove check logic rather than real Medicaid policy accuracy
* **Document variety**: Scanned forms, handwriting, portal exports, and payer specific layouts need stronger extraction before production use
* **Rule governance**: Real rule packs need clinical, compliance, and payer review with version approval history
* **Next step one**: Add layout aware document parsing with field confidence and reviewer correction capture
* **Next step two**: Measure queue time saved and overturn rate by rule so weak rules get tuned or removed

Built by Aravind Kumar. More systems at github.com/stack-overflow-survivor

Part of a public AI engineering portfolio covering serving, agents, retrieval, and evaluation.
