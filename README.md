# Modular DockerBuilder

Four Docker images running **OpenCode 2** (`@opencode/cli`, pinned `2.6.7`) for isolated coding
workflows on an x86_64 Linux host:

| Profile | Compose service | Toolchain / runtime | Networking & GPU |
|---|---|---|---|
| `blender` | `opencode-blender` (+ `squid`) | Ubuntu 24.04, Blender `4.5.17` (default) and `5.3.1` (`blender-4.5`, `blender-5.3`), `.NET 10` runtime, `uv` `0.13.15`, `mcp-for-blender` `2.5.2`, Xvfb `:99`, Cycles CUDA | `internal: true` network only (`172.30.0.0/24`), all egress through Squid; NVIDIA GPU reserved by UUID |
| `dotnet` | `opencode-dotnet` (+ `opencode-dotnet-init`) | `mcr.microsoft.com/dotnet/sdk:10.0` (Ubuntu 24.04), Python 3.12, OpenCode 2.6.7 | Default bridge network; direct Ollama via `extra_hosts`; NVIDIA GPU not reserved |
| `monogame` | `opencode-monogame` (+ `opencode-monogame-init`) | `mcr.microsoft.com/dotnet/sdk:10.0`, Mono (`mono-complete`, `mono-xbuild`), MonoGame SDK `3.6`, Python 3.12 | Default bridge network; direct Ollama via `extra_hosts`; reference NVIDIA GPU reservation (`count: all`) |
| `python` | `opencode-python` | Ubuntu 24.04, Python 3.12, `uv` `0.13.15` (image pin), `ruff` `0.17.7`, `pyright` `1.1.414`, `pytest` `9.2.0` | Default bridge network; direct Ollama via `extra_hosts`; NVIDIA GPU not reserved |

`reference/` and earlier reference Compose projects were removed from this repository after the
Phase 1 / Phase 2 acceptance tests passed. `PLAN.md` retains the audit, resolved conflicts, user
decisions, and verification results. `AGENTS.md` defines repository rules and verification gates.

## Repository layout

    compose.yml                       Unified Compose services (no top-level `name:`), volumes, networks
    env.example                       Placeholder environment variables (safe to pass to `config -q`)
    pyproject.toml                    Python >=3.12 metadata; ruff, pyright strict, pytest config and dev pins
    .dockerignore                     Excludes `.env`, `.venv/`, `.git/`, caches, `reference/` from build context
    AGENTS.md                         Repository build/verify rules and contracts
    PLAN.md                           Phase plan, 1.0 reference audit, user decisions, verification results
    dockerfiles/
      blender/{Dockerfile,entrypoint.sh,init_blender.py}
      {dotnet,monogame,python}/Dockerfile
    config/
      shared/{opencode.json,AGENTS.md,agents/{explore,reviewer,tester}.md}
      {blender,dotnet,monogame,python}/opencode.json
    scripts/
      merge_config.py                 Stdlib-only config merger + asset sync + exec CMD (container ENTRYPOINT)
      opencode-docker                 Host-side Bash wrapper around `docker compose`
    squid/squid.conf                  Squid egress proxy allowlist and Ollama ACL
    tests/test_merge_config.py        Contract tests for `merge_config.py`

## Prerequisites

- **Host:** x86_64 Linux, Docker Engine and the Compose plugin (`docker compose`), with your user
  able to access the Docker daemon. A non-root container user is used inside every service
  (`HOST_UID`/`HOST_GID`, default `1000`).
- **NVIDIA** (for `blender` and `monogame`, which both carry NVIDIA GPU reservations in
  `compose.yml`): NVIDIA driver, `nvidia-smi`, and `nvidia-container-toolkit` configured in Docker.
- **Ollama server:** reachable from the host / Squid at a numeric IP on port `11434`. If Ollama runs
  on another machine, it must bind to a reachable interface (not `127.0.0.1` only). Configure the
  models referenced by the shared config: `qwen2.5-coder:14b`, `qwen3.5:9b-q8_0`, `qwen3.5:4b` (the
  fast `qwen3.5:4b` model is used by the `title` agent and local subagents).
- **OpenCode Go API key:** used as `OPENCODE_API_KEY` (with the default model
  `opencode-go/deepseek-v4.1-flash`, or another model set in `OPENCODE_MODEL`).
- **Development checks:** Python >=3.12, `ruff` `0.17.7`, `pyright` `1.1.414`, `pytest` `9.2.0`,
  `shellcheck`, and `hadolint`.

## Quickstart

### 1. Configure `.env`

```sh
cp env.example .env
```

Edit `.env` on disk (keep secrets in `.env` only — never in build args, committed JSON, images, or
logs, and keep `.env` out of Git). `.env` is excluded from Docker build contexts by `.dockerignore`.

| Variable | Required value / meaning |
|---|---|
| `HOST_UID`, `HOST_GID` | Host user/group ID for containers, volumes and tmpfs ownership (default `1000`); also passed as image build `UID`/`GID` |
| `OPENCODE_PASSWORD` | Basic-auth password for user `opencode` on each container's OpenCode server (port 4096, not published) |
| `OPENCODE_API_KEY` | Real OpenCode Go API key (OpenCode native env credential handling) |
| `OPENCODE_MODEL` | Default model reference; `{env:OPENCODE_MODEL}` in merged config (example default `opencode-go/deepseek-v4.1-flash`) |
| `OLLAMA_BASE_URL` | Keep `http://ollama-host:11434/v1` — the hostname `ollama-host` must appear in the URL for Squid `dstdomain` ACL matching |
| `OLLAMA_IP` | Numeric IP of the Ollama host (replaces `<OLLAMA_IP>` placeholder; `<OLLAMA_IP>` is only a placeholder for `config -q` checks) |
| `NVIDIA_GPU_UUID` | Real GPU UUID for Blender (`nvidia-smi --query-gpu=uuid --format=csv,noheader`); `GPU-EXAMPLE` is a placeholder |
| `WORKSPACE_DIR` | Base host workspace directory; each profile mounts `WORKSPACE_DIR/<profile>` at `/workspace` (relative paths are relative to the repo root, e.g. `./workspace`, or an absolute path) |
| `OPENCODE_VERSION`, `BLENDER_45_VERSION`, `BLENDER_53_VERSION`, `BLENDER_45_SHA256`, `BLENDER_53_SHA256`, `BLENDER_MCP_VERSION`, `UV_VERSION` | Pinned build arguments; keep values from `env.example` unless intentionally updating pins (see `AGENTS.md`) |
| `BLENDER_BIN` | Blender executable inside the Blender container: `blender-4.5` (default) or `blender-5.3` |

### 2. Prepare workspace projects

Each profile has its own host workspace directory mounted at `/workspace` in its container:
`WORKSPACE_DIR/<profile>` (`workspace/blender`, `workspace/dotnet`, `workspace/monogame`,
`workspace/python` with the default `WORKSPACE_DIR=./workspace`). A project passed to
`scripts/opencode-docker` must be one existing directory name directly under its profile directory:

```sh
# With WORKSPACE_DIR=./workspace (the default in env.example):
mkdir -p workspace/blender/PROJECT_A
mkdir -p workspace/dotnet/PROJECT_B
# If WORKSPACE_DIR is another path (relative or absolute), create <profile>/<project> inside it.
```

Container paths stay profile-relative: `workspace/blender/PROJECT_A` is `/workspace/PROJECT_A`
inside `opencode-blender`, and `workspace/dotnet/PROJECT_B` is `/workspace/PROJECT_B` inside
`opencode-dotnet`. Ensure the profile directories are writable by `HOST_UID`/`HOST_GID`; the
wrapper script creates a missing profile directory if permissions allow.

### 3. Build and validate

Build context is always the repository root:

```sh
docker compose --env-file env.example config -q   # schema/config check with non-secret placeholders
docker compose config -q                          # check with .env
docker compose build                              # builds all four images (uses .env)
```

Or build a single image directly (examples in `AGENTS.md`):

```sh
docker build -f dockerfiles/python/Dockerfile .
docker build -f dockerfiles/dotnet/Dockerfile .
docker build -f dockerfiles/monogame/Dockerfile .
docker build -f dockerfiles/blender/Dockerfile .
```

### 4. Launch a profile and attach the TUI

Use the wrapper script from **any working directory**:

```sh
./scripts/opencode-docker --name <blender|dotnet|monogame|python> [project]
./scripts/opencode-docker --list [--name <blender|dotnet|monogame|python>]
```

List the available project folders in each profile workspace (missing workspace directories are
created automatically; `--name` limits the list to one profile):

```sh
./scripts/opencode-docker --list
./scripts/opencode-docker --list --name blender
```

Examples:

```sh
mkdir -p workspace/blender/blender-project workspace/dotnet/dotnet-project
mkdir -p workspace/python/python-project workspace/monogame/monogame-project
./scripts/opencode-docker --name python python-project
./scripts/opencode-docker --name dotnet dotnet-project
./scripts/opencode-docker --name blender blender-project
./scripts/opencode-docker --name monogame monogame-project
./scripts/opencode-docker --name python            # no project -> /workspace (workspace/python)
```

Behavior:

1. Validates `--name` (one of `blender`, `dotnet`, `monogame`, `python`) and, when given, validates
   that `project` is one non-traversing directory name (`not ".", "..", or containing "/"`) that
   exists directly under `WORKSPACE_DIR/<profile>`. Bad names/projects exit with **code 2**.
   `--list` lists direct project directories for all profiles (or one with `--name`), creating
   missing profile workspace directories first; it does not start containers.
2. Runs `docker compose up -d --wait opencode-<profile>` (starting required dependencies such as
   `squid` for Blender or one-shot `*-init` volume-ownership containers). Services do not publish
   host ports; they only `expose` `4096` on the Docker network.
3. Runs `docker compose exec -w <dir> opencode-<profile> opencode --server http://127.0.0.1:4096 <dir>`
   where `<dir>` is `/workspace` or `/workspace/<project>`. The TUI attaches inside the container
   to its own local OpenCode server (`127.0.0.1:4096` is in `NO_PROXY`).

The script resolves the repo from its own path (following symlinks), reads `.env` from the repo
root, and uses `--project-directory <repo>`. It embeds host defaults
(`/srv/opencode-dockers`, `/srv/opencode-dockers/workspace`, `/srv/opencode-dockers/.env`,
`/srv/opencode-dockers/compose.yml`) so a copy installed in `~/.local/bin/opencode-docker` works
from any working directory. Override with `OPENCODE_DOCKER_REPO_DIR`,
`OPENCODE_DOCKER_ENV_FILE`, `WORKSPACE_DIR`, or `COMPOSE_FILE`. Run it from `PATH` with:

```sh
PATH="$PATH:$HOME/.local/bin" opencode-docker --list
```

### Manual Compose operations

```sh
docker compose up -d --wait opencode-python
docker compose ps
docker compose logs -f opencode-python
docker compose stop                    # stops cleanly; Blender logs "[Sandbox] Shutdown complete."
docker compose up -d --wait opencode-python   # named volumes -> sessions persist across down/up
```

`docker compose down` (without `-v`) keeps named volumes; `docker compose down -v` deletes all
per-profile volumes for the project, including saved OpenCode sessions.

## Configuration merge model

All four images use the same stdlib-only ENTRYPOINT (`scripts/merge_config.py`, Python >=3.12):

```text
/opt/scripts/merge_config.py
  --shared /opt/config/shared/opencode.json
  --profile /opt/config/<profile>/opencode.json
  --assets /opt/config/shared
  --require-env OPENCODE_PASSWORD --require-env OPENCODE_API_KEY
  --require-env OPENCODE_MODEL --require-env OLLAMA_BASE_URL
```

On every container start, before the CMD runs, it:

- Verifies all four required variables are non-empty (missing or empty names the variable, exits 2,
  does not run CMD).
- Parses strict JSON (rejects duplicate keys, NaN/Infinity constants, unknown top-level keys,
  invalid rule fields/types, and non-deny rules in `agents.*.permissions`).
- Merges shared + profile fragments:
  - Allowed top-level keys: `$schema`, `model`, `default_agent`, `providers`, `permissions`,
    `agents`, `mcp`.
  - Objects deep-merge; profile scalars win; arrays replace.
  - `permissions` (last match wins) are ordered: shared non-deny rules, then profile rules, then
    shared deny rules. Shared denies (`shell` `git push *` and `read` `*.env`) therefore cannot be
    excepted; a profile non-deny rule with the same `(action, resource)` is a `ConfigError`.
- Atomically writes `~/.config/opencode/opencode.json` (temp file + `os.replace`) into a per-start
  writable tmpfs. Config is **rebuilt on every start and never persisted**.
- With `--assets`, copies `AGENTS.md` and replaces `agents/*.md` into the output directory
  (`~/.config/opencode/`), removing stale `agents/*.md` files.
- Executes CMD via `os.execvp` only after all steps succeed.

It performs **no** environment variable expansion of `{env:...}` strings; OpenCode performs that
substitution natively (`model` = `{env:OPENCODE_MODEL}`, Ollama `settings.baseURL` =
`{env:OLLAMA_BASE_URL}`).

Standalone CLI contract:

```text
scripts/merge_config.py --shared P --profile P [--out P] [--assets DIR]
                       [--require-env NAME]... [-- CMD...]
```

Default `--out` is `Path.home() / ".config/opencode/opencode.json"`. Errors print the file path and
JSON path to stderr and exit `2`.

## Shared OpenCode configuration

`config/shared/opencode.json`:

- `default_agent: "build"`, `model: "{env:OPENCODE_MODEL}"`.
- `providers.opencode-go: {}` and `providers.ollama` (`apiKey: "ollama"` placeholder, models
  `qwen2.5-coder:14b`, `qwen3.5:9b-q8_0`, `qwen3.5:4b`, context/output limits preserved).
- Primary agents: `build` (`opencode-go/deepseek-v4.1-flash`), `plan` (`opencode-go/kimi-k3.1-pro`,
  edit denied), `greenfield` (`opencode-go/kimi-k3.2-flash`), `local-coder`
  (`ollama/qwen2.5-coder:14b`). The `title` agent uses `ollama/qwen3.5:4b`.
- Subagents `explore`, `reviewer`, `tester` come from `config/shared/agents/*.md` (prompts, modes and
  models preserved; legacy `temperature` and frontmatter `tools` removed). Their permissions live
  in `agents.<name>.permissions` in JSON and are **deny-only** (`edit`/`shell` where applicable).

Profile fragments (`config/{blender,dotnet,monogame,python}/opencode.json`):

- Blender adds `mcp.servers.blender-mcp` (`type: "local"`, `command: ["mcp-for-blender"]`, V2
  `environment` for `BLENDER_HOST`/`BLENDER_PORT`/`BLENDER_MCP_SAFE_MODE`, no legacy `enabled` key).
- Dotnet, monogame, and python are `{}` (shared config only).

## Runtime, isolation and security model

- **Non-root and UID/GID alignment:** images use `ARG UID`/`ARG GID` and `usermod`/`groupmod` to map
  the `ubuntu` user; Compose runs containers as `${HOST_UID:-1000}:${HOST_GID:-1000}`. One-shot
  `opencode-dotnet-init` and `opencode-monogame-init` containers run as root (`restart: "no"`) to
  create and `chown` named volumes for the non-root user before the main service starts.
- **Hardening:** all services set `init: true`, `read_only: true`, `cap_drop: [ALL]` (Squid adds
  `SETGID`/`SETUID` as in the reference), and `security_opt: ["no-new-privileges:true"]`. No
  `privileged`, no Docker socket mount, no published ports. `/tmp`, `/run`, `~/.cache`,
  `~/.config/opencode` are bounded tmpfs mounts owned by `HOST_UID`/`HOST_GID` where appropriate
  (Blender also mounts `/tmp/.X11-unix` and `shm_size: 2gb`; dotnet/monogame also mount tmpfs at
  `~/.nuget` and `~/.templateengine` so `dotnet new`/NuGet work on a read-only rootfs while the
  `~/.nuget/packages` named volume persists packages).
- **Per-profile workspaces:** each service bind-mounts `${WORKSPACE_DIR}/<profile>` at `/workspace`,
  so `workspace/blender`, `workspace/dotnet`, `workspace/monogame` and `workspace/python` are
  isolated from each other on the host.
- **Workspace and project config isolation:** `OPENCODE_DISABLE_PROJECT_CONFIG=1` is set on every
  service. Workspace `opencode.json` and workspace `.opencode/agents` are ignored, preventing a
  workspace project from overriding shared `git push` / `.env` denies. In OpenCode `2.6.7` this
  flag also disables **workspace `AGENTS.md`** discovery, so the bundled repository
  `AGENTS.md` at `~/.config/opencode/AGENTS.md` (synced from `config/shared/AGENTS.md`) is the
  project instruction file loaded into session context (documented user decision 12 in `PLAN.md`).
- **Blender network isolation and Squid:**
  - `opencode-blender` attaches **only** to `agent-internal` (`name: opencode-internal`,
    `internal: true`, subnet `172.30.0.0/24`), which has no gateway to external networks. Direct
    (non-proxy) connections from Blender fail at DNS/routing.
  - `squid` is dual-homed on `agent-internal` (`172.30.0.2`) and `egress` (`name: opencode-egress`).
  - Blender sets `HTTP_PROXY`/`HTTPS_PROXY` (and lowercase) to `http://squid:3128` and
    `NO_PROXY`/`no_proxy` to `localhost,127.0.0.1`. `ollama-host` is deliberately **never** in
    `NO_PROXY`, so Ollama calls from Blender also go through Squid.
  - Squid allowlist: `.opencode.ai` (leading dot matches `opencode.ai` and subdomains like
    `models.opencode.ai`), `accounts.google.com`, `oauth2.googleapis.com`, `googleapis.com`, plus a
    narrow `ollama_host`/`ollama_port` (`dstdomain ollama-host`, `port 11434`) allow placed before
    `http_access deny !Safe_ports`. Squid gets `extra_hosts: ["ollama-host:${OLLAMA_IP}"]` and
    resolves `ollama-host` from `/etc/hosts`. Other hosts and `ollama-host` on other ports are denied
    (403).
- **Non-Blender Ollama routing:** `dotnet`, `monogame` and `python` sit on the default bridge network
  with direct outbound access and receive `extra_hosts: ["ollama-host:${OLLAMA_IP}"]`, so they reach
  `http://ollama-host:11434/v1` directly without Squid.
- **Blender startup and MCP:**
  - `entrypoint.sh` removes stale `/tmp/.X99-lock` and X99 socket before starting Xvfb, starts Blender
    with `/opt/scripts/init_blender.py`, waits for MCP socket `127.0.0.1:9876`, and starts
    `opencode serve --hostname 0.0.0.0 --port 4096` in the background.
  - `init_blender.py` enables Cycles with CUDA `compute_device_type` and CUDA-only devices, and
    loads the `blender_mcp` add-on from the running Blender version's `scripts/addons` directory
    under `/opt/blender/<version>/` on a timer.
  - The shell uses `wait -n` over OpenCode, Blender and Xvfb; **any** child exit (including a clean
    exit 0) causes a non-zero script exit and triggers cleanup of remaining processes
    (`[Sandbox] Shutdown complete.`). `SIGTERM`/`SIGINT` also exit non-zero (143/130) after cleanup.
  - Healthcheck performs an authenticated `GET http://127.0.0.1:4096/api/info` as user `opencode`
    (password read from `OPENCODE_PASSWORD` inside Python, never on the command line) and verifies
    the X11 socket.
  - MCP is local stdio (`mcp-for-blender` preinstalled via `uv tool` at build time; `UV_OFFLINE=1` at
    runtime; no `npx`/`uvx` runtime downloads). `BLENDER_MCP_SAFE_MODE=1` restricts
    `execute_blender_code` to safe Python AST patterns.

## Persistence

Named volumes are per profile (and prefixed with the Compose project name):

| Volume keys | Mount target(s) | Purpose |
|---|---|---|
| `blender-data`, `blender-state` | `~/.local/share/opencode`, `~/.local/state/opencode` | OpenCode database/sessions and state (survive `down`/`up`) |
| `blender-config` | `~/.config/blender` | Reference Blender user config mount |
| `dotnet-data`, `dotnet-state` | `~/.local/share/opencode`, `~/.local/state/opencode` | Dotnet profile OpenCode data/state |
| `dotnet-home`, `dotnet-nuget-packages` | `~/.dotnet`, `~/.nuget/packages` | .NET CLI and NuGet package caches |
| `monogame-data`, `monogame-state` | `~/.local/share/opencode`, `~/.local/state/opencode` | MonoGame profile OpenCode data/state |
| `monogame-home`, `monogame-nuget-packages` | `~/.dotnet`, `~/.nuget/packages` | MonoGame .NET CLI and NuGet package caches |
| `python-data`, `python-state` | `~/.local/share/opencode`, `~/.local/state/opencode` | Python profile OpenCode data/state |

`~/.config/opencode` is a tmpfs per start: merged `opencode.json`, `AGENTS.md` and `agents/*.md` are
regenerated by `merge_config.py` on every container start.

## Pinned versions

| Tool / image | Pin | Release date / note |
|---|---|---|
| OpenCode (`@opencode/cli`) | `2.6.7` via `https://opencode.ai/v2/install` | `2026-12-22` — explicit user override of the 14-day rule |
| Blender | `4.5.17` and `5.3.1` (`BLENDER_45_SHA256` / `BLENDER_53_SHA256` verified at build) | `4.5.17` `2026-11-24`; `5.3.1` release archive |
| `uv` (Blender installer; Python image `COPY --from`) | `0.13.15` (`ghcr.io/astral-sh/uv:0.13.15`) | `2026-12-12` |
| `mcp-for-blender` | `2.5.2` (`uv tool install` on Python 3.11) | `2026-12-08` |
| Squid | `ubuntu/squid:6.6-24.04_edge@sha256:d9c34c5ab74c6dd41cf1070d9b4221aac072e67e983527ca2d41512958f77506` | tag pushed `2026-11-18` (tag + digest) |
| Base images | `ubuntu:24.04`, `mcr.microsoft.com/dotnet/sdk:10.0`, `mcr.microsoft.com/dotnet/runtime:10.0` | Ubuntu 24.04 system `python3` is Python 3.12; Blender image copies the .NET 10 runtime from the official runtime image |
| MonoGame SDK | `3.6` (`MONOGAME_VERSION=3.6`) | Legacy MonoGame 3.6 SDK from official GitHub release |
| Python dev tools (host tests and Python image) | `pytest==9.2.0`, `pyright==1.1.414`, `ruff==0.17.7` | Pinned in `pyproject.toml` (and Dockerfile for Python image) |

Never use `latest` tags. Changes to pins must satisfy `AGENTS.md` guardrails (list release dates and
any replacement before using it).

## Development and verification

Set up a local Python >=3.12 virtual environment with the pinned dev tools (for example with `pip`
or `uv`), and ensure `shellcheck` and `hadolint` are on `PATH`.

`AGENTS.md` requires running the applicable checks after every edit:

| Changed | Run |
|---|---|
| `*.py` | `ruff check . && ruff format --check . && pyright && pytest -q` |
| Shell scripts | `shellcheck dockerfiles/blender/entrypoint.sh scripts/opencode-docker` |
| `Dockerfile` | `hadolint <file> && docker build -f <file> .` |
| `compose.yml`, `env.example` | `docker compose --env-file env.example config -q` |
| `config/**` | `pytest -q && docker compose build` (when `compose.yml` exists) |

Notes:

- `pyproject.toml` runs `pyright` in strict mode and skips `reference` (historical, now deleted) and
  `dockerfiles/blender/init_blender.py` (Blender's runtime `bpy` API, which also uses `getattr` for
  Blender plugin introspection). `ruff` targets Python 3.12 with import sorting (`I`).
- `scripts/merge_config.py` is stdlib-only; it imports nothing third-party.
- `scripts/opencode-docker` and Blender's `entrypoint.sh` are Bash (`set -Eeuo pipefail`).

## Known limitations and operational notes

- **MonoGame 3.6 effect compilation on Linux:** the Linux SDK's `EffectProcessor` throws
  `System.NotImplementedException` for `.fx` effects (shader compilation requires Windows DirectX
  tools, or Wine plus Windows tools not included in the reference/plan). Per user decision 11, the
  image stays pinned to MonoGame 3.6 and verified builds use a DesktopGL project with a compiled
  texture (`TextureProcessor`) plus an effect source included in the project/output. Shader
  compilation itself is not supported in this image without adding Wine/Windows tools.
- **NVIDIA requirement for `monogame`:** `compose.yml` keeps the reference `deploy` GPU reservation
  (`driver: nvidia`, `count: all`) on `opencode-monogame`. Starting `opencode-monogame` requires the
  NVIDIA runtime configured on the Docker host, even though project builds only use CPU/Mono.
- **Workspace `AGENTS.md` vs security flag:** because `OPENCODE_DISABLE_PROJECT_CONFIG=1` is kept on
  every service, OpenCode `2.6.7` skips workspace `AGENTS.md` discovery (user decision 12). Only
  the bundled `~/.config/opencode/AGENTS.md` is injected as ambient instructions. Do not unset the
  flag casually: doing so also loads workspace `opencode.json`/agents and can override or strip
  shared denies and global agent configuration.
- **Blender / Squid non-fatal log messages (inherited reference behavior, kept by audit):**
  - `init_blender.py` logs a non-fatal `RuntimeError` from its `preferences.addons` check after
    `addon_utils.enable(..., default_set=False)` even though the add-on loads, serves on port 9876,
    returns scene info via MCP, and OpenCode reports `blender-mcp` `connected`. Also, Blender's
    default startup scene uses Eevee, so `init_blender.py` sets Cycles `scene.cycles.device` to
    `GPU` on scenes already using Cycles (CUDA device preferences are always configured; set
    `render.engine = "CYCLES"` and `scene.cycles.device = "GPU"` for a scene to render on the GPU).
  - Squid's `cache_dir null /tmp` logs a non-fatal notice on the pinned Ubuntu Squid build, and
    `via off` emits a non-fatal `HTTP requires the use of Via` warning during `-k parse`. Both are
    audit `keep` directives; Squid runs healthy.
- **Fixed global names on shared Docker daemons:** `compose.yml` uses fixed container names
  (`opencode-blender`, `squid`, `opencode-dotnet`, `opencode-monogame`, `opencode-python`) and fixed
  network names (`opencode-internal` with subnet `172.30.0.0/24`, `opencode-egress`). On a host that
  already has containers or networks with those names/subnet (for example a previous reference
  deployment), plain `docker compose up` will conflict. Either remove/retire the old stack cleanly
  or run Compose with an override file that changes container names/IPs and uses external networks
  (document in your local runbook; keep such overrides untracked).
- **Blender service dependency:** starting `opencode-blender` automatically starts and waits for
  `squid` to be healthy (`depends_on: condition: service_healthy`). Non-Blender profiles do not
  depend on Squid.
