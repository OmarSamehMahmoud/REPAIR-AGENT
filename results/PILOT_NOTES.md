# Pilot run notes

This artifact is a deterministic simulator smoke test: 8 fixed scenarios replayed 5 times
(40 rows per policy). Replays are identical and are not independent observations.

Observed task success in this pilot: fail-fast 12.5%, bounded-retry 62.5%, reflection 87.5%,
REPAIR-AGENT 87.5%. Reflection and REPAIR-AGENT tie; this does not demonstrate a benefit
for the proposed method. No local LLM was evaluated in this pilot. Expand the scenario
generator and run paired held-out scenarios before drawing scientific conclusions.
