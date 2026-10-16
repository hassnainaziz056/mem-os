"""Find credentials in text before anything is stored.

Policy: secrets are redacted so the rest of the memory is still useful.
Private keys are blocked instead: a memory containing one is refused, because
the surrounding text is rarely worth keeping and a partial key leak is risky.
"""
import re
from dataclasses import dataclass, field

BLOCK_CATEGORIES = {"private_key"}

# Whole match is the secret: distinctive token formats.
TOKEN_PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("github_fine_grained", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("stripe_key", re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}")),
    ("google_api_key", re.compile(r"\bAIza[A-Za-z0-9_\-]{35}")),
    ("sendgrid_key", re.compile(r"\bSG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{16,}")),
    ("npm_token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]+\.eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+")),
]

# Only the `secret` group is the secret: the text around it tells us so.
CONTEXT_PATTERNS = [
    ("bearer_token", re.compile(r"(?i)\bauthorization:\s*bearer\s+(?P<secret>[A-Za-z0-9._~+/=\-]{16,})")),
    ("url_credentials", re.compile(r"\b[a-z][a-z0-9+.\-]*://[^\s:/@]+:(?P<secret>[^\s@/]+)@")),
    ("azure_account_key", re.compile(r"(?i)\bAccountKey=(?P<secret>[A-Za-z0-9+/=]{20,})")),
]

# KEY = value, KEY: value, "key": "value" where the key name says it is secret.
ASSIGNMENT = re.compile(
    r"""(?ix)
    (?P<name>[A-Za-z0-9_.\-]*(?:password|passwd|pwd|secret|token|api[_\-]?key|access[_\-]?key)[A-Za-z0-9_.\-]*)
    ["']?\s*[:=]\s*["']?
    (?P<secret>[^\s'",;]+)
    """
)
# Key names that describe a secret without holding one (PASSWORD_MIN_LENGTH, API_KEY_HEADER, password_hash).
NOT_A_SECRET_NAME = re.compile(
    r"(?i)[_.\-]?(length|len|min|max|expiry|expires|ttl|minutes|seconds|header|hash|name|file|path|type|url|field|endpoint)$"
)
ATTRIBUTE_ACCESS = re.compile(r"^[A-Za-z_]\w*(\.[A-Za-z_]\w*)+")  # process.env.X, bcrypt.hashpw(...)
PLACEHOLDER_START = ("$", "<", "{", "%")  # ${VAR}, <your-key>, {{ secrets.X }}, %(name)s
EMPTY_WORDS = {"null", "none", "nil", "undefined", "true", "false", "redacted"}


@dataclass
class ScanResult:
    clean: str
    found: list[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return any(cat in BLOCK_CATEGORIES for cat in self.found)


def _looks_like_secret_value(name: str, value: str) -> bool:
    if value.startswith("[REDACTED") or NOT_A_SECRET_NAME.search(name):
        return False
    if len(value) < 8 or value.isdigit() or "(" in value or ATTRIBUTE_ACCESS.match(value):
        return False
    if value.startswith(PLACEHOLDER_START) or value.lower() in EMPTY_WORDS:
        return False
    return True


def scan(text: str) -> ScanResult:
    found: list[str] = []

    for name, pattern in TOKEN_PATTERNS:
        text, n = pattern.subn(f"[REDACTED:{name}]", text)
        if n:
            found.append(name)

    for name, pattern in CONTEXT_PATTERNS:
        def sub(m: re.Match, name=name) -> str:
            s, e = m.span("secret")
            return m.group(0)[: s - m.start()] + f"[REDACTED:{name}]" + m.group(0)[e - m.start():]
        text, n = pattern.subn(sub, text)
        if n:
            found.append(name)

    hits = 0

    def sub_assignment(m: re.Match) -> str:
        nonlocal hits
        if not _looks_like_secret_value(m.group("name"), m.group("secret")):
            return m.group(0)
        hits += 1
        s, e = m.span("secret")
        return m.group(0)[: s - m.start()] + "[REDACTED]" + m.group(0)[e - m.start():]

    text = ASSIGNMENT.sub(sub_assignment, text)
    if hits:
        found.append("secret_assignment")
    return ScanResult(text, found)


def redact(text: str) -> tuple[str, list[str]]:
    """Return (clean_text, names_of_patterns_found)."""
    res = scan(text)
    return res.clean, res.found
