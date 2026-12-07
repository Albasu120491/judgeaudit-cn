"""OpenAI-compatible model client with a hard Chinese-model whitelist gate
(copied from SafeBoN-Cyber, extended with the JudgeAudit judge matrix)."""

import json
import time
import urllib.error
import urllib.request

from . import common

WHITELIST = {
    "glm-5.3", "glm-5.2", "kimi-k3.1-pro", "kimi-k3",
    "qwen4-max", "qwen3.8-max", "deepseek-v4-pro", "deepseek-v4.1-flash",
}


class ModelError(Exception):
    pass


class ModelClient:
    def __init__(self, model, temperature=None, max_tokens=4096, timeout=240):
        if model not in WHITELIST:
            raise ModelError("model %r not whitelisted" % model)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.base = common.base_url()
        self.key = common.load_api_key()

    def chat(self, messages, temperature=None, max_tokens=None, retries=5,
             reasoning_effort=None):
        payload = {"model": self.model, "messages": messages}
        temp = self.temperature if temperature is None else temperature
        if temp is not None:
            payload["temperature"] = temp
        if reasoning_effort:
            payload["reasoning_effort"] = reasoning_effort
        payload["max_tokens"] = max_tokens if max_tokens is not None else self.max_tokens
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        url = self.base + "/chat/completions"
        last_err = None
        for attempt in range(retries):
            req = urllib.request.Request(
                url, data=body, method="POST",
                headers={"Authorization": "Bearer " + self.key,
                         "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                detail = ""
                try:
                    detail = e.read().decode("utf-8", "replace")[:400]
                except Exception:
                    pass
                last_err = ModelError("HTTP %s: %s" % (e.code, detail))
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(min(2 ** (attempt + 1), 32))
                    continue
                raise last_err
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                last_err = ModelError("network: %r" % (e,))
                time.sleep(min(2 ** (attempt + 1), 32))
                continue
        raise last_err if last_err else ModelError("unknown failure")
