---
name: run-sssd-tests-idmci
description: >-
  Runs SSSD and related multihost tests via IdM-CI: @TESTRUNS campaigns under
  ~/git/@TESTRUNS/<name>/twd, job metadata.yaml, and `te` (see run-te for CLI/phase
  flags). SSSD system-test (pytest-mh) metadata must be based on the bundled
  ../create-idmci-metadata/pytest-mh-full-env.yaml template — never bend old-type
  metadata with post-hoc pytest-mh.yaml rewrite scripts. For provider: aws, requires
  a valid Kerberos TGT and `aws-saml.py --region=us-east-2 --target-role 099686300931-idmcilteuser
  --session-duration 14400` before provision (the former `099686300931-poweruser` role is gone
  from the SAML assertion; `idmcilteuser` is the LTE role). Prefer `~/git/<fork>/...` paths in metadata
  for local WIP (no sync); `sync-twd-tests` only when metadata still points at init
  clones (`../sssd/...`). Uses `clean-twd` on test re-runs only,
  `te-test-summary` for the pytest short summary, `jenkins-to-testrun` for Jenkins
  reproduction setup, `idmci-rerun-failed` to re-run only failed tests, and
  `decompress-logs` for manual gzip artifact dumps. Always create or update
  `twd/AGENT-HANDOFF.md` to track campaign progress, provision time, and failed
  tests. Also covers pytest-mh / sssd-test-framework and in-repo pytest when not
  using cloud provision. Use for @TESTRUNS, twd, idm-ci, metadata.yaml, mrack,
  clean-twd, sync-twd-tests, te-test-summary, jenkins-to-testrun,
  idmci-rerun-failed, decompress-logs, AGENT-HANDOFF.md, AWS/OpenStack provision,
  or SSSD/sudo system tests.
---

# Run SSSD tests (IdM-CI)


## Hostnames (`~/git/ai-tools.env`)

Resolve `${GITLAB_HOST}`, `${JENKINS_URL}`, `${DOCS_IDMCI_URL}`, and other Scope A
hosts from `~/git/ai-tools.env` (see [ai-tools README](../../README.md#internal-hostnames-gitai-toolsenvironment)).
Do not invent or hardcode internal hostnames in commands or tracked files.

## When this applies

User wants tests **executed** (not just suggested). Run them yourself via the Shell tool, report pass/fail, and diagnose failures. Do not mark the task done while relevant tests are still failing unless the user accepts that.

For **`te` CLI, phase flags, and twd outputs**, use [run-te](../run-te/SKILL.md). For **authoring** SSSD system tests, use [write-sssd-system-tests](../write-sssd-system-tests/SKILL.md). For **running metadata on Jenkins** (`trigger-test-suite-tool`), use [run-idm-jenkins](../run-idm-jenkins/SKILL.md). For **Python lint/format** after edits, use [run-python-static-code-analysis](../run-python-static-code-analysis/SKILL.md).

Approved CLIs from [ai-tools/tools](../../tools/README.md) (install once: `pip install -e ~/git/ai-tools/tools`). Use these instead of ad-hoc `rsync` / `rm` / scraping `runner.log`:

| CLI | When |
|-----|------|
| **`clean-twd`** | Before a **test re-run** on existing hosts (not the first test after `--upto prep`) |
| **`sync-twd-tests`** | Only when metadata still uses init-clone paths (`../sssd/...`, `../sudo-tests/...`). **Skip** when `pytest-mh:` / `pytests:` already point at `~/git/<fork>/...` — edits in the fork run directly. No `--delete`. Do not symlink. |
| **`te-test-summary`** | After a test phase: last pytest short summary, `rc`, PASSED/FAILED names. Do not paste the whole `runner.log`. |
| **`idmci-rerun-failed`** | After a failed test phase: `clean-twd` + optional overlay + re-run only FAILED tests |
| **`jenkins-to-testrun`** | From a Jenkins build URL: pull artifacts, decompress, create `@TESTRUNS/<campaign>/twd/metadata.yaml` |
| **`artifact-grep`** | Search artifact dumps / twd for resolve, offline, assertion, traceback patterns |
| **`decompress-logs`** | On manual artifact dumps when `runner.log` or `logs/*` are gzip or unreadable |

---

## @TESTRUNS workspaces (`~/git/@TESTRUNS`)

**System / multihost test executions live here**, not only inside the source repo checkout. Each run is driven by a **job metadata file** you create in `twd`.

**Authoritative reference:** [IdM-CI job metadata basics](${DOCS_IDMCI_URL}/user_docs/guide.html#_job_metadata_basics) — read this (or an existing campaign metadata) before authoring a new file. Example templates: `idm-ci/metadata/` in the [idm-ci](https://github.com/SSSD/idm-ci) repo.

### `metadata.yaml` — the entrypoint

For a **new** execution, create **`~/git/@TESTRUNS/<campaign>/twd/metadata.yaml`**. That file is what you pass to `te`; it defines the whole job.

A job metadata file has two main sections:

| Section | Purpose |
|---------|---------|
| **`domains`** | Multihost topology: VM/host names, roles (`client`, `ipa`, `ldap`, `ad`, …), OS images, optional `pytest_mh` conn/artifacts per host |
| **`phases`** | Ordered workflow: `init` → `provision` → `prep` → `test` → `collect` → `teardown` (names are conventional, not fixed) |

Optional top-level **`config`** (e.g. `outputs: [ansible-inventory, pytest-mh]`) tells init to generate `pytest-mh.yaml` and inventory from `domains`.

**Minimum init step** — every metadata file should start the `init` phase with:

```yaml
phases:
- name: init
  steps:
  - playbook: init/testrunner-dir.yaml
```

That playbook creates `twd/config/`, copies SSH keys and mrack config, and **installs your metadata as `twd/config/metadata.yaml`**. After init, treat `config/metadata.yaml` as the canonical copy; named snapshots at `twd/*.yaml` (e.g. `103metadata.yaml`, `metadata.mod.yaml`) are variants you pass to `te` when iterating.

**Test phase step types** (use one per step):

- **`pytest-mh:`** — path to test tree; relative to `twd` (e.g. `../sssd/src/tests/system/`) **or** absolute `~/git/<sssd-fork>/src/tests/system/` for local WIP (no sync)
- **`pytests:`** — upstream-style suite; often with `git: ../sssd` and `args:`
- **`playbook:`** — Ansible prep/collect/teardown from idm-ci built-ins, init clones (`../sssd-ci-containers/...`), or git forks (`~/git/cont-fork-<topic>/...`, `../../../cont-fork-<topic>/...`)

Adapt from a similar campaign under `~/git/@TESTRUNS/` or from `idm-ci/metadata/pytests-example-metadata.yaml` rather than inventing phase/playbook names.

**SSSD system tests (pytest-mh / sssd-test-framework):** base `metadata.yaml` on the reference template **[pytest-mh-full-env.yaml](../create-idmci-metadata/pytest-mh-full-env.yaml)** (bundled with the [create-idmci-metadata](../create-idmci-metadata/SKILL.md) skill) — copy it into `twd/metadata.yaml` and delete unneeded hosts (e.g. samba). It keeps all hosts in a **single `type: sssd` domain** with `config.outputs: [ansible-inventory, pytest-mh]`, which is what sssd-test-framework topologies need. **Never** adapt restraint / old-style multi-domain metadata with post-hoc scripts that rewrite `twd/config/pytest-mh.yaml` (e.g. `~/git/@TESTRUNS/adldaptls13/twd/merge_pytest_mh.py` merging mrack domains) — if you are tempted to patch the generated pytest-mh config, the metadata is wrong; rewrite it from the template.

### Layout

```
~/git/@TESTRUNS/<campaign>/
├── twd/
│   ├── metadata.yaml             # CREATE THIS — job entrypoint for `te`
│   ├── AGENT-HANDOFF.md          # CREATE/UPDATE — campaign progress for agents (see below)
│   ├── config/                   # populated by init/testrunner-dir.yaml
│   │   ├── metadata.yaml         # copy of input metadata (canonical after init)
│   │   ├── pytest-mh.yaml        # generated from domains when configured
│   │   ├── test.inventory.yaml
│   │   └── polarion.yaml
│   ├── logs/
│   ├── runner.log
│   ├── pytest-run.rc
│   └── pytests_junit.xml
├── sssd/                         # sibling checkouts (paths vary)
├── sudo-tests/
└── sssd-ci-containers/
```

- **`<campaign>`** — one directory per execution (e.g. `logsrv`, `adtier12`). Match from user context or ask.
- **`twd`** — always `cd` here before `te`. Built-in playbooks and `../` paths are relative to `twd`; `~/git/<fork>/...` paths reference the developer's working copy directly.

### Metadata paths: init clones vs git forks

| Use case | `pytest-mh:` / `pytests:` | sssd-ci-containers `playbook:` |
|----------|----------------------------|--------------------------------|
| CI / Jenkins / committed metadata | `../sssd/src/tests/system/` | `../sssd-ci-containers/src/ansible/playbook_vm.yml` |
| Local @TESTRUNS with WIP | `~/git/sssd-fork-<topic>/src/tests/system/` | `~/git/cont-fork-<topic>/src/ansible/playbook_vm.yml` |
| Same, relative from `twd` | `../../../sssd-fork-<topic>/src/tests/system/` | `../../../cont-fork-<topic>/src/ansible/playbook_vm.yml` |

When metadata uses `~/git/<fork>/...`, init may still clone `../sssd` and `../sssd-ci-containers` — **ignore those clones** for test/prep2 steps; no `sync-twd-tests`. See [create-idmci-metadata](../create-idmci-metadata/SKILL.md) for authoring patterns.

**AWS housekeeping:** Lab VMs are removed automatically **8 hours after creation** by housekeeping. If a campaign is older than that, hosts will be gone — do not assume inventory from a previous day is still valid; re-provision with `te --upto prep`. Run tests and teardown within that window, or expect to provision again. **When resuming work on an existing campaign, do not start by investigating stale Ansible inventory** — if provision was more than ~8 hours ago, assume hosts are gone and re-provision first; record the new provision time in `AGENT-HANDOFF.md`.

### Agent handoff (`twd/AGENT-HANDOFF.md`)

**Always create or update `~/git/@TESTRUNS/<campaign>/twd/AGENT-HANDOFF.md`** when working on a campaign. This file is for agent continuity across sessions — **do not commit or push it unless the user explicitly asks**.

Create it at campaign start (when writing `metadata.yaml` or before the first `te` run). Update it after every provision, test phase, and meaningful diagnosis. Set **Last updated** to the current local date/time on each edit.

**Minimum sections to maintain:**

| Section | What to record |
|---------|----------------|
| **Last updated** | Local date/time of the last edit |
| **Campaign goal** | One paragraph: what the user is trying to verify or fix |
| **Environment** | Metadata file used (`metadata.yaml`, `103_metadata.yaml`, …), git forks/paths for tests and framework |
| **Provisioned at** | **Date + time** when `te --upto prep` (or last successful reprovision) completed — critical for the 8-hour TTL |
| **Host topology** | Roles and hostnames; note that **IPs change on reprovision** — point readers at `config/pytest-mh.yaml` for current IPs |
| **Progress** | Phases done (init, provision, prep, test runs) and current state (e.g. “82/92 passed”) |
| **Failed tests** | Table or list of **FAILED** test names from `te-test-summary`, with one-line root cause and fix status (open / fixed / deferred) |
| **Next steps** | Ordered list of what to do next (re-run, reprovision, fix code, etc.) |
| **tmux session** | Session name (= campaign name), whether it is alive, and `tmux attach -t <campaign>`; update when created/killed |
| **Commands** | Copy-paste `cd`, `te`, `clean-twd`, `idmci-rerun-failed` commands that work for this campaign |

**After provision** — append or update **Provisioned at** with output of `date` (or ISO timestamp). Optionally snapshot host IPs from `config/pytest-mh.yaml`.

**After each test phase** — run `te-test-summary --twd . --json`, then update **Progress**, **Failed tests**, and **Next steps**. Add a dated subsection under **Test results timeline** (e.g. `### 2026-09-08 — full suite`) with pass/fail counts and notable failures.

**When diagnosing failures** — record findings in **Failed tests** or a **Troubleshooting** subsection (infra vs test vs product, log paths, patches applied). Do not dump full `runner.log`; link to `logs/*_pytest-run.log` or per-test artifact dirs.

**Stale environment rule:** If **Provisioned at** is older than ~8 hours, note in the handoff that inventory is likely invalid and the next step is `te --upto prep` (not SSH/inventory archaeology).

Example of a mature handoff: `~/git/@TESTRUNS/adforest/twd/AGENT-HANDOFF.md`.

Starter template (create when missing):

```markdown
# <campaign> campaign — agent handoff notes

Last updated: YYYY-MM-DD HH:MM (local)

**Do not push to git unless explicitly asked.**

## Campaign goal

<one paragraph>

## tmux session

- Name: `<campaign>` (same as campaign dir) — `tmux attach -t <campaign>`
- State: not created | running `<command>` | idle | killed (YYYY-MM-DD HH:MM)

## Environment

- Metadata: `metadata.yaml` (or named snapshot)
- Test tree: `~/git/<fork>/src/tests/system/` (or `../sssd/...`)
- Framework / idm-ci forks if non-default

## Provisioned at

- YYYY-MM-DD HH:MM — `te --upto prep metadata.yaml` succeeded
- Hosts expire ~8h after creation (AWS housekeeping); reprovision instead of debugging stale inventory

## Host topology

| Role | Hostname | Notes |
|------|----------|-------|
| client | `client.test` | IPs: see `config/pytest-mh.yaml` |

## Progress

- [ ] init + provision + prep
- [ ] first test run
- Current: <state>

## Failed tests (troubleshoot)

| Test | Root cause | Status |
|------|------------|--------|
| | | open |

## Commands

\`\`\`bash
cd ~/git/@TESTRUNS/<campaign>/twd
te --upto prep metadata.yaml
te --phase test metadata.yaml
te-test-summary --twd . --json
\`\`\`

## Test results timeline

### YYYY-MM-DD — <description>

<counts from te-test-summary>

## Next steps

1. ...
```

### New campaign workflow

```bash
mkdir -p ~/git/@TESTRUNS/<campaign>/twd
# Write twd/metadata.yaml (domains + phases) — see idm-ci docs above
# SSSD system tests: copy the bundled template from the create-idmci-metadata
# skill dir (pytest-mh-full-env.yaml; single sssd domain, config.outputs pytest-mh)
# and trim it — never merge_pytest_mh.py-style rewrites
# Create twd/AGENT-HANDOFF.md from the template in "Agent handoff" above
# For local WIP: point pytest-mh: and container playbooks at ~/git/<fork>/...
# (init clones ../sssd, ../sssd-ci-containers can be ignored). Only use
# sync-twd-tests when metadata still references ../sssd/... clone paths.
# If metadata uses provider: aws — ensure valid Kerberos TGT, then:
#   aws-saml.py --region=us-east-2 --target-role 099686300931-idmcilteuser --session-duration 14400

cd ~/git/@TESTRUNS/<campaign>/twd
te --upto prep metadata.yaml         # provision: init → allocate cloud VMs → prep SUTs
# Update AGENT-HANDOFF.md: Provisioned at = $(date), host roles from pytest-mh.yaml
```

When metadata defines extra prep phases after `prep` (e.g. `prep2`, `prep3`, `prep4`), `te --upto prep` stops at the phase **named** `prep` only. Run the rest explicitly, e.g. `te --phases prep2:prep4 metadata.yaml`, or use `te --upto prep4` if that is the last prep phase. Record the **last successful prep phase** and its timestamp in `AGENT-HANDOFF.md`.

```bash
# When metadata uses ../sssd/... (not ~/git/<fork>/...), overlay before test:
sync-twd-tests <local-test-dir> --twd . --json
te --phase test metadata.yaml        # first test run (no clean-twd)
te-test-summary --twd . --json       # short summary for the report; update AGENT-HANDOFF.md
te --phase teardown metadata.yaml    # free cloud resources when done
te metadata.yaml                       # full job in one go (provision + test + teardown)

# Re-run tests on the same provisioned hosts:
clean-twd                            # only for re-runs — clears prior logs/junit
sync-twd-tests <local-test-dir> --twd . --json   # only when metadata uses ../sssd/...
te --phase test metadata.yaml
te-test-summary --twd . --json
```

When changing topology or prep, edit **`metadata.yaml`** (or the named file you pass to `te`), then re-provision or re-run from the appropriate phase.

### Provision the environment (cloud)

To **allocate machines in the cloud** and prepare them **without running tests yet**:

```bash
cd ~/git/@TESTRUNS/<campaign>/twd
te --upto prep metadata.yaml
```

This runs phases through **`prep`** inclusive:

| Phase | What happens |
|-------|----------------|
| **init** | Creates `twd/config/`, copies metadata, SSH keys, mrack config |
| **provision** | Allocates VMs via mrack (`provision/mrack-up.yaml`, `provision/wait.yaml`) — OpenStack, Beaker, or AWS depending on metadata |
| **prep** | Installs packages, configures domains, runs playbooks on live hosts |

After `--upto prep` succeeds, `config/test.inventory.yaml` and `config/pytest-mh.yaml` reflect the live topology. When metadata uses `../sssd/...` clone paths and the user has unpushed WIP, run **`sync-twd-tests <local-test-dir> --twd .`** before the first test — init's git clone is the pushed branch only. When metadata already points at `~/git/<fork>/...`, skip sync and run **`te --phase test metadata.yaml`** directly (no `clean-twd` on the first run). After the test phase, **`te-test-summary --twd . --json`**. Check `mrack.log` and `runner.log` if provision or prep fails; do not run the test phase until inventory is populated.

#### AWS provider prerequisites (`provider: aws`)

When job metadata uses **`provider: aws`** (in `domains` / mrack config), provision will fail without AWS credentials. Before `te --upto prep` (or any phase that provisions):

1. **Valid Kerberos TGT** — you must already have a valid ticket-granting ticket (`klist` shows a non-expired TGT). Renew or obtain one if needed (`kinit`).
2. **Assume the AWS role via SAML** — run:

```bash
aws-saml.py --region=us-east-2 --target-role 099686300931-idmcilteuser --session-duration 14400
```

That writes short-lived AWS credentials (valid for the given session duration, here 4 hours). Re-run `aws-saml.py` if credentials expire mid-campaign.
The CLI takes `--target-role` / `--session-duration`; the role `099686300931-poweruser` no longer appears in the SAML assertion — `099686300931-idmcilteuser` is the QE IdM-CI/LTE role that can provision EC2 (qualify with `aws sts get-caller-identity`, below).
3. **Verify identity** — confirm credentials work before provision:

```bash
aws sts get-caller-identity
```

Do not start AWS provision until the TGT, `aws-saml.py`, and `get-caller-identity` succeed.

### Clean artifacts on test re-runs (`clean-twd`)

Use **`clean-twd` only when re-running tests** on already provisioned hosts — not before the first `te --phase test` after `--upto prep`, and not during a continuous full `te metadata.yaml` job. Skip `clean-twd` if `twd` has no prior test artifacts (no stale `runner.log`, junit, or logs from a previous test phase).

When re-running (`te --phase test`, `te --phases prep:test`, or a second test pass after fixing code), run `clean-twd` from `twd` first so old and new results are not mixed. Prefer **`idmci-rerun-failed`** when only re-running previously failed pytest cases — it runs `clean-twd`, optional `sync-twd-tests` (only for `../sssd/...` metadata paths), writes `metadata.rerun.yaml` with a `-k` filter, and invokes `te --phase test`. Do not use ad-hoc `rm` when `clean-twd` is available. If tests were overlaid from a local tree onto an init clone, run **`sync-twd-tests`** again after `clean-twd` (or pass `--overlay` to `idmci-rerun-failed`).

**Install** (once per environment):

```bash
pip install -e ~/git/ai-tools/tools
```

**Run** from the campaign twd (default path is `.`):

```bash
cd ~/git/@TESTRUNS/<campaign>/twd
clean-twd              # remove stale artifacts
idmci-rerun-failed     # clean + re-run only failed tests
idmci-rerun-failed --overlay ~/git/sssd-fork-cares_gating
clean-twd -n           # dry-run: list paths only
clean-twd -q           # quiet (no stdout unless error)
```

Without install, from the ai-tools checkout:

```bash
cd ~/git/@TESTRUNS/<campaign>/twd
python -m ai_tools.clean_twd .
```

`clean-twd` removes:

- all contents under **`logs/`** (directory kept)
- **`runner.log`**, **`pytest-run.rc`**
- **`*junit.xml`** at twd root (e.g. `pytests_junit.xml`, `junit.xml`)

It validates the path looks like a twd before deleting. Exit code `1` means the directory is not a twd — fix the cwd or pass an explicit path.

**Diagnose first** — read existing logs/junit when investigating a failure. **Clean only on re-run** — run `clean-twd` before the next test attempt, not before the initial test pass.

### Overlay local tests (`sync-twd-tests`) — init-clone metadata only

Use this **only** when metadata still references init clones (`../sssd/src/tests/system/`, `../sudo-tests/pytest/`, …) and the user has unpushed WIP in a separate `~/git/<fork>` checkout.

Init clones test/framework repos from git (`force: yes` replaces `dest`). That clone is the **pushed** tree. When metadata uses `../sssd/...` paths, overlay the fork onto the campaign sibling — do **not** symlink into `@TESTRUNS`.

When metadata already uses `~/git/<fork>/...` (or `../../../<fork>/...`), **skip this step** — edit the fork and re-run `te --phase test`.

```bash
cd ~/git/@TESTRUNS/<campaign>/twd
sync-twd-tests ~/git/<local-test-dir> --twd . --json
sync-twd-tests ~/git/<local-test-dir> --twd . -n   # dest + file list, no copy
```

Dest is inferred from `pytest-mh:` / `pytests:` / `restraint:` in `metadata.yaml` (or `config/metadata.yaml`). Excludes `.git`, `.venv`, `__pycache__`, `.pytest_cache`. Overlay only — no `--delete` (prep may have installed a `.venv` in the clone). Skip when metadata paths already point at the intended `~/git/<fork>` tree.

Repeat before **every** `te --phase test` when overlaying, including after `clean-twd`.

### Free resources (teardown)

To **destroy provisioned cloud VMs** and release mrack/OpenStack resources:

```bash
cd ~/git/@TESTRUNS/<campaign>/twd
te --phase teardown metadata.yaml
```

Run it in the campaign tmux session. After it succeeds (or the campaign is abandoned), **remove the tmux session**: `tmux kill-session -t <campaign>` and mark it killed in `AGENT-HANDOFF.md`. Environment cleanup is not complete while the session exists.

This runs the **teardown** phase only (typically `teardown/mrack-destroy.yaml` and related playbooks). Call it when tests are done or the campaign is abandoned — do not leave hosts running. Full `te metadata.yaml` runs teardown at the end automatically; use `--phase teardown` when you provisioned with `--upto prep` and ran tests separately.

### Run `te` in tmux (required)

Treat every `te` invocation (provision, prep, test, teardown, full job, `idmci-rerun-failed`) as a **long-running task**: run it inside a tmux session named after the **campaign** (details, launch/poll snippet, sentinel: [run-te](../run-te/SKILL.md#long-running-run-te-inside-tmux)). Create the session when the campaign is created (or on first `te`), record its name in `AGENT-HANDOFF.md` under **tmux session**, reuse it for the whole campaign, and tell the user `tmux attach -t <campaign>`. Poll with short calls; do not block on the whole phase.

### Run with idm-ci `te`

Orchestration is **`te`** — see [run-te](../run-te/SKILL.md) for full CLI mapping (`--upto`, `--phase`, `--phases`), step types, twd outputs, and exit codes.

Campaign commands (with `sync-twd-tests` / `clean-twd` where needed; run `te` lines inside the campaign tmux session):

```bash
cd ~/git/@TESTRUNS/<campaign>/twd
te --upto prep metadata.yaml         # provision only (typical first step)
sync-twd-tests <local-test-dir> --twd . --json   # only when metadata uses ../sssd/...
te --phase test metadata.yaml        # first test run (no clean-twd)
te-test-summary --twd . --json
te --phase teardown metadata.yaml    # free cloud resources (mrack destroy)

# Re-run only:
clean-twd
sync-twd-tests <local-test-dir> --twd . --json   # only when metadata uses ../sssd/...
te --phase test metadata.yaml
te --phases prep:test metadata.yaml  # re-prep and test (clean-twd before if re-running test)
te metadata.yaml                     # full job including teardown
```

Extra pytest filtering goes in each test step’s `args:` (e.g. `-k test_logsrvd`).

### Inspect existing results

When **diagnosing** a prior run (not starting a fresh one), start with **`te-test-summary`**, then open logs only as needed:

```bash
te-test-summary --twd . --json
```

That prints `rc`, `outcome`, PASSED/FAILED names, and the short summary (`Complete!` block). Do not dump the entire `runner.log` into the user report.

For **Jenkins CI failures**, start from the build URL using [analyze-jenkins-failure](../analyze-jenkins-failure/SKILL.md) to fetch console output, artifact logs, and `metadata.mod.yaml`. Run **`decompress-logs`** on the artifact dir when logs are gzip or unreadable. Then `te-test-summary --twd <artifact-dir>` when `runner.log` or `*junit.xml` is in that dump.

| File | Meaning |
|------|---------|
| `pytest-run.rc` | `0` = pass, non-zero = fail |
| `pytests_junit.xml` / `*junit.xml` | failures, skips, durations |
| `logs/pytests_pytest-run.log` | pytest + mh debug log |
| `runner.log` | which playbooks/pytest steps ran, return codes |
| `mrack.log` | provision/teardown problems |
| `config/metadata.yaml` | what actually ran (after init) |

### When to use @TESTRUNS vs in-repo pytest

| Situation | Use |
|-----------|-----|
| New multihost run, mrack/OpenStack | Create `twd/metadata.yaml` with `~/git/<fork>/...` paths for WIP, then `te --upto prep`, `te --phase test` |
| Re-run tests on existing hosts | `clean-twd`, then `te --phase test metadata.yaml` (`sync-twd-tests` only if metadata uses `../sssd/...`) |
| User mentions @TESTRUNS, twd, campaign, metadata | `~/git/@TESTRUNS/<campaign>/twd` |
| Local containers only (`sssd-ci-containers`, `mhc.yaml`) | in-repo / CI-style pytest (below) |
| Unit, tox, `make check` | source repo (below) |

If `twd/config/test.inventory.yaml` is empty or `runner.log` shows provision failures, do not assume `te --phase test` will work — fix metadata/provision or report the infra blocker.

---

## 1. Discover how this repo runs tests

Do **not** guess commands until you have checked the project. Prefer documented, in-repo entry points over generic defaults — **except** for provisioned multihost runs, where **`~/git/@TESTRUNS/<campaign>/twd`** and its metadata take precedence.

**In-repo (prefer this)**

| Signal | What to look for |
|--------|------------------|
| **pytest** | `pytest.ini`, `pyproject.toml` (`[tool.pytest.ini_options]`), `conftest.py`, `tests/`, `requirements.txt` next to tests |
| **pytest-mh / system** | `mhc.yaml`, `--mh-config`, `sssd-test-framework`, `pytest-mh`, readme under `pytest/` or `src/tests/system/` |
| **tox / nox** | `tox.ini`, `noxfile.py` — env names often map to unit vs integration |
| **Autotools / cmocka** | `Makefile.am` with `check_PROGRAMS`, `TESTS`, `intgcheck`; built tree under `_build/` or user build dir |
| **Standalone Makefile tests** | `Sanity/`, `Regression/`, `Library/` trees (common in sudo) with per-case `Makefile` |
| **Docs** | `README*`, `readme.rst`, `CONTRIBUTING*`, `docs/testing*` |

**CI when local docs are unclear**

- **GitHub Actions**: `.github/workflows/*.yml` — working-directory, venv setup, `pytest` args, container setup (`sssd-ci-containers`), `make check`, `tox -e …`
- **GitLab CI**: `.gitlab-ci.yml`, includes under `.gitlab/ci/` — same signals

Mirror CI’s **working directory**, **venv activation**, and **substantive pytest/make arguments** when running locally.

**Fallback (nothing configured)**

- Python tree with `tests/` or `test_*.py`: `pytest` from the directory that contains `pytest.ini` or `conftest.py`
- Autotools C project with a build dir: `make check` from the build directory
- Otherwise ask the user which suite to run

---

## 2. Choose scope

| User intent | Scope |
|-------------|--------|
| Named test or file | `pytest path/to/test.py::test_name` (or the project’s equivalent) |
| Recent code change | Smallest set that exercises the change: affected module’s tests, then broader if green |
| “Run CI tests” / pre-push | Match the CI job that covers the changed area |
| Full suite | Only when asked or after targeted runs pass and user wants full confidence |

Start **narrow**, widen on failure or when the user requests it. For new/edited tests, run at least the new/changed cases before a wider sweep.

---

## 3. Prepare the environment

1. **Working directory** — `cd` to the path CI or `pytest.ini` implies (e.g. `./pytest`, `src/tests/system`, repo root).
2. **Virtualenv** — If the project uses `.venv` or `requirements.txt` beside tests:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
   Reuse an existing `.venv` when dependencies are already installed.
3. **Editable framework** — When CI installs `sssd-test-framework` from a sibling checkout or `pip install ./sssd-test-framework`, do the same before system tests.
4. **Build artifacts** — C/autotools tests need a configured build tree (`./configure && make` or an existing `_build/`). Integration tests under `src/tests/intg` often need `make intgcheck` / `intgcheck-installed` per that tree’s `Makefile.am`.
5. **System / multihost prerequisites** — pytest-mh tests need:
   - `mhc.yaml` (discover path; pass `--mh-config=./mhc.yaml` when CI does)
   - Resolvable `*.test` hostnames — CI stacks usually include **ci-dns** / dnsmasq (`sssd-ci-containers`)
   - SSH access to container hosts as configured in `mhc.yaml`

If containers or DNS are not available locally, say so clearly, run what you can (e.g. `pytest --collect-only`), and summarize what CI would run.

---

## 4. Run by test type

### Plain pytest (unit / functional)

From the discovered root:

```bash
source .venv/bin/activate   # when applicable
pytest -v path/to/tests_or_file.py
```

Respect `addopts` in `pytest.ini` / `pyproject.toml`. Add `-x` when iterating on a single failure unless the user wants the full list.

### pytest-mh / sssd-test-framework (system)

**From @TESTRUNS `twd`** (provisioned hosts) — run via `te --phase test` or, when re-running pytest only:

```bash
cd ~/git/@TESTRUNS/<campaign>/twd
# Read pytest-mh: path from metadata — e.g. ~/git/sssd-fork-adforest/src/tests/system/
# or ../sssd/src/tests/system/ (init clone; activate its venv if present)
source ../sssd/src/tests/system/.venv/bin/activate   # when that venv exists
python -m pytest ~/git/sssd-fork-adforest/src/tests/system/ \
  --mh-config=./config/pytest-mh.yaml \
  --mh-artifacts-dir=./logs \
  -vvv path/or/args/from/metadata
```

Read the **`pytest-mh:`** / **`pytests:`** path and `args:` from the job metadata (`metadata.yaml` or `config/metadata.yaml`). Use the path verbatim — `~/git/<fork>/...` runs the working copy directly.

**From in-repo / CI containers** — typical pattern:

```bash
source .venv/bin/activate
pytest \
  --mh-config=./mhc.yaml \
  --mh-artifacts-dir=/tmp/mh-artifacts \
  -vvv path/to/test.py::test_case
```

Quick metadata/collection check when CI does it:

```bash
pytest --mh-config=./mhc.yaml --collect-only .
```

For Polarion-enabled trees, include `--polarion-config=…` only when CI or the user requires it.

### tox / nox

```bash
tox -e py312          # example; use env name from tox.ini or CI
nox -s tests            # when noxfile.py defines the session
```

### Autotools / cmocka

From the **build directory**:

```bash
make check
# or a subtree, e.g.:
make -C src/tests/cwrap check
```

Integration pytest under `src/tests/intg` may use fakeroot/cwrap env vars from `Makefile.am` — prefer `make intgcheck` targets over hand-rolled pytest when documented.

### Makefile sanity / regression (sudo-style)

Each case often has its own `Makefile`. Run the specific case the user cares about, or the parent target documented in the repo:

```bash
make -C Sanity/run-as
```

---

## 5. Interpret results and iterate

1. Run **`te-test-summary --twd . --json`** (or `--twd` the campaign). Use `rc`, `outcome`, and PASSED/FAILED names. Capture the **last useful traceback** from `logs/*_pytest-run.log` only when the short summary is not enough.
2. **Update `AGENT-HANDOFF.md`** — failed tests, pass/fail counts, dated timeline entry, next steps.
3. **Classify** failure: test bug, product bug, environment (missing container, DNS, package), or flaky infra.
4. **Fix and re-run** the same scoped command after code or test changes until green or blocked. Re-runs: `clean-twd`, then `sync-twd-tests` only when metadata uses `../sssd/...`, then `te --phase test`.
5. When blocked on environment, state exactly what is missing and what passed locally; record in the handoff.

---

## 6. Report

Summarize:

- Commands run (cwd + key args)
- Pass/fail from **`te-test-summary`** (`rc`, `outcome`, FAILED names, short summary) — not a paste of `runner.log`
- Failures with file::test and one-line cause
- Environment gaps (no containers, no build dir, missing venv)
- Wider suites not run yet, if any

For @TESTRUNS campaigns, ensure **`twd/AGENT-HANDOFF.md`** reflects the latest provision time, results, and open failures before ending the session.

---

## Order of operations

1. **@TESTRUNS?** — If multihost / campaign context applies: ensure `~/git/@TESTRUNS/<campaign>/twd/metadata.yaml` exists (create or edit per [job metadata basics](${DOCS_IDMCI_URL}/user_docs/guide.html#_job_metadata_basics); SSSD system tests derive from the bundled `create-idmci-metadata/pytest-mh-full-env.yaml` template, never from merge-script-patched old metadata). **Create or read `twd/AGENT-HANDOFF.md`** — if **Provisioned at** is older than ~8 hours, re-provision (`te --upto prep`) instead of debugging stale inventory. If metadata uses **`provider: aws`**, confirm a valid Kerberos TGT and run `aws-saml.py --region=us-east-2 --target-role 099686300931-idmcilteuser --session-duration 14400` before provision. Create/reuse tmux session `<campaign>` and record it in the handoff. Provision with `te --upto prep metadata.yaml` (inside tmux) if hosts are not up; record provision date/time in the handoff. Diagnose prior runs with **`te-test-summary`**, then junit/logs; update failed tests in the handoff.
2. **Discover** other test entry points (in-repo, then CI).
3. **Scope** to the user’s change or named test.
4. **Prepare** — venv, build dir, AWS creds when needed, `te --upto prep` (cloud provision), or local containers as required.
5. **Overlay?** — Only when metadata uses init-clone paths (`../sssd/...`): **`sync-twd-tests <dir> --twd .`** after prep (and again before every test re-run). Skip when metadata points at `~/git/<fork>/...`. Do not symlink.
6. **Re-run?** — If tests already ran in this `twd`, **`clean-twd`** before the next test phase (install: `pip install -e ~/git/ai-tools/tools`). Skip on first test pass after provision.
7. **Run** the narrowest relevant command (`te --phase test` for campaigns).
8. **Diagnose** with **`te-test-summary --twd . --json`**; fix or report blockers; **update `AGENT-HANDOFF.md`** (failed tests, timeline, next steps).
9. **Widen** scope only when appropriate.
10. **Teardown** — `te --phase teardown metadata.yaml` when cloud hosts should be released; note teardown in the handoff, then `tmux kill-session -t <campaign>` and record it as killed.
