---
name: calendar
description: "Use when asked for today/tomorrow meetings. RSVP digest."
version: 1.0.0
author: Jakub Vávra
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [calendar, google-workspace, meetings, planning]
    related_skills: [agenda, google-workspace, done]
---

# Calendar

Answer "what is on my calendar today and tomorrow" from the **google-workspace** MCP
server, grouped by RSVP status, with the user's standing noise rules applied.

## When to Use

- "what's my day look like", "any meetings today/tomorrow", "how much is on tomorrow"
- before planning a ticket or a focus block, when the answer depends on free time
- a standup/review reminder needs to be checked against what is actually accepted

Not for: writing the calendar (accepting/declining/moving events — explicit ask, see
Gotchas), and not for deadlines — those live in Jira, use the `agenda` skill.

## Default question

The default ask (use it when the request is vague, e.g. "what's my day look like"):

> What is accepted, tentative and unanswered **today and tomorrow**, excluding Lunch
> and afternoon out-of-office blocks, and treating "Google meet online [Standup]
> SSSD Core" as the Slack offline sync it is?

## Step 1 — resolve the window (never hardcode dates)

```bash
TZ=Europe/Prague date '+%Y-%m-%d %H:%M %A'
```

- today: `time_min` = now if the user asks "what's left today", else local midnight
- tomorrow: the **next weekday**, never the literal next calendar day — Friday resolves
  to Monday, and a Sat/Sun query also resolves to Monday; an explicitly named date
  (e.g. "Saturday") is taken literally
- `time_max` = midnight **after** tomorrow as defined above (exclusive end)
- build RFC3339 with an explicit `+01:00` / `+02:00` offset; never omit the offset

## Step 2 — fetch

`mcp__google_workspace__get_events` with:

| param | value |
|---|---|
| `calendar_id` | `primary` (ask the user before adding others) |
| `time_min` / `time_max` | the window from step 1 |
| `detailed` | **true** — `Attendee Details` is the only place the user's own RSVP appears |
| `single_events` | true (expand recurring series) |
| `max_results` | 50 |

Two groups of calendars show up: personal events (no attendees) and invites from
other people's calendars (e.g. organizer `rhel-idm-sssd <c_...@group.calendar.google.com>`).

## Step 3 — the user's own RSVP

Pull **only the `jvavra@redhat.com` line** out of `Attendee Details`. Every other
attendee's status is noise for this digest.

| `Attendee Details` value | bucket |
|---|---|
| `accepted` | **Accepted*http://localhost:14321/callback?code=s-1CzmqaDxi7PYwTvBmSZak12_eiouAGAg3txQg4gj4&state=qH6NyGIevXw2YNmneRyX5Q* |
| `tentative` | **Tentative** |
| `needsAction` | **Unanswered** |
| `declined` | dropped (count it in the footer) |

No `Attendees` / no `Attendee Details` = the user's own block (`Focus time`, `Lunch`,
`Out of office`, working location) — not an invite, no RSVP to report.

## Step 4 — filter (standing rules)

Drop, and say how many you dropped in one footer line rather than listing them:

- `Event Type: workingLocation` — e.g. the all-day "Home" block
- title containing **Lunch** (the 12:00–12:30 `Lunch` block is the usual one)
- `Event Type: outOfOffice` — especially the **afternoon** ones (start ≥ 12:00 local,
  e.g. 15:00–23:50). A morning OOO block is the same noise; drop it too and mention it
  only if it swallows a meeting
- `Event Type: focusTime` — not a meeting; mention the total focus hours in the footer
  if useful, never in the three meeting buckets
- `status: cancelled`

`needsAction` **does not** mean junk — an unanswered invite is the most actionable row
in the digest, so keep it even when it came from a group calendar.

## Step 5 — special case: the SSSD standup series

Event `Google meet online [Standup] SSSD Core` (organizer `rhel-idm-sssd`, 15 min,
recurring) is **not a meeting to attend** — it is the team's Slack offline sync. Its
description confirms it ("we meet asynchronously … via Slack", `Slack Channel:
#rhel-idm-sssd-core`).

- never put it in Accepted/Tentative/Unanswered
- one line in a separate `Slack sync` section: the time and the action —
  "post your 2-minute update in **#rhel-idm-sssd-core** (board current, blockers named)"
- if it is the only calendar entry and nothing else is happening, say so plainly:
  "nothing to attend, just the Slack update"

## Step 6 — output

```
Today — Fri 2026-12-11
Accepted
  14:00–14:30  Weekly sync — ppovolna@redhat.com, meet.google.com/xxx
Tentative
  —
Unanswered
  15:15–15:30  Sprint review — organizer, no response yet

Tomorrow — Mon 2026-12-14
  no meetings

Slack sync
  15:15  SSSD Core standup → post update in #rhel-idm-sssd-core

Filtered: Lunch ×1, afternoon OOO ×1, Home ×1, focus 2h50m
```

Rules for the body:

- local `HH:MM–HH:MM` in **Europe/Prague**, 24h — the API may return `Europe/Vienna`
  for other people's series; the explicit offset is authoritative, the zone name is not
- title, then organizer and/or meeting link, one line per meeting
- empty bucket → `—`, empty day → `no meetings` (do not invent a table)
- keep it a short digest: no per-meeting agendas, no attendee lists, no descriptions
  unless the user asks for one
- offer the next step only once (e.g. "want me to accept the unanswered one?") and only
  when something is unanswered

## Gotchas

- A recurring series can carry **different descriptions per instance** (the Monday
  standup has a Meet link, the Thursday one says async/Slack). Read the instance, not
  the series.
- Same series, different calendars: the user's ``needsAction`` on one occurrence and
  ``tentative`` on the next is normal — report per occurrence.
- All-day events (`Starts: 2026-12-11` with no time) are working location / OOO / PTO,
  never meetings.
- If `get_events` returns fewer events than expected, re-query with a wider window
  before concluding the day is empty.
- Writing to the calendar (accept, decline, reschedule) is a separate, explicit ask —
  this skill only reads. Use `mcp__google_workspace__manage_event` when the user asks
  for a change, and confirm the event title and time before writing.
