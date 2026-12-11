#!/usr/bin/env python3
"""Validate Shiplab plugin manifests, skill metadata, and referenced paths."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
errors: list[str] = []


def err(message: str) -> None:
    errors.append(message)


def load_json(path: Path) -> object | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        err(f"{path.relative_to(ROOT)}: cannot read ({exc})")
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        err(f"{path.relative_to(ROOT)}: invalid JSON ({exc})")
        return None


def require_file(rel: str) -> Path | None:
    path = ROOT / rel
    if not path.is_file():
        err(f"missing file: {rel}")
        return None
    return path


def parse_skill_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not match:
        err(f"{path.relative_to(ROOT)}: missing YAML frontmatter")
        return {}

    data: dict[str, str] = {}
    key: str | None = None
    chunks: list[str] = []
    for line in match.group(1).splitlines():
        if key and (line.startswith("  ") or line.startswith("\t")):
            chunks.append(line.strip())
            continue
        if key is not None:
            data[key] = " ".join(part for part in chunks if part).strip()
            key = None
            chunks = []
        field = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not field:
            continue
        key, value = field.group(1), field.group(2).strip()
        if value in {">", "|"}:
            chunks = []
        else:
            data[key] = value
            key = None
    if key is not None:
        data[key] = " ".join(part for part in chunks if part).strip()
    return data


def validate_skill(skill_dir: Path) -> None:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        err(f"{skill_dir.relative_to(ROOT)}: missing SKILL.md")
        return

    meta = parse_skill_frontmatter(skill_md)
    name = meta.get("name", "")
    description = meta.get("description", "")

    if not name:
        err(f"{skill_md.relative_to(ROOT)}: frontmatter missing name")
    elif name != skill_dir.name:
        err(
            f"{skill_md.relative_to(ROOT)}: name '{name}' "
            f"does not match directory '{skill_dir.name}'"
        )
    elif not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", name):
        err(f"{skill_md.relative_to(ROOT)}: invalid name '{name}'")

    if not description:
        err(f"{skill_md.relative_to(ROOT)}: frontmatter missing description")
    elif len(description) > 1024:
        err(
            f"{skill_md.relative_to(ROOT)}: description is "
            f"{len(description)} characters (max 1024)"
        )


def validate_claude_plugin(data: object) -> None:
    if not isinstance(data, dict):
        err(".claude-plugin/plugin.json: expected object")
        return
    if data.get("name") != "shiplab":
        err(".claude-plugin/plugin.json: name must be 'shiplab'")
    for field in ("homepage", "repository"):
        value = data.get(field)
        if not isinstance(value, str) or "your-org" in value:
            err(f".claude-plugin/plugin.json: {field} still uses a placeholder")
        elif value != "https://github.com/shiplab-eng/shiplab-plugin":
            err(f".claude-plugin/plugin.json: unexpected {field}: {value}")


def validate_codex_plugin(data: object) -> None:
    if not isinstance(data, dict):
        err(".codex-plugin/plugin.json: expected object")
        return

    for field in ("name", "version", "description", "skills", "mcpServers", "interface"):
        if field not in data:
            err(f".codex-plugin/plugin.json: missing '{field}'")

    if data.get("name") != "shiplab":
        err(".codex-plugin/plugin.json: name must be 'shiplab'")
    if data.get("skills") != "./skills/":
        err(".codex-plugin/plugin.json: skills must be './skills/'")
    if data.get("mcpServers") != "./.mcp.json":
        err(".codex-plugin/plugin.json: mcpServers must be './.mcp.json'")
    if "$schema" in data:
        err(".codex-plugin/plugin.json: omit $schema on Codex compatibility manifests")

    interface = data.get("interface")
    if not isinstance(interface, dict):
        err(".codex-plugin/plugin.json: interface must be an object")
        return

    for field in (
        "displayName",
        "shortDescription",
        "longDescription",
        "developerName",
        "logo",
        "composerIcon",
    ):
        if field not in interface:
            err(f".codex-plugin/plugin.json: interface missing '{field}'")

    short = interface.get("shortDescription")
    if isinstance(short, str) and len(short) > 30:
        err(
            ".codex-plugin/plugin.json: shortDescription exceeds 30 characters "
            f"({len(short)})"
        )

    for field in ("logo", "composerIcon"):
        rel = interface.get(field)
        if isinstance(rel, str):
            if not rel.startswith("./"):
                err(f".codex-plugin/plugin.json: {field} must be a ./ relative path")
            elif not (ROOT / rel[2:]).is_file():
                err(f".codex-plugin/plugin.json: {field} file not found: {rel}")

    extensions = data.get("extensions")
    if isinstance(extensions, dict):
        openai = extensions.get("com.openai")
        if isinstance(openai, dict):
            onboarding = openai.get("onboardingSkill")
            if isinstance(onboarding, str):
                if not onboarding.startswith("./"):
                    err(
                        ".codex-plugin/plugin.json: onboardingSkill must be a "
                        "./ relative path"
                    )
                elif not (ROOT / onboarding[2:]).is_file():
                    err(
                        ".codex-plugin/plugin.json: onboardingSkill not found: "
                        f"{onboarding}"
                    )


def validate_mcp(data: object) -> None:
    if not isinstance(data, dict):
        err(".mcp.json: expected object")
        return
    servers = data.get("mcpServers")
    if not isinstance(servers, dict) or "shiplab" not in servers:
        err(".mcp.json: missing mcpServers.shiplab")
        return
    server = servers["shiplab"]
    if not isinstance(server, dict):
        err(".mcp.json: mcpServers.shiplab must be an object")
        return
    if server.get("type") != "http":
        err(".mcp.json: mcpServers.shiplab.type must be 'http' for Claude")
    if server.get("url") != "https://mcp.shiplab.com/mcp":
        err(".mcp.json: unexpected Shiplab MCP URL")

    extensions = server.get("extensions")
    auth = None
    if isinstance(extensions, dict):
        openai = extensions.get("com.openai")
        if isinstance(openai, dict):
            auth = openai.get("auth")
    if not isinstance(auth, dict):
        err(".mcp.json: missing extensions.com.openai.auth for Codex OAuth")
        return
    if auth.get("type") != "oauth":
        err(".mcp.json: auth.type must be 'oauth'")
    if auth.get("authorizationUrl") != "https://mcp.shiplab.com/authorize":
        err(".mcp.json: unexpected authorizationUrl")
    if auth.get("tokenUrl") != "https://mcp.shiplab.com/token":
        err(".mcp.json: unexpected tokenUrl")
    if auth.get("registrationUrl") != "https://mcp.shiplab.com/register":
        err(".mcp.json: unexpected registrationUrl")
    client = auth.get("client")
    if not isinstance(client, dict) or client.get("mode") != "dcr":
        err(".mcp.json: auth.client.mode must be 'dcr'")


def validate_readme() -> None:
    readme = require_file("README.md")
    if readme is None:
        return
    text = readme.read_text(encoding="utf-8")
    if "your-org" in text:
        err("README.md: still contains your-org placeholder")
    if "shiplab-eng/shiplab-plugin" not in text:
        err("README.md: missing canonical repository URL")


def main() -> int:
    claude = require_file(".claude-plugin/plugin.json")
    if claude is not None:
        validate_claude_plugin(load_json(claude))

    marketplace = require_file(".claude-plugin/marketplace.json")
    if marketplace is not None:
        load_json(marketplace)

    agents_marketplace = require_file(".agents/plugins/marketplace.json")
    if agents_marketplace is not None:
        catalog = load_json(agents_marketplace)
        if isinstance(catalog, dict):
            plugins = catalog.get("plugins")
            if not isinstance(plugins, list) or not plugins:
                err(".agents/plugins/marketplace.json: missing plugins")
            else:
                plugin = plugins[0]
                if not isinstance(plugin, dict) or plugin.get("name") != "shiplab":
                    err(".agents/plugins/marketplace.json: first plugin must be shiplab")
                policy = plugin.get("policy") if isinstance(plugin, dict) else None
                if not isinstance(policy, dict) or "installation" not in policy:
                    err(".agents/plugins/marketplace.json: plugin policy.installation required")

    codex = require_file(".codex-plugin/plugin.json")
    if codex is not None:
        validate_codex_plugin(load_json(codex))

    mcp = require_file(".mcp.json")
    if mcp is not None:
        validate_mcp(load_json(mcp))

    skills_root = ROOT / "skills"
    if not skills_root.is_dir():
        err("missing skills/ directory")
    else:
        skill_dirs = sorted(path for path in skills_root.iterdir() if path.is_dir())
        if not skill_dirs:
            err("skills/ has no skill directories")
        for skill_dir in skill_dirs:
            validate_skill(skill_dir)

    validate_readme()

    if errors:
        print("Validation failed:")
        for message in errors:
            print(f"  - {message}")
        return 1

    print("Validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
