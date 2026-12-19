import json
from ..config import settings

class LLMUnavailable(Exception):
    pass

class GroqLLM:
    """Thin wrapper over the official groq SDK (chat.completions with tool calling)."""
    def __init__(self, client=None):
        self._client = client

    def _c(self):
        if self._client is None:
            if not settings.groq_api_key:
                raise LLMUnavailable("GROQ_API_KEY is not set")
            from groq import Groq
            self._client = Groq(api_key=settings.groq_api_key)
        return self._client

    def chat(self, messages, tools=None, json_mode=False, temperature=0.2):
        kw = dict(model=settings.groq_model, messages=messages, temperature=temperature)
        if tools:
            kw["tools"] = tools
            kw["tool_choice"] = "auto"
        elif json_mode:
            kw["response_format"] = {"type": "json_object"}
        try:
            return self._c().chat.completions.create(**kw).choices[0].message
        except LLMUnavailable:
            raise
        except Exception as e:
            raise LLMUnavailable(f"Groq call failed: {e}") from e

    def json(self, system: str, user: str) -> dict:
        msg = self.chat([{"role": "system", "content": system}, {"role": "user", "content": user}], json_mode=True)
        try:
            return json.loads(msg.content)
        except Exception as e:
            raise LLMUnavailable(f"Model returned invalid JSON: {e}") from e

llm = GroqLLM()
