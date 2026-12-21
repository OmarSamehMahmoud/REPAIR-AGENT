# Security policy

## Scope

REPAIR-AGENT is a local research prototype. Its current simulator does not call external tools or services. Local model adapters are restricted to loopback endpoints by default.

## Reporting a vulnerability

Please do not publish credentials, private data, or exploit details in a public issue. Use GitHub's private vulnerability reporting feature for this repository if it is enabled; otherwise contact the repository maintainer privately.

## Safe operation

- Do not place API keys, passwords, or private datasets in commits or benchmark outputs.
- Do not bind local inference servers to public interfaces for this prototype.
- Treat model-proposed actions as untrusted; deterministic safety checks must remain authoritative.
