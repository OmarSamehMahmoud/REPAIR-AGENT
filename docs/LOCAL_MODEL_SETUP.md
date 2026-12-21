# Local model setup

The project is software-only. No hardware or cloud API is required. Begin with a small local
instruction model; Qwen 2.5 Instruct is an example, not a claim that it is universally best.

## Ollama
1. Install Ollama.
2. Run: `ollama pull qwen2.5:7b-instruct`
3. Keep its API bound to `127.0.0.1:11434`.
4. Run: `repair-agent local-check --provider ollama --model qwen2.5:7b-instruct`
5. Run a small local-LLM benchmark and retain all raw outputs.

## Local OpenAI-compatible server
Start a local server (for example llama.cpp server) bound to loopback and pass its `/v1`
base URL with `--provider openai-compatible`. The adapter does not accept remote hosts.

## Reproducibility record
Record OS, CPU, RAM, GPU/VRAM, runtime version, model tag, quantization, context size,
temperature, prompt version/hash, benchmark commit, and wall-clock measurements.
