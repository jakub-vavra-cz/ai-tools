"""Subprocess helpers for gh and glab."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

SUBPROCESS_TIMEOUT = 30

# gh requires an explicit field list after --json. Valid for both
# `gh search prs` and `gh pr list` ("repository" is search-only and
# call sites that need it pass json_fields explicitly).
GH_JSON_FIELDS = "number,title,url,updatedAt,isDraft,state,labels"


@dataclass
class CliResult:
    ok: bool
    command: list[str]
    cwd: str
    stdout: str
    stderr: str
    returncode: int


def which(name: str) -> str | None:
    return shutil.which(name)


def run_cmd(
    args: Sequence[str],
    *,
    cwd: Path | None = None,
    timeout: int = SUBPROCESS_TIMEOUT,
) -> CliResult:
    cmd = list(args)
    workdir = str(cwd) if cwd else "."
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return CliResult(
            ok=False,
            command=cmd,
            cwd=workdir,
            stdout=exc.stdout or "",
            stderr=f"timeout after {timeout}s",
            returncode=-1,
        )
    except OSError as exc:
        return CliResult(
            ok=False,
            command=cmd,
            cwd=workdir,
            stdout="",
            stderr=str(exc),
            returncode=-1,
        )
    return CliResult(
        ok=proc.returncode == 0,
        command=cmd,
        cwd=workdir,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
        returncode=proc.returncode,
    )


def parse_json_stdout(result: CliResult) -> Any | None:
    text = result.stdout.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def run_json_cmd(
    base_args: Sequence[str],
    *,
    cwd: Path | None = None,
    json_fields: str | None = None,
) -> tuple[CliResult, Any | None]:
    """Run a gh/glab command with a JSON-output flag and parse stdout.

    gh only supports ``--json <fields>``; the glab-style ``--output json``
    fallback must not be attempted for gh (it fails with "unknown flag" and
    masks the real error, e.g. missing auth). glab keeps both styles to
    tolerate version differences. When every attempt fails, gh reports the
    first (only) failure; glab reports the last attempt, since
    ``--output json`` is the modern style and earlier attempts only fail
    on unsupported flags.
    """
    cli = os.path.basename(str(base_args[0])) if base_args else ""
    attempts: list[list[str]] = []
    if cli == "gh":
        attempts.append([*base_args, "--json", json_fields or GH_JSON_FIELDS])
    else:
        if json_fields:
            attempts.append([*base_args, "--json", json_fields])
        else:
            attempts.append([*base_args, "--json"])
        attempts.append([*base_args, "--output", "json"])

    first_failure: CliResult | None = None
    last_failure: CliResult | None = None
    for args in attempts:
        result = run_cmd(args, cwd=cwd)
        parsed = parse_json_stdout(result) if result.ok else None
        if result.ok and parsed is not None:
            return result, parsed
        if first_failure is None:
            first_failure = result
        last_failure = result
    if cli == "gh":
        return first_failure or run_cmd(list(base_args), cwd=cwd), None
    return last_failure or run_cmd(list(base_args), cwd=cwd), None
