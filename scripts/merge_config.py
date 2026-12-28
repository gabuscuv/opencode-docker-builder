#!/usr/bin/env python3
"""Merge shared and profile OpenCode V2 fragments, sync assets, and exec CMD."""

import argparse
import json
import math
import os
import shutil
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TypeGuard

type JsonValue = (
    None | bool | int | float | str | list[JsonValue] | dict[str, JsonValue]
)


class Effect(StrEnum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class Rule:
    action: str
    resource: str
    effect: Effect


@dataclass(frozen=True, slots=True)
class Fragment:
    body: Mapping[str, JsonValue]
    permissions: tuple[Rule, ...]


class ConfigError(Exception):
    """Configuration or environment validation error."""


_ALLOWED_TOP_LEVEL = frozenset(
    {"$schema", "model", "default_agent", "providers", "permissions", "agents", "mcp"}
)
_RULE_FIELDS = frozenset({"action", "resource", "effect"})


class _Pairs:
    __slots__ = ("pairs",)

    def __init__(self, pairs: list[tuple[str, object]]) -> None:
        self.pairs = pairs


def _make_pairs(pairs: list[tuple[str, object]]) -> _Pairs:
    return _Pairs(pairs)


def _is_object_list(value: object) -> TypeGuard[list[JsonValue]]:
    return isinstance(value, list)


def _reject_constant(value: str) -> JsonValue:
    raise ValueError(f"non-standard JSON constant {value}")


def _child_path(path: str, key: str) -> str:
    if key.isidentifier():
        return f"{path}.{key}"
    return f"{path}[{json.dumps(key)}]"


def _to_json(value: object, path: str, source: Path) -> JsonValue:
    if isinstance(value, _Pairs):
        result: dict[str, JsonValue] = {}
        for key, item in value.pairs:
            if key in result:
                raise ConfigError(f"{source}: {_child_path(path, key)}: duplicate key")
            result[key] = _to_json(item, _child_path(path, key), source)
        return result
    if _is_object_list(value):
        return [_to_json(item, f"{path}[{i}]", source) for i, item in enumerate(value)]
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise ConfigError(f"{source}: {path}: unsupported JSON value")


def _parse_json(text: str, source: Path) -> JsonValue:
    try:
        raw: object = json.loads(
            text, object_pairs_hook=_make_pairs, parse_constant=_reject_constant
        )
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"{source}: $: invalid JSON at line {exc.lineno} col {exc.colno}: {exc.msg}"
        ) from exc
    except ValueError as exc:
        raise ConfigError(f"{source}: $: {exc}") from exc
    return _to_json(raw, "$", source)


def _parse_rule(value: JsonValue, source: Path, path: str) -> Rule:
    if not isinstance(value, dict):
        raise ConfigError(f"{source}: {path}: rule must be an object")
    for key in value:
        if key not in _RULE_FIELDS:
            raise ConfigError(f"{source}: {_child_path(path, key)}: unknown rule field")
    for field in _RULE_FIELDS:
        if field not in value:
            raise ConfigError(
                f"{source}: {_child_path(path, field)}: missing rule field"
            )
    action = value["action"]
    resource = value["resource"]
    raw_effect = value["effect"]
    if not isinstance(action, str):
        raise ConfigError(f"{source}: {_child_path(path, 'action')}: expected string")
    if not isinstance(resource, str):
        raise ConfigError(f"{source}: {_child_path(path, 'resource')}: expected string")
    if not isinstance(raw_effect, str):
        raise ConfigError(f"{source}: {_child_path(path, 'effect')}: expected string")
    try:
        effect = Effect(raw_effect)
    except ValueError as exc:
        raise ConfigError(
            f"{source}: {_child_path(path, 'effect')}: unknown effect {raw_effect!r}"
        ) from exc
    return Rule(action=action, resource=resource, effect=effect)


def _parse_rules(value: JsonValue, source: Path, path: str) -> tuple[Rule, ...]:
    if not _is_object_list(value):
        raise ConfigError(f"{source}: {path}: expected array of rules")
    return tuple(
        _parse_rule(item, source, f"{path}[{index}]")
        for index, item in enumerate(value)
    )


def _validate_top_level_types(root: dict[str, JsonValue], source: Path) -> None:
    for key in ("$schema", "default_agent"):
        if key in root and not isinstance(root[key], str):
            raise ConfigError(f"{source}: $.{key}: expected string")
    if "model" in root and not isinstance(root["model"], (str, dict)):
        raise ConfigError(f"{source}: $.model: expected string or object")
    for key in ("providers", "mcp"):
        if key in root and not isinstance(root[key], dict):
            raise ConfigError(f"{source}: $.{key}: expected object")


def _validate_agents(value: JsonValue, source: Path) -> None:
    if not isinstance(value, dict):
        raise ConfigError(f"{source}: $.agents: expected object")
    for name, agent in value.items():
        agent_path = _child_path("$.agents", name)
        if not isinstance(agent, dict):
            raise ConfigError(f"{source}: {agent_path}: expected object")
        if "permissions" in agent:
            rules = _parse_rules(
                agent["permissions"], source, f"{agent_path}.permissions"
            )
            for index, rule in enumerate(rules):
                if rule.effect is not Effect.DENY:
                    raise ConfigError(
                        f"{source}: {agent_path}.permissions[{index}]: "
                        "non-deny rule in agents.*.permissions is not allowed"
                    )


def load_fragment(path: Path) -> Fragment:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(
            f"{path}: $: cannot read file: {exc.strerror or exc}"
        ) from exc
    except UnicodeDecodeError as exc:
        raise ConfigError(f"{path}: $: invalid UTF-8 encoding") from exc
    root = _parse_json(text, path)
    if not isinstance(root, dict):
        raise ConfigError(f"{path}: $: fragment root must be an object")
    for key in root:
        if key not in _ALLOWED_TOP_LEVEL:
            raise ConfigError(f"{path}: {_child_path('$', key)}: unknown top-level key")
    _validate_top_level_types(root, path)
    if "agents" in root:
        _validate_agents(root["agents"], path)
    permissions = (
        _parse_rules(root["permissions"], path, "$.permissions")
        if "permissions" in root
        else ()
    )
    body = {key: value for key, value in root.items() if key != "permissions"}
    return Fragment(body=body, permissions=permissions)


def _deep_merge(base: JsonValue, override: JsonValue) -> JsonValue:
    if isinstance(base, dict) and isinstance(override, dict):
        merged = dict(base)
        for key, value in override.items():
            merged[key] = _deep_merge(base[key], value) if key in base else value
        return merged
    return override


def merge_fragments(
    shared: Fragment, profile: Fragment, shared_path: Path, profile_path: Path
) -> dict[str, JsonValue]:
    shared_denies = {
        (rule.action, rule.resource)
        for rule in shared.permissions
        if rule.effect is Effect.DENY
    }
    for index, rule in enumerate(profile.permissions):
        if (
            rule.effect is not Effect.DENY
            and (rule.action, rule.resource) in shared_denies
        ):
            raise ConfigError(
                f"{profile_path}: $.permissions[{index}]: "
                f"{rule.effect} rule for ({rule.action!r}, {rule.resource!r}) "
                "overrides a shared deny"
            )

    merged_body = _deep_merge(dict(shared.body), dict(profile.body))
    if not isinstance(merged_body, dict):
        raise ConfigError(f"{shared_path}: $: merged body must be an object")

    ordered_rules = (
        [rule for rule in shared.permissions if rule.effect is not Effect.DENY]
        + list(profile.permissions)
        + [rule for rule in shared.permissions if rule.effect is Effect.DENY]
    )
    if ordered_rules:
        merged_body["permissions"] = [
            {
                "action": rule.action,
                "resource": rule.resource,
                "effect": rule.effect.value,
            }
            for rule in ordered_rules
        ]
    return merged_body


def _atomic_write(out: Path, content: str) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{out.name}.", suffix=".tmp", dir=out.parent
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, out)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def sync_assets(assets_dir: Path, dest_dir: Path) -> None:
    source_agents_md = assets_dir / "AGENTS.md"
    if not source_agents_md.is_file():
        raise ConfigError(f"{assets_dir}: AGENTS.md not found in --assets directory")

    dest_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source_agents_md, dest_dir / "AGENTS.md")

    dest_agents = dest_dir / "agents"
    if dest_agents.exists():
        shutil.rmtree(dest_agents)
    dest_agents.mkdir(parents=True)

    source_agents = assets_dir / "agents"
    if source_agents.is_dir():
        for agent_file in sorted(source_agents.glob("*.md")):
            if agent_file.is_file():
                shutil.copyfile(agent_file, dest_agents / agent_file.name)


@dataclass(frozen=True, slots=True)
class Options:
    shared: Path
    profile: Path
    out: Path
    assets: Path | None
    require_env: tuple[str, ...]
    cmd: tuple[str, ...]


def parse_args(argv: Sequence[str] | None) -> Options:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared", required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--out", default=None)
    parser.add_argument("--assets", default=None)
    parser.add_argument(
        "--require-env", action="append", dest="require_env", default=[]
    )
    parser.add_argument("cmd", nargs=argparse.REMAINDER)
    namespace = parser.parse_args(list(argv) if argv is not None else None)

    shared_raw: object = namespace.shared
    profile_raw: object = namespace.profile
    out_raw: object = namespace.out
    assets_raw: object = namespace.assets
    env_raw: object = namespace.require_env
    cmd_raw: object = namespace.cmd

    if not isinstance(shared_raw, str) or not isinstance(profile_raw, str):
        raise ConfigError("argument parsing error: --shared and --profile are required")
    out = (
        Path(out_raw)
        if isinstance(out_raw, str)
        else Path.home() / ".config/opencode/opencode.json"
    )
    assets = Path(assets_raw) if isinstance(assets_raw, str) else None
    if not _is_object_list(env_raw) or not all(
        isinstance(item, str) for item in env_raw
    ):
        raise ConfigError("argument parsing error: invalid --require-env")
    require_env = tuple(item for item in env_raw if isinstance(item, str))

    if not _is_object_list(cmd_raw):
        raise ConfigError("argument parsing error: invalid command")
    cmd_list = [item for item in cmd_raw if isinstance(item, str)]
    if cmd_list and cmd_list[0] == "--":
        cmd_list = cmd_list[1:]

    return Options(
        shared=Path(shared_raw),
        profile=Path(profile_raw),
        out=out,
        assets=assets,
        require_env=require_env,
        cmd=tuple(cmd_list),
    )


def run(options: Options) -> int:
    for name in options.require_env:
        if not os.environ.get(name):
            raise ConfigError(f"environment: missing or empty required variable {name}")

    if options.assets is not None and not (options.assets / "AGENTS.md").is_file():
        raise ConfigError(
            f"{options.assets}: AGENTS.md not found in --assets directory"
        )

    shared = load_fragment(options.shared)
    profile = load_fragment(options.profile)
    merged = merge_fragments(shared, profile, options.shared, options.profile)
    content = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"
    _atomic_write(options.out, content)

    if options.assets is not None:
        sync_assets(options.assets, options.out.parent)

    if options.cmd:
        try:
            os.execvp(options.cmd[0], list(options.cmd))
        except OSError as exc:
            raise ConfigError(
                f"command {options.cmd[0]}: cannot exec: {exc.strerror or exc}"
            ) from exc
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return run(parse_args(argv))
    except ConfigError as exc:
        print(f"merge_config.py: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
