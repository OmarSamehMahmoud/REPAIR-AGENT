# Local model setup

REPAIR-AGENT is software-only. The simulator runs without a model or cloud service. A local
model is optional and is used only to propose recovery actions.

## Ollama

1. Install Ollama for your operating system.
2. Start the local Ollama service.
3. Pull a model appropriate for available memory and CPU/GPU:
   `ollama pull qwen2.5:3b-instruct`
4. Check the model:
   `repair-agent local-check --provider ollama --model qwen2.5:3b-instruct`
5. Run the local policy with baselines:
   `repair-agent benchmark --suite research --templates 200 --policy local-llm --provider ollama --model qwen2.5:3b-instruct --runs 1 --out results-local`

For CPU-only machines, start with a small quantized model. A 7B model may be slow or memory
constrained; benchmark actual latency rather than assuming throughput.

## Local OpenAI-compatible server

Start a compatible server bound to loopback, then pass its local `/v1` base URL:
`repair-agent local-check --provider openai-compatible --model MODEL --base-url http://127.0.0.1:8080/v1`

Adapters reject non-loopback hosts by default. Do not expose the local server to a public network.

## Reproducibility record

Record OS, CPU, RAM, GPU/VRAM, runtime version, model tag, quantization, context size,
temperature, prompt version/hash, benchmark commit, decoding settings, latency, and provider
token usage. Do not report local-model results until a real run has completed and its outputs
have been archived.
