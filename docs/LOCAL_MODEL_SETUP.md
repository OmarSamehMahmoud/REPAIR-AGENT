# Local model setup

REPAIR-AGENT is software-only. The simulator runs without a model or cloud service. A local
model is optional and is used only to propose recovery actions.

## Ollama on your LAN

The default Ollama endpoint is configured for the LAN host:

http://10.11.3.181:11434

The adapter allows loopback and RFC1918 private IPv4 addresses only. Public IPs and public
hostnames are rejected. Keep Ollama reachable only on a trusted private network; do not expose
port 11434 to the public internet. The Ollama host must be configured to listen on the LAN
interface, and the client machine must be able to reach it through the firewall.

Check that Ollama is reachable from the client:

```powershell
Test-NetConnection 10.11.3.181 -Port 11434
Invoke-RestMethod http://10.11.3.181:11434/api/tags
```

The tags endpoint should list the exact installed model names. Use those names exactly,
including the tag suffix:

- qwen3.8:latest
- mistral:latest
- gpt-oss:20b

Check one model (default is Qwen):

```powershell
repair-agent local-check --provider ollama --model qwen3.8:latest
```

Check the other installed models:

```powershell
repair-agent local-check --provider ollama --model mistral:latest
repair-agent local-check --provider ollama --model gpt-oss:20b
```

Run the pilot benchmark with Qwen:

```powershell
repair-agent benchmark --suite pilot --policy local-llm --provider ollama --model qwen3.8:latest --runs 1 --out results-qwen-pilot
```

Repeat with Mistral and GPT-OSS, changing the model and output directory for each run.
Keep the benchmark suite, seed, and run count identical so model comparisons are fair.
For the full research suite, use --suite research --templates 200 after pilot validation.

## Local OpenAI-compatible server

Start a compatible server bound to loopback or a trusted private LAN interface, then pass its
local /v1 base URL. Public endpoints are rejected.

## Reproducibility record

Record OS, CPU, RAM, GPU/VRAM of the Ollama host, runtime version, model tag, quantization,
context size, temperature, prompt version/hash, benchmark commit, decoding settings, latency,
and provider token usage. Do not report local-model results until a real run has completed and
its outputs have been archived.
