---
name: sssd-pr-conflicts
description: >-
  Resolves conflicts in SSSD autobackport PRs (sssd-bot "[autobackport: ...]"
  pull requests whose commits are marked CONFLICT!): reads the PR metadata,
  clones SSSD/sssd under ~/git/@REVIEWS/sssd-pr<N>, adds the sssd-bot fork
  remote, checks out the backport branch (conflict markers are committed in the
  bot's commits), reconstructs the three sides (target branch, original PR
  commits listed in the PR body, conflicted tree) and suggests a per-hunk
  resolution that keeps the original commit's intent without dragging in
  master-only context. Pushing (git push --force to the bot fork) happens only
  when the user explicitly asks. Use when the user pastes a github.com/SSSD/sssd
  backport PR URL with conflicts, mentions sssd autobackport conflicts,
  CONFLICT! commits, sssd-bot backport branch, or asks how to resolve conflicts
  on an SSSD PR.
---

# SSSD PR conflict resolution (sssd-bot autobackports)

SSSD autobackport PRs are opened by `sssd-bot` against a stable branch
(`sssd-2-10`, …) with title `[autobackport: <branch>] …`. When the cherry-pick
does not apply, the bot **commits the conflict markers** into the backport
branch and the PR body explains how to fix it: fetch the bot's fork branch,
resolve, then force-push back.

> **NEVER push** (`git push` / `git push --force` to the bot fork or any
> remote) unless the user explicitly asks for it in the current conversation.
> Default mode is **clone + analyze + suggest**; edit files only when asked,
> push only when told to. Fetching is always fine.

Scope: sssd-bot autobackport PRs. A regular contributor PR that merely fails
to merge does not have committed markers and is out of scope.

---

## 1. Read the PR

```bash
gh pr view <N> --repo SSSD/sssd --json number,title,author,baseRefName,headRefName,headRepositoryOwner,headRefOid,body
```

From the JSON collect:

| Field | Use |
|-------|----|
| `headRepositoryOwner` / `headRefName` | fork to fetch from (usually `sssd-bot` / `SSSD-sssd-backport-pr<orig>-to-<branch>`) |
| `baseRefName` | target stable branch |
| `body` → "Original commits" | full SHAs of the cherry-picked source commits (authoritative intended content) |
| `body` → "Backported commits" | which bot commits carry `CONFLICT!` |
| `body` → "Conflicting Files Information" | files to check, incl. deleted-and-re-added files |

If the body has no "resolve conflicts" caution, the PR is not conflicted —
say so and stop.

## 2. Clone under ~/git/@REVIEWS

```bash
git clone https://github.com/SSSD/sssd.git ~/git/@REVIEWS/sssd-pr<N>   # reuse the dir if it exists
cd ~/git/@REVIEWS/sssd-pr<N>
git remote add <fork-owner> git@github.com:<fork-owner>/sssd.git        # per PR instructions (SSH; push needs it)
git fetch <fork-owner> refs/heads/<headRefName>
git checkout -b <headRefName> FETCH_HEAD
git fetch origin <baseRefName>                                          # current target branch
```

`gh` is authenticated as jakub-vavra-cz and SSH to github.com works, so the
SSH fork remote works for fetch and (later) push.

The original commits are normally already in the clone (merged to `master`).
If a body SHA is missing locally, fall back to
`git fetch origin refs/pull/<orig-N>/head` — but treat the **body SHAs as
authoritative**; `refs/pull/N/head` can point at a stale force-pushed branch
state that differs from what the bot backported.

## 3. Locate the conflicts

The markers are committed, so grep the checkout (not `git status`):

```bash
git grep -n '^<<<<<<<\|^=======$\|^>>>>>>>' -- src/
```

Marker format: `<<<<<<< HEAD` = target-branch side at backport time;
`>>>>>>> <short-sha> (<subject>)` names the original commit. The bot branch
tip is the conflicted commit, so `HEAD^` **is** the target-branch side.

## 4. Reconstruct the three sides per conflicted file

```bash
git show HEAD^ --stat                     # target-branch side (ours)
git show <orig-sha> -- <file>             # the intended change (the payload)
git show <orig-sha>:<file>                # original file content (theirs)
```

Then classify every block inside each `<<<<<<< … >>>>>>>` region:

| Block | Decision |
|-------|----------|
| HEAD-side code that the clean part of the cherry-pick already applied elsewhere (e.g. helpers the original commit *moved* to the top of the file) | **Drop** — duplicate of the moved copy |
| HEAD-side code present on the target branch and untouched by the original diff | **Keep** |
| Theirs-side lines that appear as `+` in `git show <orig-sha> -- <file>` | **Keep** — this is the backport payload |
| Theirs-side lines that exist only in the original (master-based) file, are absent from the target branch, and are **not** added by the original diff | **Drop** — master-only context that leaked into the conflict region; it is not part of this backport |
| Files listed as deleted-and-re-added in the PR body | Check whether the target branch deleted them; usually keep the target-branch state and re-apply only the original diff |

Present the suggestion per conflict region: what to delete (with line ranges
from the checkout), what to keep, and why (which rule above). Post-marker
content is shared context and usually already correct.

## 5. Apply (only if the user asks)

Edit the file(s) in the checkout, removing all marker lines and the
classified blocks. Then verify:

```bash
git grep -n '^<<<<<<<\|^=======$\|^>>>>>>>' -- src/     # must be empty
python3 -m py_compile src/tests/system/tests/test_ad.py  # syntax gate for changed .py files
git diff origin/<baseRefName>..HEAD --stat               # should approximate the original commit's diffstat
```

For SSSD system-test files follow
[write-sssd-system-tests](../write-sssd-system-tests/SKILL.md) and lint per
[run-python-static-code-analysis](../run-python-static-code-analysis/SKILL.md).

Commit the resolution by amending the conflicted commit and dropping the
`CONFLICT! ` prefix from its subject (keep the rest of the message):

```bash
git add <files>
git commit --amend
```

## 6. Push — ONLY on explicit request

When the user explicitly asks to push the resolution, use exactly the command
the PR body documents:

```bash
git push <fork-owner> <headRefName> --force
```

Never run this on your own initiative, never as part of "apply", and confirm
the target remote/branch in the output before declaring success.

Related: [review-changes](../review-changes/SKILL.md) for linting the resolved
diff, [is-merged](../is-merged/SKILL.md) for checking what already landed on
the target branch.
