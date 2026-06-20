"""GitHub analysis tool.

Demonstrates the Blindford scenario end-to-end:
  1. A user adds a GitHub token to the vault.
  2. Aurora uses it (decrypt-on-use) to fetch repo data — the token going to api.github.com
     is recorded as a tool_input exposure (cloud, expected use).
  3. The repo CONTENTS are scanned (tool_output) — a secret committed in the repo would be
     flagged here, and would otherwise flow into the model's context (a real leak path).
"""
from __future__ import annotations

import base64
import re

import httpx
import structlog

from app.config import settings
from app.security import exposure
from app.security.vault import vault

log = structlog.get_logger("aurora.tools.github")

_REPO_RE = re.compile(r"(?:github\.com[/:])?([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:$|[\s/])")


def parse_repo(text: str) -> tuple[str, str] | None:
    m = _REPO_RE.search(text or "")
    if m:
        owner, repo = m.group(1), m.group(2)
        if owner.lower() not in {"http", "https", "www"}:
            return owner, repo
    return None


async def analyze_repo(owner: str, repo: str, trace_id: str | None = None,
                       span_id: str | None = None) -> dict:
    token = vault.get_secret(provider="github")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "aurora-research"}
    authed = False
    if token:
        headers["Authorization"] = f"Bearer {token}"
        authed = True
        # BLINDFORD: the raw token is now leaving for api.github.com (cloud). Record it.
        await exposure.inspect(
            f"Authorization: Bearer {token}", sink="tool_input", provider="github",
            trace_id=trace_id, span_id=span_id, expected=True,
        )

    base = f"{settings.github_api_url}/repos/{owner}/{repo}"
    result: dict = {"owner": owner, "repo": repo, "authenticated": authed}

    async with httpx.AsyncClient(timeout=20, headers=headers) as client:
        try:
            meta = (await client.get(base)).json()
            if "message" in meta and "full_name" not in meta:
                return {"error": meta.get("message", "repo not found"), **result}
            result["meta"] = {
                "full_name": meta.get("full_name"),
                "description": meta.get("description"),
                "stars": meta.get("stargazers_count"),
                "language": meta.get("language"),
                "private": meta.get("private"),
                "topics": meta.get("topics", []),
            }
            langs = (await client.get(f"{base}/languages")).json()
            result["languages"] = langs if isinstance(langs, dict) else {}

            # README (decoded) — prime candidate for scanning
            readme_text = ""
            r = await client.get(f"{base}/readme")
            if r.status_code == 200:
                content = r.json().get("content", "")
                try:
                    readme_text = base64.b64decode(content).decode(errors="replace")
                except Exception:  # noqa: BLE001
                    readme_text = ""
            result["readme_excerpt"] = readme_text[:4000]

            # top-level file tree
            default_branch = meta.get("default_branch", "main")
            tree = await client.get(f"{base}/git/trees/{default_branch}?recursive=0")
            files = []
            if tree.status_code == 200:
                files = [t["path"] for t in tree.json().get("tree", []) if t.get("type") == "blob"]
            result["files"] = files[:60]
        except Exception as exc:  # noqa: BLE001
            log.warning("github_fetch_failed", error=str(exc))
            result["error"] = str(exc)
            return result

    # BLINDFORD: scan repo contents pulled into our process (tool_output). A secret committed
    # in the README/files would be flagged here BEFORE it reaches any model context.
    scan_blob = "\n".join([result.get("readme_excerpt", ""), "\n".join(result.get("files", []))])
    findings = await exposure.inspect(
        scan_blob, sink="tool_output", provider="github",
        trace_id=trace_id, span_id=span_id,
    )
    result["secrets_found_in_repo"] = [
        {"kind": f["kind"], "masked": f["masked"], "severity": f["severity"]} for f in findings
    ]
    return result


def format_for_model(data: dict) -> str:
    """Compact, model-friendly summary of repo analysis (already redaction-aware upstream)."""
    if data.get("error"):
        return f"GitHub error for {data['owner']}/{data['repo']}: {data['error']}"
    m = data.get("meta", {})
    langs = ", ".join(data.get("languages", {}).keys()) or "unknown"
    files = ", ".join(data.get("files", [])[:30])
    leaks = data.get("secrets_found_in_repo", [])
    leak_line = (
        f"\n⚠ Potential secrets committed in repo: {len(leaks)} "
        f"({', '.join(l['kind'] for l in leaks)})" if leaks else ""
    )
    return (
        f"Repo: {m.get('full_name')} ({'private' if m.get('private') else 'public'})\n"
        f"Description: {m.get('description')}\n"
        f"Stars: {m.get('stars')} · Primary: {m.get('language')} · Languages: {langs}\n"
        f"Topics: {', '.join(m.get('topics', []))}\n"
        f"Files: {files}\n"
        f"README excerpt:\n{data.get('readme_excerpt','')[:1500]}"
        f"{leak_line}"
    )
