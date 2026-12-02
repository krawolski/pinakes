"""Turn registry entries into candidate records with a risk note, write them, and diff.

Output is a proposal file only. A candidate becomes a provider when a human adds an
allowlist entry to providers.yaml (approved_by, approved_on, an exact pin) and a mapping.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import yaml

from pinakes.discover.registry import fetch_github_facts, fetch_registry, github_repo, open_client

PERMISSIVE_LICENSES = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0"}
STALE_AFTER_DAYS = 180
FEW_STARS = 10
MAX_GITHUB_LOOKUPS = 40
STATUS = "candidate: not enabled; needs an approved, pinned allowlist entry in providers.yaml"


def package_refs(server: dict[str, Any]) -> list[str]:
    return [f"{p.get('registryType')}:{p.get('identifier')}=={p.get('version')}"
            for p in server.get("packages") or []]


def secret_names(server: dict[str, Any]) -> list[str]:
    return sorted({v.get("name") for p in server.get("packages") or []
                   for v in p.get("environmentVariables") or [] if v.get("isSecret") and v.get("name")})


def risk_notes(record: dict[str, Any], today: date) -> list[str]:
    notes = []
    if record["remotes"]:
        notes.append("remote server: queries and results pass through a third party")
    if not record["packages"] and not record["remotes"]:
        notes.append("no package or remote listed: nothing to pin")
    license_id = record.get("license")
    if "license" not in record:
        notes.append("repository facts not checked (no GitHub repo, lookup error or lookup limit)")
    elif license_id in (None, "NOASSERTION"):
        notes.append("license unknown")
    elif license_id not in PERMISSIVE_LICENSES:
        notes.append(f"license {license_id}: check terms before use")
    if record.get("archived"):
        notes.append("repository archived")
    if last := record.get("last_push"):
        age = (today - date.fromisoformat(last)).days
        if age > STALE_AFTER_DAYS:
            notes.append(f"no push for {age} days")
    if isinstance(record.get("stars"), int) and record["stars"] < FEW_STARS:
        notes.append(f"{record['stars']} GitHub stars")
    if record["secrets"]:
        notes.append("needs secrets: " + ", ".join(record["secrets"]))
    return notes or ["no automatic flag; still read the code before allowlisting"]


def build_candidates(servers: list[dict[str, Any]], client: httpx.Client, today: date) -> list[dict]:
    candidates = []
    for index, server in enumerate(servers):
        repo_url = (server.get("repository") or {}).get("url")
        record: dict[str, Any] = {
            "name": server.get("name"), "description": server.get("description"),
            "version": server.get("version"), "repository": repo_url,
            "packages": package_refs(server), "remotes": [r.get("url") for r in server.get("remotes") or []],
            "secrets": secret_names(server), "tools": None, "status": STATUS,
        }
        repo = github_repo(repo_url)
        if repo and index < MAX_GITHUB_LOOKUPS:
            record.update(fetch_github_facts(client, repo))
        record["risk"] = risk_notes(record, today)
        candidates.append(record)
    return candidates


def load_existing(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {c["name"]: c for c in data.get("candidates", [])}


def diff(old: dict[str, dict], new: list[dict]) -> list[str]:
    new_by_name = {c["name"]: c for c in new}
    lines = [f"+ {n} {new_by_name[n]['version']}" for n in sorted(set(new_by_name) - set(old))]
    lines += [f"- {n}" for n in sorted(set(old) - set(new_by_name))]
    lines += [f"~ {n} {old[n].get('version')} -> {new_by_name[n]['version']}"
              for n in sorted(set(old) & set(new_by_name))
              if old[n].get("version") != new_by_name[n]["version"]]
    return lines


def write_candidates(path: Path, candidates: list[dict]) -> None:
    header = ("# Proposals from `pinakes discover`. Nothing here runs. To use one, read its code and\n"
              "# terms, then add an allowlist entry (approved_by, approved_on, exact pin) and a mapping.\n")
    body = yaml.safe_dump({"generated": datetime.now(UTC).isoformat(timespec="seconds"),
                           "source": "https://registry.modelcontextprotocol.io", "candidates": candidates},
                          sort_keys=False, allow_unicode=True, width=110)
    path.write_text(header + body, encoding="utf-8")


def discover(out: Path) -> list[str]:
    """Refresh the candidates file and return the diff lines against its previous content."""
    old = load_existing(out)
    with open_client() as client:
        candidates = build_candidates(fetch_registry(client), client, date.today())
    write_candidates(out, candidates)
    return diff(old, candidates)
