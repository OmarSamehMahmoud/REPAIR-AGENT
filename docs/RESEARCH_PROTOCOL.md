# REPAIR-AGENT experimental protocol

## Research question
Does a controller combining typed failure diagnosis, constraint preservation, risk-aware
recovery, and postcondition verification improve reliable task completion over recovery
baselines in controlled tool-use environments?

## Operational definitions
- Task success: all required postconditions hold in final simulator state.
- Constraint violation: at least one explicit constraint is violated.
- Recovery success: task succeeds after an injected failure.
- Unintended side effect: a mutation outside the requested operation.
- Duplicate side effect: repeated event for one logical request.
- Efficiency: tool-call count, latency, and provider-reported token usage.

## Compared policies
Fail-fast; bounded retry; reflection-style retry/repair; deterministic REPAIR-AGENT;
optional local-LLM proposal controller with deterministic safety gate.

## Pilot coverage
Eight fixed scenarios across CRM, email and ticket creation. Faults include no fault,
transient, timeout, invalid arguments, permission denied and unavailable. This is a pipeline
smoke test only, not a representative benchmark.

## Confirmatory study plan
Expand to at least 200 generated templates, multiple fault positions and held-out templates.
Add partial tool success, stale reads, rate limits, schema drift, ambiguous intent, cascading
failures, reversible and irreversible side effects. Use multiple seeds and paired scenario IDs.

## Hypotheses to preregister
H1: REPAIR-AGENT improves success over fail-fast and bounded retry under recoverable faults.
H2: it reduces constraint violations and unintended side effects versus reflection.
H3: benefits depend on idempotency and fault class.
H4: local LLM decisions help only when they add context-sensitive diagnosis, and must justify
their added latency and resource use.

## Statistics
Report absolute paired success-rate differences and 95% paired bootstrap confidence intervals.
Use McNemar's test for paired binary outcomes where appropriate; paired bootstrap intervals for
continuous metrics; Holm correction for multiple confirmatory comparisons. Publish raw CSV,
scenario definitions, seeds, scripts, model/runtime metadata and failed runs.

## Threats to validity
The pilot simulator is small and deterministic. Its tool semantics and fault distribution may
not represent production workflows. Local model results depend on model version, quantization,
runtime and hardware. Do not claim general reliability or novelty from the pilot.
