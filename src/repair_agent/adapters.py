import json
import time
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

class AdapterError(RuntimeError):
    pass

@dataclass
class ModelReply:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: float = 0.0

class LocalChatAdapter:
    def complete(self, system: str, user: str) -> ModelReply:
        raise NotImplementedError

def _ensure_loopback(url: str):
    host = urlparse(url).hostname
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise AdapterError(f"Refusing non-loopback endpoint ({host}); local-only mode is enforced.")

class OllamaAdapter(LocalChatAdapter):
    def __init__(self, model: str, base_url: str = "http://127.0.0.1:11434", timeout: int = 120):
        self.model, self.base_url, self.timeout = model, base_url.rstrip("/"), timeout
        _ensure_loopback(self.base_url)

    def complete(self, system: str, user: str) -> ModelReply:
        payload = {"model": self.model, "stream": False, "format": "json",
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        req = urllib.request.Request(self.base_url + "/api/chat", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise AdapterError(f"Ollama request failed: {exc}") from exc
        return ModelReply(data.get("message", {}).get("content", ""),
                          data.get("prompt_eval_count", 0), data.get("eval_count", 0),
                          (time.perf_counter() - start) * 1000)

class OpenAICompatibleLocalAdapter(LocalChatAdapter):
    def __init__(self, model: str, base_url: str = "http://127.0.0.1:8080/v1", timeout: int = 120):
        self.model, self.base_url, self.timeout = model, base_url.rstrip("/"), timeout
        _ensure_loopback(self.base_url)

    def complete(self, system: str, user: str) -> ModelReply:
        payload = {"model": self.model, "temperature": 0,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        req = urllib.request.Request(self.base_url + "/chat/completions", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise AdapterError(f"Local OpenAI-compatible request failed: {exc}") from exc
        usage = data.get("usage", {})
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return ModelReply(content, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                          (time.perf_counter() - start) * 1000)

def build_adapter(provider: str, model: str, base_url: str | None = None):
    if provider == "ollama":
        return OllamaAdapter(model, base_url or "http://127.0.0.1:11434")
    if provider == "openai-compatible":
        return OpenAICompatibleLocalAdapter(model, base_url or "http://127.0.0.1:8080/v1")
    raise ValueError(f"Unknown local provider: {provider}")
