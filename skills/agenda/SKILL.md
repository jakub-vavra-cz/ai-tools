---
name: agenda
description: "Daily agenda: activity, reviews, sprint tickets, calendar."
---

# Agenda



**No subagents:** call every MCP tool directly in this conversation — "in parallel" means issuing the independent tool calls together in one message. Do **not** delegate any part of this skill to subagents or background agents (Task tool); spawning a subagent is slower than running the calls directly.


## Hostnames (`~/git/ai-tools.env`)

Resolve `${GITLAB_HOST}`, `${JENKINS_URL}`, `${DOCS_IDMCI_URL}`, and other Scope A
hosts from `~/git/ai-tools.env` (see [ai-tools README](../../README.md#internal-hostnames-gitai-toolsenvironment)).
Do not invent or hardcode internal hostnames in commands or tracked files.

Related skills: [jira-cli-mcp](../jira-cli-mcp/SKILL.md), [review-changes](../review-changes/SKILL.md), [calendar](../calendar/SKILL.md).

Builds a daily work agenda from: last workday repo/file activity via worklog MCP `worklog_workspace_activity`, review-requested PR/MR queues via git-stats MCP `git_stats_reviews`, unfinished Jira sprint tickets via jira-cli MCP `jira_agenda`, and — when the google-workspace MCP server is connected — today's calendar events via `get_events`. Use when the user asks for an agenda, morning standup prep, what they worked on yesterday, pending reviews, or current sprint tickets.

Produce a concise daily agenda in four sections (the fourth only when google-workspace MCP is connected). Run all data-gathering steps **in parallel** where possible, then assemble the report.

---

## 1. Last workday — workspace activity

Use MCP server **`user-worklog`**, tool **`worklog_workspace_activity`** (same as `worklog activity --json`). Read the tool schema before calling.

### Fetch activity

One call computes the previous Mon–Fri workday, scans the git workspace, and returns repos, files, and commits:

```json
{}
```

Defaults: workspace from `GIT_PATH` env (else `~/git`); previous workday; `max_repos` 8; `max_files_per_repo` 10; `max_commits_per_repo` 10; `@*` scratch dirs excluded.

Optional overrides:

| Parameter | Use |
|-----------|-----|
| `workspaces` | Array of roots when not using default `GIT_PATH` |
| `workday` | ISO date (`YYYY-MM-DD`) instead of auto last workday |
| `max_repos`, `max_files_per_repo`, `max_commits_per_repo` | Scan limits |
| `include_scratch_dirs` | `true` to include `@*` dirs |

Do **not** run shell `find`/`ls -ltr`/`git log` for this section — `worklog_workspace_activity` replaces them.

### Use the response

| Field | Use |
|-------|-----|
| `workday` | Report header date (Yesterday section) |
| `active_repos[]` | Repos touched that day |
| `active_repos[].name` | Repo name in report |
| `active_repos[].commits[]` | `hash`, `subject` — one-line commit notes |
| `active_repos[].files[]` | `path` — notable files (sample of `file_count`) |
| `active_repos[].file_count`, `commit_count` | Summary when lists are truncated |
| `no_activity_on_workday` | When `true`, say no repos matched |
| `recent_repos[]` | Fallback context when `no_activity_on_workday` (newest dirs per workspace) |
| `errors[]` | Non-fatal workspace issues |

If `ok: false`, report the `error` string and continue with reviews/Jira.

### Present in the report

Per active repo: name, commit subjects, and 1–2 notable file paths. When `no_activity_on_workday`, mention the newest entries from `recent_repos` instead.

---

## 2. Pull requests awaiting my review

Use MCP server **`user-git-stats`**, tool **`git_stats_reviews`** (same as `git-stats reviews --json`). Read the tool schema before calling.

### Fetch review queue

One call returns open GitHub PRs and GitLab MRs where you are a reviewer, including ones you already reviewed so each row can show whether your review is done:

```json
{
  "include_reviewed": true
}
```

Defaults: both `github` and `gitlab`; `github_limit` 20; `gitlab_limit` 30; `gitlab_host` `${GITLAB_HOST}`; drafts excluded from GitLab `items` (listed under `drafts` instead). The response also carries the GitHub-only `waiting_review` section: team PRs labelled `Waiting for review` with no reviewer assigned (per-repo label rules from `GIT_STATS_WAITING_REVIEW`; defaults: `SSSD/sssd` = `Tests` + `Waiting for review`, `SSSD/sssd-test-framework` and `SSSD/sssd-ci-containers` = `Waiting for review`).

Optional overrides:

| Parameter | Use |
|-----------|-----|
| `hosts` | `["github"]`, `["gitlab"]`, or both |
| `github_limit`, `gitlab_limit` | Per-host caps |
| `include_drafts` | `true` to merge GitLab drafts into `items` |
| `dirs` | Limit repo-scan fallback to named `GIT_PATH` children |
| `include_all` | `true` for closed/merged PRs/MRs |
| `include_reviewed` | `true` (agenda default) adds open PRs/MRs where your review is already done; omit/`false` for the pending-only queue |

Do **not** run `gh search prs` or `glab api` for this section — `git_stats_reviews` replaces them (with per-repo `gh`/`glab` fallbacks inside the tool).

### Use the response

| Field | Use |
|-------|-----|
| `github.review_requested.items[]` | GitHub PRs — `ref`, `title`, `url`, `updated_at`, `labels`, `my_review`, `my_review_done` |
| `gitlab.review_requested.items[]` | GitLab MRs (non-draft), same fields |
| `github.waiting_review.items[]` | GitHub-only: open PRs matching a repo's label rules with **no reviewer assigned** — `ref`, `title`, `url`, `updated_at`, `labels` (no `my_review`); `gitlab.waiting_review` is always an empty stub |
| `items[].labels` | Label names (may be empty) |
| `items[].my_review` | `pending`, `approved`, `changes_requested`, `commented`, `reviewed`; absent when unknown (repo-scan/REST fallback) |
| `items[].my_review_done` | `true` = you already submitted a verdict; `false` = still to do (incl. re-requested after a verdict) |
| `gitlab.review_requested.drafts[]` | Draft/WIP MRs — mention separately when `items` is empty |
| `github.ok`, `gitlab.ok` | Per-host success |
| `github.error`, `gitlab.error` | Per-host failure message |
| `errors[]` | Non-fatal issues (`host`, `category`, `message`) |

If top-level `ok: false`, report the `error` string and continue with Jira.

### Present in the report

Split **GitHub** and **GitLab** subsections. Per item: `[ref](url) — title`, then ` — **review todo**` / ` — review done (<my_review>)` from `my_review_done` / `my_review` (omit the marker when `my_review` is absent), then labels as `` `label` `` tags when non-empty. Pending items come first (the tool already orders them). Say "None" when a host's `items` is empty. Mention GitLab `drafts` only when there are no non-draft MRs (or when the user asked for drafts).

Under the **GitHub** subsection, add a **Waiting for review (no reviewer)** block listing `github.waiting_review.items[]` the same way (no review-todo/done markers — these PRs have no reviewer yet). Say "None" when empty.

For a fuller queue (authored PRs with changes requested / no reviewer), use `git_stats` with all categories instead.

---

## 3. Jira — current sprint tickets

Use MCP server **`user-jira-cli`**, tool **`jira_agenda`** (same as `jira-cli agenda --json`). Read the tool schema before calling.

### Fetch agenda

One call resolves the active SSSD sprint, lists your unfinished issues, partitions them, and annotates roles:

```json
{
  "refresh_sprint_cache": true
}
```

Defaults (override only when the user asks): `sprint_pattern` `*-IDM-SSSD*cor*-S*`, `sprint_project` `IDM`, `preferred_board` `rhel-idm-sssd-core`, `max_results` 50.

Optional overrides: `sprint` (id or name), `sprint_pattern`, `sprint_project`, `preferred_board`, `show_story_points`.

### Use the response

| Field | Use |
|-------|-----|
| `sprint.name`, `sprint.id`, `sprint.board_name` | Report header |
| `fallback_used` | Note when `true` (sprint filter empty; used `openSprints()` fallback) |
| `sections.in_progress` | **In Progress** tickets (already sorted by `updated` desc) |
| `sections.other_open` | Other unfinished tickets |
| `sections.contributor` | Tickets where you are **Contributor** only |
| `issues[].key`, `fields.summary`, `fields.status.name` | Ticket lines |
| `issues[].my_roles` | Role hint (Assignee, Developer, …) |
| `issues[].git_pull_request` | MR/PR link when set on the ticket |

Do **not** call `jira_list_sprints` or `jira_list_mine` for agenda ticket data — `jira_agenda` handles sprint resolution, querying, sorting, and sectioning.

### Present in the report

Link format: `https://redhat.atlassian.net/browse/<KEY>` (adjust host if `JIRA_URL` differs).

Per ticket, include summary; add status for non–In Progress items; add `my_roles` and `git_pull_request` when useful.

---

## 4. Calendar — today's events (only if google-workspace MCP is available)

First check availability: `manage_connections(action="status", query="google")` (or `tool_search` for a `google_workspace` tool). If the **google-workspace** MCP server is not connected, skip this section entirely — say so in one line at most, and do not fail the agenda over it. If it is connected, fetch today's meetings with MCP tool **`mcp__google_workspace__get_events`**:

```json
{
  "calendar_id": "primary",
  "time_min": "<today 00:00 Europe/Prague, RFC3339 with explicit +01:00/+02:00 offset>",
  "time_max": "<tomorrow 00:00 Europe/Prague, exclusive>",
  "detailed": true,
  "single_events": true,
  "max_results": 50
}
```

Resolve "today" via `TZ=Europe/Prague date` — never hardcode dates. For the full filtering, RSVP, and standup-special-case rules, follow the **calendar** skill ([calendar/SKILL.md](../calendar/SKILL.md)); the summary here is the minimum:

- Pull only the `jvavra@redhat.com` line from `Attendee Details`; bucket events into **Accepted / Tentative / Unanswered**; drop `declined` (count it in the footer).
- Drop noise with a one-line footer count: `workingLocation` (e.g. "Home"), titles containing **Lunch**, `outOfOffice` (afternoon ones especially), `focusTime` (mention total focus hours in the footer), `cancelled`. All-day events with no time are never meetings.
- `Google meet online [Standup] SSSD Core` is the team's Slack offline sync, not a meeting — list it separately as "post update in #rhel-idm-sssd-core".
- Print times as local `HH:MM–HH:MM` Europe/Prague, 24h; the explicit API offset is authoritative over a returned `Europe/Vienna` zone name. This skill only **reads** — never accept/decline/reschedule as part of the agenda.

In the report, keep this section to a compact digest: one line per meeting (time, title, organizer or meet link), no attendee lists or descriptions.

---

## Report template

Use this structure:

```markdown
# Agenda — <weekday>, <date>

## Yesterday (<workday>)
- **Repos:** <repo> — <one-line note: commits, file count, or mtime>
- **Notable files:** <path> (only if useful)

## Reviews waiting on me
### GitHub
- [owner/repo#N](url) — title — **review todo** `Tests` `no-backport`
- [owner/repo#M](url) — title — review done (changes_requested) `Changes requested`
Waiting for review (no reviewer)
- [SSSD/sssd#K](url) — title `Tests` `Waiting for review`
### GitLab
- [group/project!N](url) — title — **review todo** `bug`

## Today's calendar
Accepted
  14:00–14:30  Weekly sync — organizer, meet link
Tentative
  —
Unanswered
  15:15–15:30  Sprint review — no response yet
Slack sync
  15:15  SSSD Core standup → post update in #rhel-idm-sssd-core

(omit the whole section when google-workspace MCP is not connected)

## Sprint: <sprint name> (<sprint id>) [<board_name>]
### In Progress
- [IDM-1234](url) — summary *(Assignee)*
### Other open
- [IDM-5678](url) — summary (Review)
### Contributor
- [IDM-9999](url) — summary

---
*Generated via agenda skill.*
```

Keep each section short. If a source returned nothing, say "None" rather than omitting the section. If a tool failed (auth, network), say which source and the error in one line.

---

## Checklist

```
Agenda progress:
- [ ] worklog_workspace_activity fetched
- [ ] git_stats_reviews fetched
- [ ] jira_agenda fetched (sprint + tickets)
- [ ] google-workspace availability checked; get_events fetched when connected
- [ ] Report assembled
```
