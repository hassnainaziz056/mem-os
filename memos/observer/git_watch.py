"""Git commit, branch-switch and push detection using GitPython.

Pushes are seen without any GitHub login: `git push` moves the local copy of the
online branch (e.g. `origin/main`, a remote-tracking ref). When that ref moves to a
new commit, a `push` event is recorded. `git fetch`/`git pull` also move it, so the
event means "this commit is now online", not always "you pushed it"."""
from git import Repo
from git.exc import GitCommandError

from memos.security.secrets import redact
from memos.storage.db import Store


def _branch_name(repo: Repo) -> str | None:
    """Current branch, `HEAD@<sha7>` when detached, or None before the first commit."""
    if repo.head.is_detached:
        return f"HEAD@{repo.head.commit.hexsha[:7]}"
    return repo.active_branch.name


def remote_ref(repo: Repo):
    """The online copy of the current branch (its upstream, else origin/<branch>), or None
    for a detached HEAD, a repo without remotes, or a branch never pushed."""
    if repo.head.is_detached:
        return None
    try:
        branch = repo.active_branch
        ref = branch.tracking_branch()
        if ref is not None and ref.is_valid():
            return ref
        for remote in repo.remotes:
            if remote.name == "origin":
                for r in remote.refs:
                    if r.remote_head == branch.name:
                        return r
    except (TypeError, ValueError, GitCommandError):
        return None
    return None


def _ref_state(repo: Repo) -> tuple[str | None, str | None]:
    """(name, sha) of the current branch's online copy, e.g. ("origin/main", "ab12..")."""
    ref = remote_ref(repo)
    if ref is None:
        return None, None
    try:
        return ref.name, ref.commit.hexsha
    except ValueError:
        return ref.name, None


def online_commits(repo_path, branches, limit: int = 5000) -> dict[str, set[str] | None]:
    """For each branch name: the commits already on its online copy, or None when the
    branch has none (no remote, never pushed, or not a Git repo). Read-only."""
    out: dict[str, set[str] | None] = {b: None for b in branches}
    try:
        repo = Repo(repo_path)
    except Exception:  # not a Git repo (InvalidGitRepositoryError, NoSuchPathError)
        return out
    with repo:
        for b in out:
            ref = None
            try:
                head = repo.heads[b] if b in repo.heads else None
                ref = head.tracking_branch() if head is not None else None
                if ref is None or not ref.is_valid():
                    ref = next((r for r in (repo.remotes.origin.refs if "origin" in repo.remotes else [])
                                if r.remote_head == b), None)
                if ref is not None:
                    out[b] = set(repo.git.rev_list(ref.name, f"--max-count={limit}").split())
            except (GitCommandError, ValueError, IndexError, AttributeError):
                out[b] = None
    return out


def commit_files(repo_path, shas, batch: int = 200) -> dict[str, dict]:
    """For each commit sha: {"files": [paths it changed], "committed_at": ISO time}. Paths are
    relative to the repo with forward slashes, like file events; a merge lists what it changed
    against its first parent. Commits that no longer exist are left out, and so is everything
    when the folder is not a Git repo. Read-only."""
    out: dict[str, dict] = {}
    try:
        repo = Repo(repo_path)
    except Exception:  # not a Git repo (InvalidGitRepositoryError, NoSuchPathError)
        return out
    with repo:
        known = []
        for sha in dict.fromkeys(shas):  # unique, order kept
            try:  # one long-running `git cat-file` answers all of these
                if repo.odb.info(bytes.fromhex(sha)).type == b"commit":
                    known.append(sha)
            except Exception:  # history rewritten (commit gone) or not a full hex sha
                continue
        for i in range(0, len(known), batch):
            try:
                text = repo.git(c="core.quotepath=off").log(
                    "--no-walk=unsorted", "--name-only", "--no-renames", "--diff-merges=first-parent",
                    "--format=%x01%H %cI", *known[i:i + batch], "--")
            except GitCommandError:
                continue
            for block in text.split("\x01")[1:]:
                head, *files = block.strip("\n").split("\n")
                sha, _, when = head.partition(" ")
                out[sha] = {"files": [f for f in files if f], "committed_at": when}
    return out


def uncommitted_files(repo_path) -> set[str] | None:
    """Paths `git status` lists right now: changed, staged, deleted or new (untracked) files,
    relative to the repo with forward slashes. Empty when there is nothing to commit; None when
    the folder is not a Git repo. Read-only."""
    try:
        repo = Repo(repo_path)
    except Exception:  # not a Git repo (InvalidGitRepositoryError, NoSuchPathError)
        return None
    with repo:
        try:
            text = repo.git.status("--porcelain=v1", "-z", "--untracked-files=all")
        except GitCommandError:
            return None
    out, parts = set(), text.split("\0")
    i = 0
    while i < len(parts):
        entry = parts[i]
        if len(entry) > 3:
            out.add(entry[3:])
            if entry[0] in "RC":  # a rename or copy: the next entry is the old name
                i += 1
                if i < len(parts) and parts[i]:
                    out.add(parts[i])
        i += 1
    return out


def _head_sha(repo: Repo) -> str | None:
    try:
        return repo.head.commit.hexsha
    except ValueError:  # no commits yet
        return None


class GitTracker:
    """Polls the repository and records new commits, branch switches and pushes as events."""

    def __init__(self, store: Store, repo: Repo | None = None):
        self.store = store
        self.repo = repo or Repo(store.repo)
        self.branch = _branch_name(self.repo)
        # resume from the last commit already recorded, so a restart does not duplicate
        # events; with none recorded, start at the current HEAD (no history backfill)
        self.last_sha = self._last_recorded_commit() or _head_sha(self.repo)
        # the online copy of the branch; resume from the last recorded push of the same ref
        self.remote_name, self.remote_sha = _ref_state(self.repo)
        if self.remote_name:
            self.remote_sha = self._last_recorded_push(self.remote_name) or self.remote_sha

    def _last_recorded_commit(self) -> str | None:
        row = self.store.conn.execute(
            "SELECT commit_hash FROM events WHERE kind='commit' AND commit_hash IS NOT NULL"
            " ORDER BY created_at DESC, id DESC LIMIT 1"
        ).fetchone()
        return row["commit_hash"] if row else None

    def _last_recorded_push(self, ref_name: str) -> str | None:
        row = self.store.conn.execute(
            "SELECT commit_hash FROM events WHERE kind='push' AND path=? AND commit_hash IS NOT NULL"
            " ORDER BY created_at DESC, id DESC LIMIT 1", (ref_name,)
        ).fetchone()
        return row["commit_hash"] if row else None

    def poll(self) -> list[int]:
        """Record anything that changed since the last poll; return the new event ids."""
        ids = []
        branch = _branch_name(self.repo)
        switched = branch != self.branch
        if switched:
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
        ids += self._poll_push(branch, switched)
        return ids

    def _poll_push(self, branch: str | None, switched: bool) -> list[int]:
        """Record a push when the branch's online copy moved to a new commit."""
        name, sha = _ref_state(self.repo)
        if name != self.remote_name:
            # another branch: start following its online copy without recording anything;
            # same branch: it was just put online for the first time (`git push -u`)
            first_push = not switched and name is not None and self.remote_name is None
            self.remote_name, self.remote_sha = name, sha
            if not (first_push and sha):
                return []
            return [self.store.add_event("push", path=name, branch=branch, commit_hash=sha,
                                         detail="branch now online")]
        old = self.remote_sha
        if not sha or sha == old:
            return []
        self.remote_sha = sha
        try:
            count = int(self.repo.git.rev_list("--count", f"{old}..{sha}" if old else sha))
        except GitCommandError:  # old commit no longer exists locally: count just the new tip
            count = 1
        detail = (f"{count} commit{'s' if count != 1 else ''} now online" if count
                  else "online copy moved back to an older commit")  # e.g. a force push
        return [self.store.add_event("push", path=name, branch=branch, commit_hash=sha, detail=detail)]

    def _new_commits(self, head: str) -> list:
        """Commits reachable from HEAD but not from the last seen commit, oldest first."""
        if self.last_sha is None:
            return list(self.repo.iter_commits(head))[::-1]
        try:
            return list(self.repo.iter_commits(f"{self.last_sha}..{head}"))[::-1]
        except GitCommandError:  # last commit no longer exists (e.g. history rewritten)
            return [self.repo.commit(head)]
