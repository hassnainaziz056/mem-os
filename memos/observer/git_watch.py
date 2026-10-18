"""Git commit and branch-switch detection using GitPython."""
from git import Repo
from git.exc import GitCommandError

from memos.security.secrets import redact
from memos.storage.db import Store


def _branch_name(repo: Repo) -> str | None:
    """Current branch, `HEAD@<sha7>` when detached, or None before the first commit."""
    if repo.head.is_detached:
        return f"HEAD@{repo.head.commit.hexsha[:7]}"
    return repo.active_branch.name


def _head_sha(repo: Repo) -> str | None:
    try:
        return repo.head.commit.hexsha
    except ValueError:  # no commits yet
        return None


class GitTracker:
    """Polls the repository and records new commits and branch switches as events."""

    def __init__(self, store: Store, repo: Repo | None = None):
        self.store = store
        self.repo = repo or Repo(store.repo)
        self.branch = _branch_name(self.repo)
        # resume from the last commit already recorded, so a restart does not duplicate
        # events; with none recorded, start at the current HEAD (no history backfill)
        self.last_sha = self._last_recorded_commit() or _head_sha(self.repo)

    def _last_recorded_commit(self) -> str | None:
        row = self.store.conn.execute(
            "SELECT commit_hash FROM events WHERE kind='commit' AND commit_hash IS NOT NULL"
            " ORDER BY created_at DESC, id DESC LIMIT 1"
        ).fetchone()
        return row["commit_hash"] if row else None

    def poll(self) -> list[int]:
        """Record anything that changed since the last poll; return the new event ids."""
        ids = []
        branch = _branch_name(self.repo)
        if branch != self.branch:
            ids.append(self.store.add_event("branch_switch", branch=branch,
                                            detail=f"from {self.branch}"))
            self.branch = branch

        head = _head_sha(self.repo)
        if head and head != self.last_sha:
            for commit in self._new_commits(head):
                message, _ = redact(str(commit.summary))
                ids.append(self.store.add_event("commit", branch=branch,
                                                commit_hash=commit.hexsha, detail=message))
            self.last_sha = head
        return ids

    def _new_commits(self, head: str) -> list:
        """Commits reachable from HEAD but not from the last seen commit, oldest first."""
        if self.last_sha is None:
            return list(self.repo.iter_commits(head))[::-1]
        try:
            return list(self.repo.iter_commits(f"{self.last_sha}..{head}"))[::-1]
        except GitCommandError:  # last commit no longer exists (e.g. history rewritten)
            return [self.repo.commit(head)]
