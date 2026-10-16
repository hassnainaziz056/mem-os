"""Redact common credentials before anything is stored. First version: regex patterns."""
import re

PATTERNS = [
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    # KEY=value / password: value style lines (.env, config)
    ("env_secret", re.compile(
        r"(?i)\b([A-Z0-9_]*(?:PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|ACCESS_?KEY)[A-Z0-9_]*)\s*[:=]\s*['\"]?([^\s'\"]+)")),
]


def redact(text: str) -> tuple[str, list[str]]:
    """Return (clean_text, names_of_patterns_found)."""
    found = []
    for name, pattern in PATTERNS:
        if not pattern.search(text):
            continue
        found.append(name)
        if name == "env_secret":
            text = pattern.sub(lambda m: f"{m.group(1)}=[REDACTED]", text)
        else:
            text = pattern.sub(f"[REDACTED:{name}]", text)
    return text, found
