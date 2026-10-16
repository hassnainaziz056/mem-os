"""Test set for the secret filter: 40 fake secrets + 40 clean lines.

Fake secrets are generated from a fixed seed at runtime instead of being written
here as literals, so GitHub push protection and secret scanners never see a
credential-shaped string in the repo. Same seed = same corpus on every machine.
"""
import random
import string

SEED = 2026
UP, LO, DIG = string.ascii_uppercase, string.ascii_lowercase, string.digits
ALNUM = UP + LO + DIG
B64URL = ALNUM + "-_"


def positives() -> list[tuple[str, str, str]]:
    """Return (category, text, secret_value). The filter passes if secret_value is gone."""
    rnd = random.Random(SEED)

    def r(chars: str, n: int) -> str:
        return "".join(rnd.choice(chars) for _ in range(n))

    def p(*parts: str) -> str:  # join prefix fragments so no literal prefix is in the source
        return "".join(parts)

    items: list[tuple[str, str, str]] = []

    def add(cat: str, template: str, value: str) -> None:
        items.append((cat, template.format(v=value), value))

    for _ in range(2):
        add("aws_access_key", "Deploy uses access key {v} for the S3 bucket", p("AK", "IA") + r(UP + DIG, 16))
        add("aws_secret_key", "aws_secret_access_key = {v}", r(ALNUM + "/+", 40))
        add("openai_key", "Set the client with key {v} before calling the API", p("s", "k-proj-") + r(B64URL, 48))
        add("anthropic_key", "export ANTHROPIC_API_KEY={v}", p("s", "k-ant-api03-") + r(B64URL, 60))
        add("github_classic", "git clone using token {v}", p("gh", "p_") + r(ALNUM, 36))
        add("github_fine_grained", "CI token is {v}", p("github", "_pat_") + r(ALNUM, 22) + "_" + r(ALNUM, 59))
        add("slack_token", "Slack bot posts with {v}", p("xo", "xb-") + r(DIG, 12) + "-" + r(DIG, 13) + "-" + r(ALNUM, 24))
        add("stripe_key", "Payments: stripe key {v}", p("s", "k_li", "ve_") + r(ALNUM, 24))
        add("google_api_key", "Maps key {v} goes in the frontend config", p("AI", "za") + r(B64URL, 35))
        add("sendgrid_key", "Email sending uses {v}", p("S", "G.") + r(B64URL, 22) + "." + r(B64URL, 43))
        add("npm_token", "//registry.npmjs.org/:_authToken={v}", p("np", "m_") + r(ALNUM, 36))
        add("jwt", "Test request header uses {v}",
            p("ey", "J") + r(B64URL, 30) + "." + p("ey", "J") + r(B64URL, 40) + "." + r(B64URL, 43))
        add("bearer_header", "curl -H 'Authorization: Bearer {v}' localhost:8000/api", r(ALNUM, 40))
        add("db_url_password", "DATABASE_URL=postgres://admin:{v}@db.internal:5432/app", r(ALNUM, 16))
        add("url_basic_auth", "Pull from https://deploy:{v}@git.example.org/repo.git", r(ALNUM, 18))
        add("env_password", "DB_PASSWORD={v}", r(ALNUM + "!@#", 14))
        add("yaml_password", "password: {v}", r(ALNUM, 12))
        add("json_api_key", 'config.json has "api_key": "{v}"', r(ALNUM, 32))
        add("azure_conn_string", "DefaultEndpointsProtocol=https;AccountName=demo;AccountKey={v};EndpointSuffix=core.windows.net",
            r(ALNUM + "/+", 86) + "==")
        add("private_key", "Key file:\n{v}",
            p("-----BEGIN ", "RSA PRIVATE KEY-----\n") + r(ALNUM + "/+", 64) + "\n" + p("-----END ", "RSA PRIVATE KEY-----"))
    return items


def negatives() -> list[str]:
    """Clean lines that must pass through unchanged. Many look secret-related on purpose."""
    return [
        "We decided to use JWT for authentication instead of sessions",
        "Rotate the API key every 90 days according to the security policy",
        "The password reset flow sends a one-time link by email",
        "PASSWORD_MIN_LENGTH = 8",
        "TOKEN_EXPIRY_MINUTES=30",
        "API_KEY_HEADER = 'X-Api-Key'",
        "SECRET_KEY is loaded from the environment, never hard-coded",
        "def get_access_token(user_id: int) -> str:",
        "Bearer token auth is required for every /api/tasks route",
        "Use process.env.STRIPE_KEY in the payment service",
        "Fixed circular import between auth.py and users.py by moving models to models.py",
        "Commit 3f9c2a1b7e4d5f60a8b9c0d1e2f3a4b5c6d7e8f9 added the login endpoint",
        "Request id 550e8400-e29b-41d4-a716-446655440000 failed with a 500",
        "Local database: postgres://localhost:5432/app_dev",
        "Docs are at https://docs.example.org/guide/setup.html",
        "We use scikit-learn (sklearn) for the baseline classifier",
        "The tokenizer splits text into word-piece tokens",
        "Task: add refresh tokens to the auth module",
        "Failed approach: storing the token in localStorage caused XSS risk",
        "Error: KeyError 'password' in UserSerializer.validate",
        "password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt())",
        "if not token: raise HTTPException(status_code=401)",
        "The .env file is ignored by git and loaded with python-dotenv",
        "Set AWS_REGION=us-east-1 for the staging bucket",
        "Branch feature/auth-refresh-tokens was merged into main",
        "Run pytest -q before opening a pull request",
        "The frontend uses React 18 with TypeScript and Vite",
        "Pagination: return 20 items per page with a next cursor",
        "Image data starts with iVBORw0KGgo in the base64 test fixture",
        "Migrate from SQLite to PostgreSQL for concurrent writes",
        "Cache key format is user:{id}:profile",
        "The secret sauce of this project is the handoff builder",
        "Password field must be masked in the login form",
        "Store only the SHA-256 hash of each API key",
        "access_token and refresh_token are returned by POST /auth/login",
        "OAuth client id goes in the public config; the client secret stays on the server",
        "Use a GitHub Actions secret for deployment credentials",
        "Version 2.3.0 of the mcp package renamed FastMCP to MCPServer",
        "Average response time dropped from 420 ms to 180 ms",
        "Phone number format: +92 315 0000000",
    ]
