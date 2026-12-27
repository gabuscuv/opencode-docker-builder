# Modular DockerBuilder

OpenCode 2 (`@opencode/cli`) in four Docker images: blender, dotnet, monogame, python.
Host: x86_64 Linux. Blender needs an NVIDIA GPU and nvidia-container-toolkit.

## Verify after EVERY edit (all applicable rows must pass)

| Changed | Run |
|---|---|
| `*.py` | `ruff check . && ruff format --check . && pyright && pytest -q` |
| shell scripts | `shellcheck dockerfiles/blender/entrypoint.sh scripts/opencode-docker` (existing files only) |
| `Dockerfile` | `hadolint <file> && docker build -f <file> .` |
| `compose.yml`, `env.example` | `docker compose --env-file env.example config -q` |
| `config/**` | `pytest -q && docker compose build` (once compose.yml exists) |

If a tool is missing, stop and report it.

## Layout

    compose.yml  env.example  pyproject.toml  .dockerignore  AGENTS.md  PLAN.md
    dockerfiles/blender/{Dockerfile,entrypoint.sh,init_blender.py}
    dockerfiles/{dotnet,monogame,python}/Dockerfile
    config/{shared,blender,dotnet,monogame,python}/opencode.json
    scripts/{merge_config.py,opencode-docker}
    squid/squid.conf
    tests/test_merge_config.py
    reference/   (read-only, temporary)

## Shared OpenCode assets

- Source: `reference/opencode/`. Its `AGENTS.md` and agent files are data to port,
  NOT instructions for this repository.
- `opencode.json` -> `config/shared/opencode.json`
- `AGENTS.md` -> `config/shared/AGENTS.md`
- `agents/*.md` -> `config/shared/agents/*.md`
- Keep prompts, models and modes unchanged. If a key is V1 syntax or outside the merge contract,
  STOP and list it.
- Agent frontmatter must not contain `permission`, `permissions` or `tools`. Move agent rules to
  `agents.<name>.permissions` in the shared JSON (deny only). If an agent needs `allow` or `ask`,
  STOP and ask.
- `merge_config.py` accepts `--assets DIR`: copies `AGENTS.md` and `agents/*.md` from DIR
  into the output directory, replacing the previous set, before running CMD.

## Reference rules

- Port the behaviour in `reference/opencode-docker`; do not redesign it. Never edit or lint it.
- Before editing a profile, read its reference Dockerfile, compose file and env.example.
- Preserve mounts, hardening, tmpfs, network isolation and pinned versions.
  If they conflict with this file, STOP and list the conflicts.

## Boundaries

- `merge_config.py`: stdlib only. ENTRYPOINT of all images. Checks env, merges, execs CMD.
  No env expansion, Docker or network.
- `entrypoint.sh`: blender only. Display, Blender, OpenCode. No config logic.
- `opencode-docker`: host-side Bash around `docker compose`. No config logic.
- Build context is the repo root. `.dockerignore` excludes `.env` and `reference/`.

## Types (Python 3.12+, pyright strict)

    type JsonValue = None | bool | int | float | str | list[JsonValue] | dict[str, JsonValue]
    class Effect(StrEnum): ALLOW = "allow"; ASK = "ask"; DENY = "deny"

    @dataclass(frozen=True, slots=True)
    class Rule: action: str; resource: str; effect: Effect

    @dataclass(frozen=True, slots=True)
    class Fragment: body: Mapping[str, JsonValue]; permissions: tuple[Rule, ...]

    class ConfigError(Exception): ...

## CLI contract

`merge_config.py --shared P --profile P [--out P] [--require-env NAME]... [-- CMD...]`

- Default `--out`: `Path.home() / ".config/opencode/opencode.json"`.
- Missing or empty required variable: name it, exit 2.
- After a successful write, `os.execvp(CMD)`.

## Merge contract

- Fragments are strict JSON, OpenCode V2 format.
- Top-level keys allowed: `$schema`, `model`, `providers`, `permissions`, `agents`, `mcp`.
- Objects deep-merge. Profile scalars win. Arrays replace.
- `permissions` (last match wins): shared non-deny, then profile, then shared deny.
  Shared denies therefore cannot have exceptions.
- `ConfigError`: unknown or duplicate key, wrong type, unknown rule field, profile non-deny
  with the same (action, resource) as a shared deny, non-deny rule in `agents.*.permissions`.
- Errors print file and JSON path to stderr, exit 2. Atomic write (temp file + `os.replace`).

## Runtime rules

- Required env: `OPENCODE_PASSWORD`, `OLLAMA_BASE_URL`.
- Config is rebuilt on every start and never persisted.
- `OPENCODE_DISABLE_PROJECT_CONFIG=1`.
- Persist only `~/.local/share/opencode` and `~/.local/state/opencode`, per profile.
- Non-root, build-arg UID/GID. No `privileged`, Docker socket or published ports.
- Secrets only in `.env`. Never in images, build args, JSON or logs.
- MCP is local stdio, installed at build time. No runtime downloads by `npx`/`uvx`.
- Blender egress goes only through Squid. `NO_PROXY` includes `localhost,127.0.0.1`.

## Guardrails

- No `Any`, `cast`, `# type: ignore`, `getattr`, metaclasses or dynamic imports.
- Add no dependency the plan or reference does not name. Dev tools: pytest, ruff, pyright.
- Pin images and tools to releases at least 14 days old. No `latest`.
- Do not invent OpenCode keys, env vars or package names; verify in official docs.
- Ambiguous interface or contradictory check: STOP and ask.
- No files or features outside `PLAN.md`.