"""Demo: the secret filter and the review queue, through the REST API (`memos api` must be running).

Usage (from the mem-os folder):
    python demo/secret_and_review.py

1. Saves a note that contains a freshly generated fake OpenAI-style key and a password, then
   prints what was actually stored: both are replaced by [REDACTED...] before they reach SQLite.
2. Saves one memory with confidence needs_review, so it appears in the dashboard's Review queue,
   where you approve or reject it.
"""
import json
import secrets
import urllib.request

API = "http://127.0.0.1:8765"


def call(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def main() -> None:
    fake_key = "sk-proj-" + secrets.token_hex(16)  # generated now, not a real key
    text = f"Seed script needs the staging OpenAI key {fake_key} and DB_PASSWORD=demo-{secrets.token_hex(3)}."
    print("1) Secret filter\n   sent:   ", text)
    saved = call("POST", "/api/memories", {"type": "state_note", "content": text, "source": "developer"})
    stored = call("GET", f"/api/memories/{saved['id']}")["content"]
    print("   stored: ", stored)
    print("   found:  ", ", ".join(saved["redacted"]) or "nothing")

    note = ("Existing tasks created before ownership have owner_id NULL; they should probably stay "
            "hidden from every user until an admin assigns them.")
    saved = call("POST", "/api/memories", {"type": "decision", "content": note, "source": "claude-code (new session)",
                                          "confidence": "needs_review"})
    print(f"\n2) Review queue: memory #{saved['id']} saved as needs_review. Open the dashboard's "
          "Review queue tab to approve or reject it.")


if __name__ == "__main__":
    main()
