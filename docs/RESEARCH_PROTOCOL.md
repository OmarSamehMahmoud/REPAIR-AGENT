# REPAIR-AGENT experimental protocol

## Research question

Does a controller combining typed failure diagnosis, explicit constraint preservation,
risk-aware recovery, and final-state verification improve reliable task completion over
simple recovery baselines in controlled tool-use environments?

## System boundary

The current environment is a deterministic, offline simulator with CRM updates, email sends,
and ticket creation. It is not connected to real services. The local model may recommend
actions but cannot override deterministic safety gates.

## Operational definitions

- Task success: all required postconditions hold in final simulator state.
- Constraint violation: at least one explicit safety/task constraint is violated.
- Recovery success: task succeeds after an injected failure.
- Unintended side effect: a mutation outside the requested operation.
- Duplicate side effect: repeated event for one logical request.
- Efficiency: tool calls, wall-clock latency, and provider-reported token counts when available.
- Paired scenario: the same scenario ID executed under every compared policy.

## Policies

Fail-fast; bounded retry; reflection-style retry/repair; deterministic REPAIR-AGENT;
compensating-agent (transaction-aware partial-success recovery); optional local-LLM
proposal policy with deterministic safety gate.

## Suites

### Pilot

Fourteen fixed scenarios across CRM, email, and ticket creation, including rate limits, partial success, schema drift, stale-version conflicts, and ambiguous requests. See docs/FAILURE_MODEL.md for operational semantics. It is a pipeline smoke test only.

### Generated research suite

`build_research_scenarios(count, seed)` produces stable unique scenario IDs and parameter
variants across the implemented domains. The default experiment uses 200 scenarios.
This is controlled simulator coverage, not 200 independent real-world tasks. The current
generator primarily varies request values and fault classes; it does not yet model every
production failure mode or independent user population.

## Hypotheses to preregister

H1: REPAIR-AGENT improves success over fail-fast and bounded retry under recoverable faults.
H2: it reduces constraint violations and unintended side effects versus reflection.
H3: benefits depend on idempotency and fault class.
H4: local LLM decisions help only when they add context-sensitive diagnosis and justify
their added latency and resource use.

## Execution protocol

1. Freeze the commit SHA, scenario count, seed, policy code, and prompt version.
2. Run every policy on the exact same scenario IDs.
3. Preserve every raw CSV row, failed run, and summary JSON.
4. For local models, record model tag, quantization, runtime version, endpoint, hardware,
   context length, decoding parameters, prompt hash, and token counts.
5. Separate pilot, generated-suite, and held-out evaluation results.
6. Do not tune prompts on the held-out suite.

## Statistics

Report absolute paired success-rate differences and 95% paired bootstrap confidence intervals.
The implementation averages repeated runs within each scenario before resampling scenario IDs;
this prevents deterministic replays from being counted as independent scenarios. Add McNemar
tests for confirmatory paired binary comparisons and Holm correction when multiple hypotheses
are tested. For operational metrics, use paired scenario-level bootstrap intervals for constraint
preservation, tool-call cost, unintended side effects, and duplicate side effects. Boolean
metrics are encoded as 0/1 and interpreted as absolute rate differences; count metrics are
reported as candidate-minus-baseline differences.

The paired bootstrap now reports descriptive intervals for task success and operational
metrics. These intervals are exploratory and do not themselves establish significance.
The present implementation does not calculate McNemar p-values or Holm-adjusted inference.
The compensating-agent ablation attempts simulator-supported compensation for reversible
partial commits before retrying. For irreversible effects, it verifies the committed state
and avoids replay when the requested postcondition already holds. This is a simulator
strategy, not a guarantee that external APIs support rollback.

## Confirmatory-study requirements

Before making a strong research claim, add held-out templates and fault positions, partial tool
success, stale reads, rate limits, schema drift, ambiguous intent, cascading failures, and
reversible/irreversible side effects. Add independent stochastic seeds where stochastic behavior
is introduced, test multiple local models, and publish exact environment metadata.

## Threats to validity

The simulator is small and deterministic. Generated variants share common templates and are
not equivalent to independent real-world workflows. Tool semantics and fault distributions may
not represent production systems. Local model results depend on model version, quantization,
runtime, prompt, and hardware. Do not claim general reliability, statistical significance, or
novelty from pilot or generated-suite results alone.


## Multi-step workflow recovery ablation

The dedicated `workflow-benchmark` simulates a dependent three-step workflow:
ticket creation, CRM state update, then notification email. Fault injection occurs at
each step and covers (a) response loss after a committed mutation and (b) transient
failure before commit. The compared strategies are no-compensation/blind retry,
rollback where supported, verify-and-resume, typed REPAIR-AGENT diagnosis, and
transaction-aware compensating-agent recovery.

The workflow output records raw per-scenario/per-strategy rows and aggregate metrics:
task recovery success, final-state consistency, constraint preservation, tool calls,
latency, duplicate effects, irreversible effects, compensation attempts, and
compensation overhead. The email side effect is irreversible; safe strategies verify
delivery before resuming rather than replaying it. Ticket and CRM mutations are
simulator-compensable. These are explicit simulator semantics, not claims about
real-world API transaction guarantees.

The default workflow benchmark has 180 scenario variants (30 variants for each of
six fault-position/fault-kind combinations), all sharing the same workflow template.
Results are paired by scenario ID and deterministic. They must not be described as
independent real-world workflows or as evidence of external validity. A future
confirmatory study should add held-out workflow graphs, multiple dependency shapes,
fault cascades, and independent stochastic environments.
