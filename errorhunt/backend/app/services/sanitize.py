import re
MAX_LOG_CHARS = 20000
_PATTERNS = [
    (re.compile(r"(?i)(authorization:\s*bearer\s+)[A-Za-z0-9._\-]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd)\b(\s*[=:]\s*)[^\s,;\"']+"), r"\1\2[REDACTED]"),
    (re.compile(r"\b(?:gsk|sk|ghp|AKIA)[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"(?i)(postgres(?:ql)?|mysql|mongodb)(\+\w+)?://[^\s]+"), "[REDACTED_DSN]"),
]
_INJECTION = re.compile(r"(?i)(ignore (all |any )?(previous|prior) instructions|disregard (the )?system prompt|you are now|reveal (your )?(system )?prompt)")

def sanitize_logs(text: str) -> tuple[str, list[str]]:
    warnings = []
    if len(text) > MAX_LOG_CHARS:
        text = text[:MAX_LOG_CHARS]
        warnings.append(f"Logs truncated to {MAX_LOG_CHARS} characters")
    for pat, rep in _PATTERNS:
        text = pat.sub(rep, text)
    if _INJECTION.search(text):
        warnings.append("Possible prompt-injection text detected in logs; treated strictly as data")
        text = _INJECTION.sub("[FLAGGED_INSTRUCTION_LIKE_TEXT]", text)
    return text, warnings

def wrap_untrusted(text: str) -> str:
    return f"<untrusted_logs>\n{text}\n</untrusted_logs>"
