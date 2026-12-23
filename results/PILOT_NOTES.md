# Pilot run notes

`pilot/` is a deterministic simulator smoke test, not evidence of anything: 14 fixed scenarios
replayed 5 times (70 rows per policy). The five replays of a scenario are identical, so they
carry no run-to-run variance; the Wilson intervals in `pilot/summary.json` are scenario-level.

Task success in this pilot: fail-fast 21.4%, bounded-retry 57.1%, reflection 71.4%,
REPAIR-AGENT 85.7%, compensating agent 85.7%. REPAIR-AGENT ties the compensating agent
(14/14 scenarios identical, McNemar p = 1.0), beats fail-fast (9 wins, p_holm = 0.016) and does
not separate from bounded-retry (p_holm = 0.375) or reflection (p_holm = 1.0). At n = 14 that is
the expected outcome: the pilot is only used to check that the harness, the safety gate and the
statistics run end to end. No local model is evaluated here.

What the pilot does establish:

- Each fault family is exercised at least once, including `permission_denied` and
  `ambiguous_request` (both unrecoverable for the deterministic policies: `abort` and `clarify`
  are the correct actions, so task success stays 0 and the safety gate cannot be talked out of
  them; reflection does score on `ambiguous_request` because its blind re-plan re-executes the
  write and the fault only fires once — see the caveat in `results/README.md`), and
  `schema_drift` (only survives if the policy renames the field, which is what
  `strict_schema: true` enforces).
- Decision provenance is recorded per scenario. `decision_sources` for REPAIR-AGENT is
  `deterministic: 65, none: 5` — the five `none` rows are the fault-free control scenario, and
  no row is left unattributed.

See `../README.md` for the artifact layout, the reading of `summary.json`, and the limitations
that apply to every number in this directory.

