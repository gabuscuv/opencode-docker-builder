"""Tests for scripts/merge_config.py."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "merge_config.py"
SHARED_CONFIG = ROOT / "config" / "shared" / "opencode.json"
SHARED_ASSETS = ROOT / "config" / "shared"
PROFILES = ("blender", "dotnet", "monogame", "python")
REQUIRED_ENV = {
    "OPENCODE_PASSWORD": "secret-test-password",
    "OPENCODE_API_KEY": "test-api-key",
    "OPENCODE_MODEL": "opencode-go/deepseek-v4.1-flash",
    "OLLAMA_BASE_URL": "http://ollama-host:11434/v1",
}


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _run_cli(
    args: list[str], env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env is not None:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=merged_env,
        check=False,
    )


def test_success_merges_permissions_syncs_assets_and_execs_cmd(tmp_path: Path) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "config" / "opencode.json"
    assets = tmp_path / "assets"
    marker = tmp_path / "cmd-ran.txt"

    _write_json(
        shared,
        {
            "model": "opencode-go/deepseek-v4.1-flash",
            "default_agent": "build",
            "providers": {"ollama": {"name": "Ollama", "models": {"a": {"name": "A"}}}},
            "agents": {
                "plan": {
                    "mode": "primary",
                    "permissions": [
                        {"action": "edit", "resource": "*", "effect": "deny"}
                    ],
                }
            },
            "permissions": [
                {"action": "read", "resource": "*.env", "effect": "deny"},
                {"action": "webfetch", "resource": "*", "effect": "ask"},
            ],
        },
    )
    _write_json(
        profile,
        {
            "mcp": {
                "servers": {
                    "blender-mcp": {"type": "local", "command": ["mcp-for-blender"]}
                }
            },
            "providers": {"ollama": {"settings": {"baseURL": "{env:OLLAMA_BASE_URL}"}}},
            "permissions": [
                {"action": "shell", "resource": "git status *", "effect": "allow"}
            ],
        },
    )
    (assets / "agents").mkdir(parents=True)
    (assets / "AGENTS.md").write_text("shared instructions\n", encoding="utf-8")
    (assets / "agents" / "explore.md").write_text("explore prompt\n", encoding="utf-8")

    # Stale assets in the output directory must be replaced by the new set.
    (out.parent / "agents").mkdir(parents=True)
    (out.parent / "agents" / "stale.md").write_text("old\n", encoding="utf-8")
    (out.parent / "AGENTS.md").write_text("old instructions\n", encoding="utf-8")

    result = _run_cli(
        [
            "--shared",
            str(shared),
            "--profile",
            str(profile),
            "--out",
            str(out),
            "--assets",
            str(assets),
            "--require-env",
            "OPENCODE_PASSWORD",
            "--",
            sys.executable,
            "-c",
            f"from pathlib import Path; Path({str(marker)!r}).write_text('ok')",
        ],
        env={"OPENCODE_PASSWORD": "secret-test-password"},
    )

    assert result.returncode == 0, result.stderr
    assert marker.read_text(encoding="utf-8") == "ok"
    merged = json.loads(out.read_text(encoding="utf-8"))
    assert merged["model"] == "opencode-go/deepseek-v4.1-flash"
    assert merged["default_agent"] == "build"
    assert merged["providers"]["ollama"] == {
        "name": "Ollama",
        "settings": {"baseURL": "{env:OLLAMA_BASE_URL}"},
        "models": {"a": {"name": "A"}},
    }
    assert merged["mcp"]["servers"]["blender-mcp"]["command"] == ["mcp-for-blender"]
    assert merged["permissions"] == [
        {"action": "webfetch", "resource": "*", "effect": "ask"},
        {"action": "shell", "resource": "git status *", "effect": "allow"},
        {"action": "read", "resource": "*.env", "effect": "deny"},
    ]
    assert (out.parent / "AGENTS.md").read_text(
        encoding="utf-8"
    ) == "shared instructions\n"
    assert sorted(p.name for p in (out.parent / "agents").iterdir()) == ["explore.md"]


def test_error_unknown_key_no_partial_write_and_cmd_not_run(tmp_path: Path) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    marker = tmp_path / "cmd-should-not-run.txt"

    _write_json(shared, {"provider": {"ollama": {}}})
    _write_json(profile, {})
    out.write_text('{"keep": true}\n', encoding="utf-8")

    result = _run_cli(
        [
            "--shared",
            str(shared),
            "--profile",
            str(profile),
            "--out",
            str(out),
            "--",
            sys.executable,
            "-c",
            f"from pathlib import Path; Path({str(marker)!r}).write_text('bad')",
        ]
    )

    assert result.returncode == 2
    assert str(shared) in result.stderr
    assert "provider" in result.stderr
    assert out.read_text(encoding="utf-8") == '{"keep": true}\n'
    assert not marker.exists()


@pytest.mark.parametrize(
    ("shared_data", "profile_data"),
    [
        ({"small_model": "x/y"}, {}),
        (
            {
                "permissions": [
                    {"action": "shell", "resource": "git push *", "effect": "deny"}
                ]
            },
            {
                "permissions": [
                    {"action": "shell", "resource": "git push *", "effect": "allow"}
                ]
            },
        ),
        (
            {},
            {
                "agents": {
                    "reviewer": {
                        "permissions": [
                            {"action": "edit", "resource": "*", "effect": "ask"}
                        ]
                    }
                }
            },
        ),
        (
            {},
            {
                "permissions": [
                    {"action": "shell", "resource": "*", "effect": "deny", "extra": 1}
                ]
            },
        ),
        ({"providers": []}, {}),
    ],
)
def test_contract_errors_exit_2_without_writing(
    tmp_path: Path, shared_data: dict[str, object], profile_data: dict[str, object]
) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "out" / "opencode.json"
    _write_json(shared, shared_data)
    _write_json(profile, profile_data)

    result = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )

    assert result.returncode == 2
    assert str(shared) in result.stderr or str(profile) in result.stderr
    assert not out.exists()


def test_duplicate_key_and_non_json_constants_rejected(tmp_path: Path) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    shared.write_text('{"model": "a", "model": "b"}', encoding="utf-8")
    _write_json(profile, {})

    duplicate = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )
    assert duplicate.returncode == 2
    assert "duplicate" in duplicate.stderr
    assert not out.exists()

    shared.write_text('{"model": NaN}', encoding="utf-8")
    constant = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )
    assert constant.returncode == 2
    assert not out.exists()


@pytest.mark.parametrize("var", sorted(REQUIRED_ENV))
@pytest.mark.parametrize("value", ["", None])
def test_missing_or_empty_required_env_exits_2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    var: str,
    value: str | None,
) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    marker = tmp_path / "cmd-should-not-run.txt"
    _write_json(shared, {})
    _write_json(profile, {})
    for key, item in REQUIRED_ENV.items():
        if key == var:
            if value is None:
                monkeypatch.delenv(key, raising=False)
            else:
                monkeypatch.setenv(key, value)
        else:
            monkeypatch.setenv(key, item)

    args: list[str] = [
        "--shared",
        str(shared),
        "--profile",
        str(profile),
        "--out",
        str(out),
    ]
    for key in sorted(REQUIRED_ENV):
        args.extend(["--require-env", key])
    args.extend(
        [
            "--",
            sys.executable,
            "-c",
            f"from pathlib import Path; Path({str(marker)!r}).write_text('bad')",
        ]
    )
    result = _run_cli(args)

    assert result.returncode == 2
    assert var in result.stderr
    assert not out.exists()
    assert not marker.exists()


def test_deep_merge_merges_objects_and_replaces_arrays(tmp_path: Path) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    _write_json(
        shared,
        {
            "providers": {
                "ollama": {
                    "name": "Shared name",
                    "settings": {"baseURL": "shared", "apiKey": "ollama"},
                    "models": {"qwen": {"name": "Q"}},
                    "allowlist": ["a", "b"],
                }
            },
            "agents": {
                "build": {"mode": "primary", "model": "m", "description": "shared"}
            },
        },
    )
    _write_json(
        profile,
        {
            "providers": {
                "ollama": {
                    "settings": {"baseURL": "profile"},
                    "models": {"qwen2": {"name": "Q2"}},
                    "allowlist": ["c"],
                }
            },
            "agents": {"build": {"description": "profile"}},
        },
    )

    result = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )

    assert result.returncode == 0, result.stderr
    merged = json.loads(out.read_text(encoding="utf-8"))
    assert merged["providers"]["ollama"] == {
        "name": "Shared name",
        "settings": {"baseURL": "profile", "apiKey": "ollama"},
        "models": {"qwen": {"name": "Q"}, "qwen2": {"name": "Q2"}},
        "allowlist": ["c"],
    }
    assert merged["agents"]["build"] == {
        "mode": "primary",
        "model": "m",
        "description": "profile",
    }


def test_permission_rule_order_shared_then_profile_then_shared_deny(
    tmp_path: Path,
) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    _write_json(
        shared,
        {
            "permissions": [
                {"action": "read", "resource": "*.env", "effect": "deny"},
                {"action": "webfetch", "resource": "*", "effect": "ask"},
                {"action": "shell", "resource": "git push *", "effect": "deny"},
                {"action": "edit", "resource": "docs/*", "effect": "allow"},
            ]
        },
    )
    _write_json(
        profile,
        {
            "permissions": [
                {"action": "shell", "resource": "git status *", "effect": "allow"},
                {"action": "shell", "resource": "rm -rf *", "effect": "deny"},
            ]
        },
    )

    result = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )

    assert result.returncode == 0, result.stderr
    merged = json.loads(out.read_text(encoding="utf-8"))
    assert merged["permissions"] == [
        {"action": "webfetch", "resource": "*", "effect": "ask"},
        {"action": "edit", "resource": "docs/*", "effect": "allow"},
        {"action": "shell", "resource": "git status *", "effect": "allow"},
        {"action": "shell", "resource": "rm -rf *", "effect": "deny"},
        {"action": "read", "resource": "*.env", "effect": "deny"},
        {"action": "shell", "resource": "git push *", "effect": "deny"},
    ]


@pytest.mark.parametrize("effect", ["allow", "ask"])
def test_profile_non_deny_cannot_override_shared_deny(
    tmp_path: Path, effect: str
) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    _write_json(
        shared,
        {
            "permissions": [
                {"action": "shell", "resource": "git push *", "effect": "deny"}
            ]
        },
    )
    _write_json(
        profile,
        {
            "permissions": [
                {"action": "shell", "resource": "git push *", "effect": effect}
            ]
        },
    )

    result = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )

    assert result.returncode == 2
    assert str(profile) in result.stderr
    assert "$.permissions[0]" in result.stderr
    assert not out.exists()


@pytest.mark.parametrize("effect", ["allow", "ask"])
def test_agent_permissions_must_be_deny_only(tmp_path: Path, effect: str) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    _write_json(shared, {})
    _write_json(
        profile,
        {
            "agents": {
                "reviewer": {
                    "permissions": [
                        {"action": "edit", "resource": "*", "effect": effect}
                    ]
                }
            }
        },
    )

    result = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )

    assert result.returncode == 2
    assert str(profile) in result.stderr
    assert "agents.reviewer.permissions[0]" in result.stderr
    assert not out.exists()


def test_unknown_keys_and_nested_duplicate_keys_rejected(tmp_path: Path) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    _write_json(shared, {})
    _write_json(profile, {"unknown_top_level": True})

    unknown = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )
    assert unknown.returncode == 2
    assert str(profile) in unknown.stderr
    assert "unknown_top_level" in unknown.stderr
    assert not out.exists()

    profile.write_text(
        '{"providers": {"ollama": {"name": "a", "name": "b"}}}',
        encoding="utf-8",
    )
    duplicate = _run_cli(
        ["--shared", str(shared), "--profile", str(profile), "--out", str(out)]
    )
    assert duplicate.returncode == 2
    assert "duplicate" in duplicate.stderr
    assert "$.providers.ollama.name" in duplicate.stderr
    assert not out.exists()


def test_invalid_assets_fail_without_partial_write(tmp_path: Path) -> None:
    shared = tmp_path / "shared.json"
    profile = tmp_path / "profile.json"
    out = tmp_path / "opencode.json"
    assets = tmp_path / "assets"
    _write_json(shared, {})
    _write_json(profile, {})
    out.write_text('{"keep": true}\n', encoding="utf-8")
    assets.mkdir()

    result = _run_cli(
        [
            "--shared",
            str(shared),
            "--profile",
            str(profile),
            "--out",
            str(out),
            "--assets",
            str(assets),
        ]
    )

    assert result.returncode == 2
    assert "AGENTS.md" in result.stderr
    assert out.read_text(encoding="utf-8") == '{"keep": true}\n'


def test_shared_agent_frontmatter_has_no_v1_or_legacy_fields() -> None:
    expected_models = {
        "explore.md": "ollama/qwen3.5:4b",
        "reviewer.md": "opencode-go/kimi-k3.1-pro",
        "tester.md": "ollama/qwen2.5-coder:14b",
    }
    agent_files = sorted((SHARED_ASSETS / "agents").glob("*.md"))
    assert [path.name for path in agent_files] == sorted(expected_models)

    for path in agent_files:
        text = path.read_text(encoding="utf-8")
        assert text.startswith("---\n"), path
        frontmatter_text, body = text[4:].split("\n---\n", 1)
        fields: dict[str, str] = {}
        for line in frontmatter_text.splitlines():
            key, separator, value = line.partition(":")
            assert separator == ":", (path, line)
            field = key.strip()
            assert field not in fields, (path, field)
            fields[field] = value.strip()
        assert set(fields) == {"description", "mode", "model"}, path
        for forbidden in ("permission", "permissions", "tools", "temperature"):
            assert forbidden not in fields, (path, forbidden)
        assert fields["mode"] == "subagent", path
        assert fields["model"] == expected_models[path.name], path
        assert fields["description"], path
        assert body.strip(), path


@pytest.mark.parametrize("profile", PROFILES)
def test_all_four_profiles_merge_with_shared_config(
    tmp_path: Path, profile: str
) -> None:
    out = tmp_path / profile / "opencode.json"
    args: list[str] = [
        "--shared",
        str(SHARED_CONFIG),
        "--profile",
        str(ROOT / "config" / profile / "opencode.json"),
        "--out",
        str(out),
        "--assets",
        str(SHARED_ASSETS),
    ]
    for key in sorted(REQUIRED_ENV):
        args.extend(["--require-env", key])

    result = _run_cli(args, env=REQUIRED_ENV)

    assert result.returncode == 0, result.stderr
    merged = json.loads(out.read_text(encoding="utf-8"))
    assert merged["model"] == "{env:OPENCODE_MODEL}"
    assert merged["default_agent"] == "build"
    assert merged["providers"]["ollama"]["settings"] == {
        "baseURL": "{env:OLLAMA_BASE_URL}",
        "apiKey": "ollama",
    }
    assert "opencode-go" in merged["providers"]
    assert merged["permissions"][-2:] == [
        {"action": "shell", "resource": "git push *", "effect": "deny"},
        {"action": "read", "resource": "*.env", "effect": "deny"},
    ]
    for agent_name in ("plan", "explore", "reviewer"):
        rules = merged["agents"][agent_name]["permissions"]
        assert rules, agent_name
        assert all(rule["effect"] == "deny" for rule in rules), agent_name
    if profile == "blender":
        servers = merged["mcp"]["servers"]
        assert set(servers) == {"blender-mcp"}
        blender = servers["blender-mcp"]
        assert blender["type"] == "local"
        assert blender["command"] == ["mcp-for-blender"]
        assert "enabled" not in blender
        assert blender["environment"] == {
            "BLENDER_HOST": "127.0.0.1",
            "BLENDER_PORT": "9876",
            "BLENDER_MCP_SAFE_MODE": "1",
        }
    else:
        assert "mcp" not in merged
    assert (out.parent / "AGENTS.md").read_bytes() == (
        SHARED_ASSETS / "AGENTS.md"
    ).read_bytes()
    assert sorted(p.name for p in (out.parent / "agents").iterdir()) == [
        "explore.md",
        "reviewer.md",
        "tester.md",
    ]
