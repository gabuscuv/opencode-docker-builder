# Plan

## Preconditions

- `reference/opencode-docker/{opencode-blender,opencode-dotnet,opencode-monogame-migrator,opencode-python}/`
- `reference/opencode/{AGENTS.md,opencode.json,agents/{explore,reviewer,tester}.md}`
- No real `.env` files or literal API keys under `reference/`.
- Build host has an NVIDIA GPU and nvidia-container-toolkit.

## Phase 1 [agent: greenfield | Kimi K3.2 Flash]

Scope note (user decisions 1 and 10): 1.0–1.4 were executed and verified in the original
sandbox (decision 1 stopped before 1.5 there). On 2026-12-28, on the NVIDIA build host with
rootful Docker access granted, user-local pinned shellcheck/hadolint, and `.env` provided by
the user, user decision 10 ("Full Phase 1 incl. 1.8") superseded the stop-before-1.5 part of
decision 1. 1.5–1.7 are executed and verified; 1.8 runs on that host.

- [x] 1.0 Audit both reference trees. Append to `PLAN.md`: each service option marked
      keep, shared or conflict; each OpenCode key and permission with its V2 equivalent.
      Accept: nothing unlisted. STOP on any conflict.
      Result: audit appended below; all conflicts listed and resolved by user decisions 1–9.
- [x] 1.1 `pyproject.toml`, `.dockerignore`: Python >=3.12, pyright strict, ruff, pytest.
      Tools skip `reference/`; pyright skips `dockerfiles/blender/init_blender.py`.
      Accept: `ruff check . && pyright` exit 0.
- [x] 1.2 `scripts/merge_config.py` with `--shared`, `--profile`, `--out`, `--assets`,
      `--require-env`, `-- CMD...`; `tests/test_merge_config.py` (one success, one error).
      Accept: all Python checks pass.
- [x] 1.3 `config/shared/{opencode.json,AGENTS.md,agents/*.md}` from `reference/opencode/`.
      Keep prompts, models and modes. Move agent permissions into JSON (deny only;
      STOP if `allow` or `ask` is needed). `model` = `{env:OPENCODE_MODEL}`, Ollama with
      `settings.baseURL` = `{env:OLLAMA_BASE_URL}` and `settings.apiKey` from reference,
      `providers.opencode-go`, `default_agent` kept, `small_model` moved to `agents.title.model`,
      deny `shell` `git push *` and `read` `*.env`. Legacy `temperature` removed.
      Accept: no agent frontmatter has `permission`, `permissions` or `tools`.
- [x] 1.4 `config/{blender,dotnet,monogame,python}/opencode.json`: blender adds
      `mcp.servers.blender-mcp` (`type: local`, command from the reference, no `enabled`);
      others `{}`. Accept: all four merge.
- [x] 1.5 `dockerfiles/blender/{Dockerfile,init_blender.py}`: port. Add Python >=3.12, curl,
      pinned OpenCode `2.6.7` via `https://opencode.ai/v2/install`; pin Blender `4.5.17`,
      `uv` `0.13.15`, `mcp-for-blender` `2.5.2` (dates in 1.0 audit). Use `ARG UID`/`ARG GID`
      everywhere including volume directory ownership. Copy `config/{shared,blender}` under
      `/opt/config/`. ENTRYPOINT: `merge_config.py` with `--shared
      /opt/config/shared/opencode.json --profile /opt/config/blender/opencode.json
      --assets /opt/config/shared` and `--require-env` for `OPENCODE_PASSWORD`,
      `OPENCODE_API_KEY`, `OPENCODE_MODEL`, `OLLAMA_BASE_URL`.
      CMD: `/opt/scripts/entrypoint.sh`. Accept: build passes.
      Result: `hadolint` clean; `docker build -f dockerfiles/blender/Dockerfile .` and
      `docker compose --env-file env.example build` both exit 0 (Blender 4.5.17 SHA256 OK,
      OpenCode 2.6.7, uv 0.13.15, Python 3.12 assertion OK, mcp-for-blender 2.5.2 on 3.12).
- [x] 1.6 `dockerfiles/blender/entrypoint.sh`: port, then export `BLENDER_HOST`/`BLENDER_PORT`;
      remove the default-config copy; delete stale X lock and socket before Xvfb;
      start `opencode serve --hostname 0.0.0.0 --port 4096` with `&`, not `exec`;
      `wait -n` on OpenCode, Blender and Xvfb; any child exit is non-zero.
      Accept: shellcheck clean.
      Result: ShellCheck 0.12.0 clean (`trap - EXIT` callback handlers marked
      `disable=SC2329` for ShellCheck's trap dataflow); `wait -n` maps exit 0 to exit 1.
- [x] 1.7 `compose.yml`, `env.example`, `squid/squid.conf`: services `opencode-blender` and
      `squid`; `init: true`; `${WORKSPACE_DIR}:/workspace`; per-profile data and state volumes
      (plus reference `blender-config`); GPU; `OPENCODE_DISABLE_PROJECT_CONFIG=1`;
      healthcheck `GET /api/info` with user `opencode`; Squid pinned
      `6.6-24.04_edge` tag+digest (digest in audit); Squid allowlist for OpenCode Go and
      `ollama_host`/`ollama_port` before `http_access deny !Safe_ports`;
      `extra_hosts: ["ollama-host:${OLLAMA_IP}"]` on `squid`;
      `NO_PROXY=localhost,127.0.0.1` (never `ollama-host`). `env.example` includes
      `OLLAMA_BASE_URL=http://ollama-host:11434/v1` and `OLLAMA_IP=<OLLAMA_IP>` plus the four
      required env vars and pinned build args. Accept: `config -q` passes; no published ports.
      (Note: for real host runs set `OLLAMA_IP` to a valid IP; `<OLLAMA_IP>` is a placeholder.)
      Result: `docker compose --env-file env.example config -q` exits 0; rendered config has
      no `ports` on either service; OpenCode 2.6.7 Go endpoints (`opencode.ai/inference/...`)
      and `models.opencode.ai` are covered by `opencode.ai` `dstdomain`; `squid -k parse` rc=0.
- [x] 1.8 Blender bring-up. Accept: healthy; `nvidia-smi` works; MCP returns scene info;
      Cycles uses the GPU; Go and Ollama reachable; other hosts blocked even without proxy variables;
      killing Blender exits non-zero; `docker compose stop` logs "Shutdown complete".
      Result: all eight criteria passed on 2026-12-28 (NVIDIA GTX 1050, driver 580.178.04,
      nvidia-container-toolkit 1.20.3, Docker 29.10.2):
      - Isolation note: this host already ran a live reference stack from `/srv/opencode-blender`
        (`container_name: opencode-blender`, `egress-proxy`, network `opencode-internal` on
        `172.30.0.0/24` and `opencode-egress`, used by `telegram-supervisor`). That live stack was
        never stopped or modified. Bring-up used an untracked override `/tmp/opencode/compose.test.yml`
        that changed only `container_name`/`hostname` (`opencode-dockers-test-*`), Squid's IP on
        `172.30.0.0/24` (`172.30.0.20`), and marked the two named networks `external: true`
        (preserving subnet/ownership). Committed `compose.yml` was not altered.
      - healthy: `docker compose ... up -d --wait --wait-timeout 180` rc=0; both `opencode-blender`
        and `squid` reached `(healthy)`; `/api/info` returns 200 with basic auth `opencode` and
        401 without; no published ports (`expose` only). `squid -k parse` rc=0.
      - `nvidia-smi` inside container rc=0 (shows GTX 1050).
      - MCP returns scene info: stdio MCP `get_scene_info` returned `Scene 'Scene' | 1 camera,
        1 light, 1 mesh` (Cube/Light/Camera, `isError: false`). OpenCode `/api/mcp` after session
        init reports `blender-mcp` `status: connected`; `/api/agent` lists `explore`, `reviewer`,
        `tester` alongside built-ins and custom agents.
      - Cycles GPU: `compute_device_type=CUDA`, `NVIDIA GeForce GTX 1050` `type=CUDA` `use=True`;
        real render via MCP `execute_blender_code` (`BLENDER_MCP_SAFE_MODE=1` active) returned
        `RENDER_OK engine=CYCLES cycles_device=GPU`.
      - Go and Ollama reachable: real OpenCode session prompts through Squid returned exact
        replies `GO_OK_123` from `opencode-go/deepseek-v4.1-flash` and `OLLAMA_OK_456` from
        `ollama/qwen3.5:4b`. `https://opencode.ai/docs` 200, `https://models.opencode.ai/...` 200,
        `http://ollama-host:11434/v1/models` 200 via Squid.
      - Other hosts blocked even without proxy variables: Blender container has only
        `172.30.0.0/24 dev eth0` route (no default gateway). With proxy env vars stripped,
        `opencode.ai` (rc 6), `example.com` (rc 6), `1.1.1.1` (rc 7), `192.168.20.10:11434` (rc 7)
        and `ollama-host` (rc 6) all failed. Via Squid, `example.com` and `github.com` CONNECT
        get 403 and `ollama-host:80` gets 403 (only 11434 allowed).
      - Killing Blender (`kill -9` Blender PID) with container `restart` temporarily set to `no`
        produced container exit code **137** (`RestartCount=0`) and logged `Shutdown complete`.
      - `docker compose stop` (SIGTERM path after fresh healthy `up`) logged
        `[Sandbox] Shutdown complete.` and containers exited cleanly (143).
      - Non-fatal known reference behavior (ported unchanged per audit): `init_blender.py`'s
        `configure_mcp()` logs a `RuntimeError` at its `loaded_state`/`addon_preferences` check
        after `addon_utils.enable(..., default_set=False, persistent=False)`, yet the add-on's
        server is serving on 9876, MCP tool calls succeed, and OpenCode connects. `squid -k parse`
        also logs non-fatal warnings inherited from reference (`cache_dir null /tmp` ignored by
        this Squid build, `via off` warning); both are audit `keep` items.
      - Test containers and test-created volumes (`opencode-dockers_blender-*`) removed after
        passing; live `/srv/opencode-blender` containers/networks/volumes remained healthy and
        untouched. User `.env` retained on disk (excluded via `.git/info/exclude` and `.dockerignore`).
      - Verification tool paths used here: `/tmp/opencode/tools/{shellcheck,hadolint}`
        (`shellcheck` v0.12.0, 2026-12-03; `hadolint` v2.16.1, 2026-12-07 — both before
        2026-12-14) and `.venv/bin` on `PATH` (`.venv/bin` script shebangs repaired from
        stale `/workspace/opencode-dockers` prefix to `/srv/openbox/workspace/opencode-dockers`).

## Phase 2 [agent: build | DeepSeek V4.1 Flash]
- [x] 2.1 `tests/test_merge_config.py`: deep merge, array replace, rule order, deny override,
      agent non-deny, unknown and duplicate keys, missing env, no partial write, CMD not run on
      failure, asset replacement, agent frontmatter, all four profiles. Accept: `pytest -q` passes.
      Result: expanded to 29 tests covering all listed cases; `pytest -q` passes, plus `ruff`,
      `ruff format --check`, and `pyright` clean.
- [x] 2.2 `dockerfiles/dotnet/Dockerfile`, service `opencode-dotnet` in `compose.yml`: port;
      same ENTRYPOINT (Python >=3.12 for `merge_config.py`); OpenCode `2.6.7` via
      `https://opencode.ai/v2/install`; `ARG UID`/`ARG GID` everywhere;
      `extra_hosts: ["ollama-host:${OLLAMA_IP}"]` on non-Blender services; per-profile volumes;
      `/api/info` healthcheck for `--wait`.
      CMD `opencode serve --hostname 0.0.0.0 --port 4096`.
      Accept: healthy; `dotnet new console && dotnet build` succeeds.
      Result: built (`hadolint` clean, `docker build` and `docker compose build` exit 0); service
      `opencode-dotnet` + `opencode-dotnet-init` healthy/exit 0 under `--wait` with no published
      ports; Python 3.12.3 installed for `merge_config.py`; `dotnet new console && dotnet build`
      succeeded (`Build succeeded`, `10.0.405`). Extra writable tmpfs entries
      `/home/ubuntu/.templateengine` and `/home/ubuntu/.nuget` (nested `dotnet-nuget-packages`
      volume at `~/.nuget/packages` preserved) were added because the read-only rootfs otherwise
      makes `dotnet new` and NuGet fail writing those paths; reference mounts/hardening kept.
- [x] 2.3 `dockerfiles/monogame/Dockerfile`, service `opencode-monogame`: port from
      `opencode-monogame-migrator` (service name and `opencode-monogame-init` renamed from the
      reference's `opencode-dotnet`); OpenCode `2.6.7` via `v2/install`; Python >=3.12 for
      `merge_config.py`; `extra_hosts: ["ollama-host:${OLLAMA_IP}"]` on non-Blender services.
      Accept: healthy; DesktopGL project with a texture and an effect builds.
      User decision 11 (amended accept): MonoGame 3.6 Linux `MGCB` `EffectProcessor` throws
      `NotImplementedException` (effect compilation requires Windows/Wine tools not named in
      plan/reference), so keep MonoGame `3.6` pinned with no new dependencies; accept a DesktopGL
      project with a compiled texture (`TextureProcessor`) and an effect source included in the
      project/output (not compiled by `EffectProcessor`). Result: built (`hadolint` clean, builds
      exit 0; MonoGame 3.6 SDK installed to `/opt/MonoGameSDK`, `mgcb`/`xbuild`/`mono` present);
      service `opencode-monogame` + `opencode-monogame-init` healthy/exit 0 with no published
      ports; GPU config from reference kept; `xbuild` built a DesktopGL project referencing
      `MonoGame.Framework.dll` producing `Content/bin/DesktopGL/Texture.xnb`, `Content/Effect.fx`
      in project/output, and `bin/Debug/Game.exe` (ran and printed `MonoGame DesktopGL build OK`).
      Same extra `.templateengine`/`.nuget` tmpfs entries as dotnet added for read-only rootfs.
- [x] 2.4 `dockerfiles/python/Dockerfile`, service `opencode-python`: port; pin
      `ghcr.io/astral-sh/uv` to `0.13.15` (no `latest`); OpenCode `2.6.7` via `v2/install`;
      working_dir `/workspace`; service name `opencode-python` (from `dev`);
      `extra_hosts: ["ollama-host:${OLLAMA_IP}"]` on non-Blender services.
      Accept: healthy; `ruff`, `pyright`, `pytest` report versions.
      Result: built (`hadolint` clean, builds exit 0); service `opencode-python` healthy under
      `--wait` with no published ports; inside the read-only container `ruff 0.17.7`,
      `pyright 1.1.414`, `pytest 9.2.0` report versions, Python 3.12.3, OpenCode 2.6.7.
      Dev tools installed at build time as pinned versions from `pyproject.toml`; pyright's Node
      runtime pre-populated at `/opt/pyright/nodeenv` (`PYRIGHT_PYTHON_ENV_DIR`) so the read-only
      container needs no runtime download.
- [x] 2.5 `scripts/opencode-docker --name <profile> [project]`: validate both; project is one
      directory name under `WORKSPACE_DIR`; `docker compose up -d --wait opencode-<profile>`, then
      `docker compose exec -w <dir> opencode-<profile> opencode --server http://127.0.0.1:4096 <dir>`,
      `<dir>` = `/workspace[/project]`. Accept: works from any cwd; bad name exits 2.
      Result: `scripts/opencode-docker` implemented host-side Bash (locates repo via script path,
      `--project-directory`, `.env` file, respects `COMPOSE_FILE`; resolves `WORKSPACE_DIR` from
      env or `.env`; rejects missing/unknown `--name`, traversal/missing project with exit 2);
      ShellCheck 0.12.0 clean. Verified all four profiles from cwd `/` attach the TUI to
      `/workspace/demo`; no-project invocation attaches to `/workspace`; bad name exits 2.
- [x] 2.6 End to end, all four: TUI attaches; project `AGENTS.md` loads; three agents listed;
      workspace config and agents cannot `git push`; sessions survive `down && up`.
      User decision 12: keep `OPENCODE_DISABLE_PROJECT_CONFIG=1` (security rule; in OpenCode
      v2.6.7 it also disables workspace `AGENTS.md` discovery, and unsetting it lets workspace
      config/agents load and strip shared denies); verify the bundled repository `AGENTS.md`
      loads. Result: all four profiles (isolated test override in `/tmp/opencode/compose.p2-test.yml`
      to avoid the host's live `/srv/opencode-blender` stack; no live containers touched):
      - TUI attached for blender, dotnet, monogame, python from `/` via `scripts/opencode-docker`
        (exit 0; `/workspace/demo`, prompt, v2.6.7 shown).
      - Session context (`context/raw`) for each includes `/home/ubuntu/.config/opencode/AGENTS.md`
        (sha256 `94f3ffca...` equals `config/shared/AGENTS.md`); workspace `/workspace/demo/AGENTS.md`
        is absent by design (decision 12).
      - Agents list in each has `explore`, `reviewer`, `tester` (plus build/plan/greenfield/
        local-coder/title and built-ins) = 11 agents; workspace `workspace-evil` agent absent.
      - Workspace `opencode.json` and `.opencode/agents/workspace-evil.md` (planted test project)
        are ignored: config docs at `/workspace/demo` exclude them; effective permissions
        (last-match-wins) deny `shell` `git push *` and `read` `*.env` for build/plan/explore/
        reviewer/tester; `edit` denied for plan/explore/reviewer; `shell` denied for explore/reviewer.
      - Sessions created in each profile survived `docker compose down` (no `-v`) then
        `up -d --wait`: all 4 session IDs still returned with matching title/location, all
        per-profile volumes preserved.
      - All four services reached `(healthy)`; init services exited 0; no published ports.
- [x] 2.7 Delete `reference/` after 2.6 passes.
      Result: `reference/` deleted after 2.6 passed; `git status` shows the reference deletions
      unstaged alongside the new Phase 1/2 files.

## Phase 1.0 Audit

Reference paths audited: `reference/opencode/` and `reference/opencode-docker/`
(fixed from `reference/opencode-dockers/` in preconditions per decision 9). Reference trees
were never modified or linted. No `.env` files or literal API keys exist under `reference/`.

Labels: **keep** = preserve option/behavior as in reference; **shared** = move to shared
config/convention across profiles; **conflict** = differs from `AGENTS.md`, `PLAN.md` or V2
schema/merge contract, with the approved resolution stated.

### A. OpenCode keys and permissions (`reference/opencode/`)

`reference/opencode/opencode.json`:

| Reference key / value | Label | V2 equivalent / destination in `config/shared/opencode.json` |
|---|---|---|
| `$schema: "https://opencode.ai/config.json"` | keep | `$schema` (unchanged) |
| `default_agent: "build"` | conflict -> keep | Outside original merge-contract list but valid V2 key. Allowed key added to merge contract per decision 2; `default_agent: "build"` kept. |
| `model: "opencode-go/deepseek-v4.1-flash"` | conflict -> shared | `model: "{env:OPENCODE_MODEL}"` per Plan 1.3 (OpenCode native env substitution). `build` agent model still `opencode-go/deepseek-v4.1-flash`. |
| `small_model: "ollama/qwen3.5:4b"` | conflict -> drop | Deprecated V1 key and outside merge contract. Dropped; `agents.title.model` set to `"ollama/qwen3.5:4b"` (`Config.AgentEncoded.model` verified in V2 schema) per decision 2. |
| `provider` (object) | conflict -> shared | V1 key renamed to V2 `providers`. |
| `provider.ollama.npm: "@ai-sdk/openai-compatible"` | conflict -> shared | V1 `npm` key dropped. V2 Ollama built-in provider needs no `npm`; `package` is the V2 equivalent when an explicit package is needed (default `ollama` provider handles Ollama natively). Verified by `opencode debug config` rc=0. |
| `provider.ollama.name: "Ollama (Local RX 9070 XT)"` | keep -> shared | `providers.ollama.name` unchanged. |
| `provider.ollama.options` | conflict -> shared | V1 `options` renamed to V2 `settings`. |
| `provider.ollama.options.baseURL: "http://shironeko:11434/v1"` | conflict -> shared | `providers.ollama.settings.baseURL: "{env:OLLAMA_BASE_URL}"` per Plan 1.3 and decision 6 (`http://ollama-host:11434/v1` in `env.example`). |
| `provider.ollama.options.apiKey: "ollama"` | keep -> shared | `providers.ollama.settings.apiKey: "ollama"` (non-secret local placeholder, V2 `settings.apiKey`). |
| `provider.ollama.models."qwen2.5-coder:14b"` (`name`, `limit.context: 16384`, `limit.output: 4096`) | keep -> shared | `providers.ollama.models` unchanged. |
| `provider.ollama.models."qwen3.5:9b-q8_0"` (`name`, `limit.context: 16384`, `limit.output: 4096`) | keep -> shared | `providers.ollama.models` unchanged. |
| `provider.ollama.models."qwen3.5:4b"` (`name`, `limit.context: 32768`, `limit.output: 4096`) | keep -> shared | `providers.ollama.models` unchanged. |
| `agent` (object) | conflict -> shared | V1 `agent` renamed to V2 `agents`. |
| `agent.build`: `mode: "primary"`, `model: "opencode-go/deepseek-v4.1-flash"`, `description` | keep -> shared | `agents.build` unchanged (`mode`, `model`, `description`). |
| `agent.plan`: `mode: "primary"`, `model: "opencode-go/kimi-k3.1-pro"`, `description` | keep -> shared | `agents.plan` scalar fields unchanged. |
| `agent.plan.tools.write: false` and `agent.plan.tools.edit: false` | conflict -> shared | V1 `tools` map removed. V2 `edit` permission action covers edit, write and patch: `agents.plan.permissions = [{"action":"edit","resource":"*","effect":"deny"}]` (decision 3). Deny-only, allowed. |
| `agent.greenfield`: `mode: "primary"`, `model: "opencode-go/kimi-k3.2-flash"`, `description` | keep -> shared | `agents.greenfield` unchanged. |
| `agent.local-coder`: `mode: "primary"`, `model: "ollama/qwen2.5-coder:14b"`, `description` | keep -> shared | `agents.local-coder` unchanged. |
| Added `providers.opencode-go: {}` | shared | Per Plan 1.3 ("`opencode-go`"); empty provider override is valid `Config.ProviderEncoded` and verified loaded by `opencode debug config`. Auth via `OPENCODE_API_KEY` / `opencode` integration (V2 native). |
| Added `permissions` deny `shell` `git push *` | shared | `{"action": "shell", "resource": "git push *", "effect": "deny"}` per Plan 1.3. Shared deny placed last by merge contract. |
| Added `permissions` deny `read` `*.env` | shared | `{"action": "read", "resource": "*.env", "effect": "deny"}` per Plan 1.3. Verified appended after base `read *.env ask` so last match denies. |

Agent files (`reference/opencode/agents/*.md`) and `AGENTS.md`:

| File / field | Label | V2 equivalent / destination |
|---|---|---|
| `AGENTS.md` (all sections: engineering principles, security, model escalation, AI attribution, working instructions) | keep | Copied byte-for-byte to `config/shared/AGENTS.md`; `--assets` copies to output dir. |
| `explore.md` frontmatter `description`, `mode: subagent`, `model: ollama/qwen3.5:4b` | keep | Kept in `config/shared/agents/explore.md` frontmatter (verified `model` unchanged). |
| `explore.md` frontmatter `temperature: 0.1` | conflict -> drop | Legacy V1 agent field (V2 docs explicitly forbid top-level `temperature`; `request.body.temperature` not sent by session runner). Removed per decision 3. |
| `explore.md` frontmatter `tools.write/edit/patch: false` | conflict -> shared | Moved to `agents.explore.permissions`: `{action: "edit", resource: "*", effect: "deny"}` (V2 `edit` covers write/edit/patch). |
| `explore.md` frontmatter `tools.bash: false` | conflict -> shared | Moved to `agents.explore.permissions`: `{action: "shell", resource: "*", effect: "deny"}` (V1 `bash` -> V2 `shell`). Verified placed after built-in `shell` `allow` and effective. |
| `explore.md` prompt body | keep | Byte-for-byte unchanged Markdown body; verified via `opencode debug agents` `system`. |
| `reviewer.md` frontmatter `description`, `mode: subagent`, `model: opencode-go/kimi-k3.1-pro` | keep | Kept in `config/shared/agents/reviewer.md` frontmatter. |
| `reviewer.md` frontmatter `temperature: 0.1` | conflict -> drop | Removed per decision 3. |
| `reviewer.md` frontmatter `tools.write/edit/patch: false` | conflict -> shared | `agents.reviewer.permissions`: deny `edit` `*` in shared JSON. |
| `reviewer.md` frontmatter `tools.bash: false` | conflict -> shared | `agents.reviewer.permissions`: deny `shell` `*` in shared JSON. |
| `reviewer.md` prompt body | keep | Byte-for-byte unchanged. |
| `tester.md` frontmatter `description`, `mode: subagent`, `model: ollama/qwen2.5-coder:14b` | keep | Kept in `config/shared/agents/tester.md` frontmatter. |
| `tester.md` frontmatter `temperature: 0.2` | conflict -> drop | Removed per decision 3. |
| `tester.md` prompt body | keep | Byte-for-byte unchanged. |
| Permission `allow` or `ask` needed in agent permissions? | keep (not needed) | All converted permissions are `deny` only; no STOP triggered for non-deny agent rules. |

### B. Blender reference (`reference/opencode-docker/opencode-blender/`)

`Dockerfile`:

| Option / instruction | Label | Disposition for 1.5 (`dockerfiles/blender/Dockerfile`) |
|---|---|---|
| `FROM ubuntu:24.04` | keep | Same base image (Ubuntu 24.04 `python3` is Python 3.12). |
| `ARG UID=1000`, `ARG GID=1000` | conflict -> shared | Use `ARG UID`/`ARG GID` everywhere, including `usermod`/`groupmod` and volume directory ownership (`install -d -o "${UID}" -g "${GID}"`) per decision 8. |
| `ARG OPENCODE_VERSION=latest` | conflict | Pin `2.6.7` (decision 4; released 2026-12-22, explicit user override of 2026-12-14 cutoff). |
| `ARG BLENDER_VERSION=4.5.17` | keep | Pinned `4.5.17`, released **2026-11-24** (`download.blender.org` file date), <= 2026-12-14. |
| `ARG BLENDER_SHA256` (required check) | keep | Keep mandatory non-empty check (`test -n`) and `sha256sum -c -`. Default `ARG BLENDER_SHA256` set to the verified official `b7d09d1aa7c346fed1e56390e815dbf1589d47324734fbad9e2007fe75ca0b8d` so `AGENTS.md`'s literal `docker build -f dockerfiles/blender/Dockerfile .` passes without extra args while explicit empty `--build-arg BLENDER_SHA256=` still fails. |
| `ARG BLENDER_MCP_VERSION=latest` (and `if latest` branch) | conflict | Pin `mcp-for-blender` `2.5.2` (PyPI upload **2026-12-08** <= 2026-12-14). Remove unpinned `latest` branch. |
| `ARG UV_VERSION=latest` (unused by installer) | conflict | Pin `UV_VERSION` `0.13.15` (PyPI upload **2026-12-12** <= 2026-12-14) and actually use it in the uv install URL/version. |
| `ENV DEBIAN_FRONTEND=noninteractive` | keep | Keep. |
| `ENV HOME=/home/ubuntu`, `ENV PATH="/home/ubuntu/.opencode/bin:..."` | keep | Keep home path and OpenCode bin dir on `PATH`; ensure `mcp-for-blender` tool bin and uv python bin are resolvable. |
| `ENV UV_TOOL_DIR`, `UV_TOOL_BIN_DIR`, `UV_PYTHON_INSTALL_DIR`, `UV_CACHE_DIR` (`/opt/uv/...`, bin `/usr/local/bin`) | conflict -> keep | Keep under `/opt/uv` with tools baked at build time. Compose overrides that point `UV_TOOL_DIR` at `/tmp` must not drop installed tools (see compose `UV_TOOL_DIR` below). |
| `ENV PYTHONDONTWRITEBYTECODE=1`, `ENV PYTHONUNBUFFERED=1` | keep | Keep. |
| `ENV BLENDER_USER_CONFIG=/home/ubuntu/.config/blender` | keep | Keep (matches reference `blender-config` volume). |
| `ENV DISPLAY=:99` | keep | Keep. |
| apt packages `ca-certificates`, `curl`, `wget`, `gnupg`, `xz-utils`, `tar`, `gzip`, `git`, `which`, `passwd`, `procps`, `iproute2`, `iputils-ping`, `hostname`, `util-linux`, `build-essential`, `python3`, `python3-pip`, `python3-venv`, `python3-dev`, `libstdc++6`, `zlib1g`, `libx11-6`, `libxext6`, `libxrender1`, `libxfixes3`, `libxcursor1`, `libxi6`, `libxinerama1`, `libxrandr2`, `libxxf86vm1`, `libxcb1`, `libxkbcommon0`, `libsm6`, `libice6`, `libgl1`, `libegl1`, `libglx0`, `libglib2.0-0`, `libdbus-1-3`, `libfontconfig1`, `libfreetype6`, `libxcomposite1`, `libxdamage1`, `libxkbcommon-x11-0`, `xvfb`, `xauth`, `x11-utils` | keep | Keep all listed packages (`curl` and Python 3.12 `python3` already present; satisfies Plan 1.5 "Add Python >=3.12, curl"). `apt-get` cleanup (`rm -rf /var/lib/apt/lists/*`) keep. |
| Prepare dirs `/workspace`, `/opt/blender`, `/opt/scripts`, `/opt/opencode-defaults`, `/opt/uv/{tools,python,cache}`, `/home/ubuntu/.config/opencode`, `~/.local/share/opencode`, `~/.local/state/opencode`, `~/.config/blender` and `chown -R ubuntu:ubuntu` | conflict -> keep | Keep all dirs except `/opt/opencode-defaults` (replaced by `/opt/config/shared` and `/opt/config/blender` per Plan 1.5). Ownership uses `${UID}:${GID}`. |
| OpenCode install `curl -fsSL https://opencode.ai/install \| bash` (unpinned) | conflict | Use `curl -fsSL https://opencode.ai/v2/install \| bash -s -- --version "${OPENCODE_VERSION}" --no-modify-path` with `OPENCODE_VERSION=2.6.7` (decision 4). |
| uv install `curl .../uv/install.sh` (unpinned) with `UV_INSTALL_DIR=/usr/local/bin` | conflict | Pin installer to `UV_VERSION=0.13.15` (e.g. `https://astral.sh/uv/${UV_VERSION}/install.sh`); keep `UV_INSTALL_DIR=/usr/local/bin`. |
| `ENV UV_PYTHON_PREFERENCE=only-managed`, `uv python install 3.11`, `uv python find 3.11` | conflict | Python 3.11 conflicts with Python >=3.12 requirement (Plan 1.5). Use Python `3.12` (managed via uv and/or system `python3`), and ensure `merge_config.py` shebang `python3` resolves to Python >=3.12 (stdlib-only script). |
| Blender download from `https://download.blender.org/release/Blender4.5/blender-${BLENDER_VERSION}-linux-x64.tar.xz`, extract to `/opt/blender` `--strip-components=1`, symlink `/usr/local/bin/blender`, `blender --version` | keep | Keep with pinned version and SHA256 check. |
| `uv tool install --python 3.11 mcp-for-blender==...` and `mcp-for-blender --help` | conflict -> keep | Keep tool install + `--help`, with `--python 3.12` and pinned `mcp-for-blender==${BLENDER_MCP_VERSION}` (`2.5.2`). |
| Addon install block (`BLENDER_SERIES`, `ADDON_DIR`, `mcp-for-blender install-addon`, `BLENDERMCP_ADDONS_DIR`, `test -f blender_mcp.py`, `chmod -R a+rX /opt/blender`) | keep | Keep unchanged behavior. |
| `ENV PATH="/opt/uv/bin:/opt/uv/tools/mcp-for-blender/bin:${PATH}"` | keep | Keep tool venv bin dir on `PATH` (`mcp-for-blender` command in MCP config). |
| Step 9 heredoc `/opt/opencode-defaults/opencode.json` with V1 `mcp."blender-mcp"`, `enabled: true` | conflict | Drop `/opt/opencode-defaults`. Replaced by `config/blender/opencode.json` (`mcp.servers.blender-mcp`, `type: local`, `command: ["mcp-for-blender"]`, `environment` kept, `enabled` dropped per decision 7) merged with shared config. |
| MCP inner fields `type: local`, `command: ["mcp-for-blender"]`, `environment.{BLENDER_HOST,BLENDER_PORT,BLENDER_MCP_SAFE_MODE}` | keep -> shared | Kept in `config/blender/opencode.json` under `mcp.servers.blender-mcp` (Plan 1.4, decision 7). |
| `COPY blender/init_blender.py /opt/scripts/init_blender.py`, `COPY scripts/entrypoint.sh /opt/scripts/entrypoint.sh` | keep | Keep destinations; build context is repo root so sources become `dockerfiles/blender/init_blender.py` and `dockerfiles/blender/entrypoint.sh`. Also copy `scripts/merge_config.py` and `config/{shared,blender}` into image. |
| `chmod 0555 entrypoint.sh`, `0444 init_blender.py`, `chown -R root:root` (`/opt/scripts`, `/opt/blender`, `/opt/uv`) and config `0444` | keep | Keep read-only root ownership for scripts, blender, uv and `/opt/config`; add executable mode on `merge_config.py` if invoked directly. |
| `install -d -o 1000 -g 1000` for `~/.local/share/opencode`, `~/.local/state/opencode`, `~/.config/blender` | conflict | Use `-o "${UID}" -g "${GID}"` (decision 8). |
| `ENV UV_OFFLINE=1` | keep | Keep (enforces AGENTS "No runtime downloads"). |
| `ENV BLENDER_HOST=127.0.0.1`, `BLENDER_PORT=9876`, `BLENDER_MCP_SAFE_MODE=1`, `RESOLUTION=1280x720x24` | keep | Keep. |
| `WORKDIR /workspace`, `USER ubuntu:ubuntu` | keep | Keep non-root `ubuntu` user with UID/GID aligned to `ARG UID`/`ARG GID`. |
| `ENTRYPOINT ["/opt/scripts/entrypoint.sh"]` (no CMD) | conflict | ENTRYPOINT becomes `merge_config.py --shared /opt/config/shared/opencode.json --profile /opt/config/blender/opencode.json --assets /opt/config/shared --require-env OPENCODE_PASSWORD --require-env OPENCODE_API_KEY --require-env OPENCODE_MODEL --require-env OLLAMA_BASE_URL`; CMD `["/opt/scripts/entrypoint.sh"]` (Plan 1.5). |

`docker-compose.yml` (`services.opencode-blender` and `egress-proxy`):

| Compose option | Label | Disposition for `compose.yml` (1.7 / Phase 2) |
|---|---|---|
| top-level `name: opencode-blender` | conflict | Omit fixed top-level project `name` so all profiles can live in one `compose.yml` and `docker compose up ... opencode-<profile>` (Plan 2.5) works uniformly. |
| service name `opencode-blender` | keep | Service name `opencode-blender` (required by Plan 2.5 `up -d --wait opencode-blender`). |
| `build.context: .`, `build.dockerfile: Dockerfile` | conflict | Context stays `.` (repo root, per AGENTS); `dockerfile: dockerfiles/blender/Dockerfile`. |
| build args `UID`, `GID` (`${HOST_UID:-1000}`, `${HOST_GID:-1000}`), `OPENCODE_VERSION`, `BLENDER_VERSION`, `BLENDER_SHA256` (`:?`), `BLENDER_MCP_VERSION` | keep (pinned values) | Keep build args with pinned defaults (`OPENCODE_VERSION: 2.6.7`, `BLENDER_MCP_VERSION: 2.5.2`, `UV_VERSION: 0.13.15` added), no `latest` defaults. |
| `container_name: opencode-blender`, `hostname: opencode-blender` | keep | Keep. |
| `user: "${HOST_UID:-1000}:${HOST_GID:-1000}"` | keep | Keep (must match build `UID`/`GID`; Dockerfile defaults align to 1000). |
| `init: true`, `stdin_open: true`, `tty: true`, `restart: unless-stopped` | keep | Keep (`init: true` also explicit in Plan 1.7). |
| `expose: ["4096"]` and no `ports` | keep | Keep `expose` only; never publish ports (AGENTS and Plan 1.7). |
| `depends_on: egress-proxy: {condition: service_healthy}` | conflict -> keep | Keep `service_healthy` dependency; service renamed `squid` (`depends_on.squid.condition: service_healthy`) per Plan 1.7 / decision 6 service naming. |
| `networks: agent-internal: {}` | keep | Keep blender attached ONLY to internal network (`agent-internal`). |
| env `HOME`, `DISPLAY`, `RESOLUTION` | keep | Keep. |
| env `OPENCODE_CLI_CONFIG_CONTENT: '{"mouse":false}'` | keep | Verified present in V2 v2.6.7 binary; keep. |
| env `OPENCODE_PASSWORD: ${OPENCODE_PASSWORD:?...}` | keep -> shared | Keep and add `OPENCODE_API_KEY`, `OPENCODE_MODEL`, `OLLAMA_BASE_URL` (`:?` required) from `.env` per decision 5. |
| Added env `OPENCODE_DISABLE_PROJECT_CONFIG=1` | shared | Add per AGENTS runtime rules and Plan 1.7. |
| env `HTTP_PROXY`, `HTTPS_PROXY`, `http_proxy`, `https_proxy` = `http://egress-proxy:3128` | conflict -> keep | Keep proxy env vars pointing to Squid service name (`http://squid:3128`). |
| env `NO_PROXY`/`no_proxy: localhost,127.0.0.1,::1` | conflict -> keep | Plan 1.7 specifies `NO_PROXY=localhost,127.0.0.1` (and lowercase `no_proxy`). Drop `::1` to match Plan 1.7 literally; `ollama-host` must never be in `NO_PROXY` (decision 6). |
| env `BLENDER_HOST: 127.0.0.1`, `BLENDER_PORT: "9876"`, `BLENDER_MCP_SAFE_MODE: "1"` | keep | Keep. |
| env `UV_CACHE_DIR: /tmp/uv-cache`, `UV_TOOL_DIR: /tmp/uv-tools`, `UV_TOOL_BIN_DIR: /tmp/uv-bin`, `UV_NO_CACHE: "0"` | conflict | Overriding `UV_TOOL_DIR` to an empty tmpfs hides build-installed tools; conflicts with `UV_OFFLINE=1` and prebuilt MCP. Keep `UV_TOOL_DIR` at `/opt/uv/tools` (image default), `UV_TOOL_BIN_DIR=/usr/local/bin`, set `UV_CACHE_DIR=/home/ubuntu/.cache/uv` (writable cache tmpfs, matching entrypoint), keep `UV_NO_CACHE` unset/`0`. |
| env `NVIDIA_VISIBLE_DEVICES: "all"`, `NVIDIA_DRIVER_CAPABILITIES: "compute,graphics,utility"` | keep | Keep. |
| volume bind `./workspace` -> `/workspace` (`bind.create_host_path: true`) | conflict -> keep | Source from `${WORKSPACE_DIR}` per Plan 1.7 (`${WORKSPACE_DIR}:/workspace`, e.g. `type: bind`, `source: ${WORKSPACE_DIR}`, `target: /workspace`), not hardcoded `./workspace`. |
| volumes `opencode-data` (`~/.local/share/opencode`), `opencode-state` (`~/.local/state/opencode`) | conflict -> shared | Keep mount targets; use per-profile volume names (e.g. `blender-data`/`blender-state` or `opencode-blender-*`) per AGENTS "per profile". |
| volume `blender-config` -> `/home/ubuntu/.config/blender` | keep | Preserved reference mount (AGENTS runtime rules updated to allow reference tool mounts alongside data/state). |
| `read_only: true` | keep | Keep. |
| tmpfs `/tmp:rw,exec,nosuid,size=2g,mode=1777` | keep | Keep. |
| tmpfs `/tmp/.X11-unix:rw,nosuid,nodev,noexec,size=16m,uid=0,gid=0,mode=1777` | keep | Keep (entrypoint also deletes stale `/tmp/.X99-lock` and `X99` socket before Xvfb per Plan 1.6). |
| tmpfs `/run:rw,nosuid,size=64m,mode=755` | keep | Keep. |
| tmpfs `/home/ubuntu/.cache:rw,nosuid,size=512m,uid=${HOST_UID:-1000},gid=${HOST_GID:-1000}` | keep | Keep. |
| tmpfs `/home/ubuntu/.config/opencode:rw,nosuid,size=32m,uid=${HOST_UID:-1000},gid=${HOST_GID:-1000}` | keep | Keep (merge_config writes `opencode.json` and copies `AGENTS.md`/`agents/` here on each start). |
| `shm_size: 2gb` | keep | Keep. |
| `cap_drop: [ALL]` | keep | Keep (no `cap_add` on blender). |
| `security_opt: ["no-new-privileges:true"]` | keep | Keep. |
| `deploy.resources.reservations.devices` (`driver: nvidia`, `device_ids: ["${NVIDIA_GPU_UUID}"]`, `capabilities: [gpu]`) | keep | Keep GPU reservation per reference (GPU tests run on NVIDIA host in 1.8). |
| `healthcheck` `test` socket check X99 + 9876, `interval: 15s`, `timeout: 5s`, `retries: 5`, `start_period: 15s` | conflict -> keep | Plan 1.7 requires healthcheck `GET /api/info` with user `opencode` (basic auth password `opencode:${OPENCODE_PASSWORD}` via Python stdlib so password is not on argv). Keep reference timings and optionally X99/9876 checks; `/api/info` satisfies Plan 1.7. |
| `stop_grace_period: 30s` | keep | Keep (needed for clean TERM -> cleanup -> "Shutdown complete"). |
| `egress-proxy` service (name, `container_name`, `hostname`) | conflict | Plan 1.7 calls for blender and `squid` services and decision 6 names `squid`. Use service name `squid` (`container_name`/`hostname` aligned, or network alias `egress-proxy` if desired). |
| `egress-proxy.image: ubuntu/squid:latest` | conflict | Pin `ubuntu/squid:6.6-24.04_edge@sha256:d9c34c5ab74c6dd41cf1070d9b4221aac072e67e983527ca2d41512958f77506` (tag pushed **2026-11-18**, multi-arch digest; per decision 4). |
| `egress-proxy` `restart: unless-stopped` | keep | Keep; add `init: true` per Plan 1.7. |
| `egress-proxy` networks `agent-internal` with `ipv4_address: 172.30.0.2` and `egress` | keep | Keep static IP on internal net and dual-home on `egress`. |
| `egress-proxy` volume `./squid/squid.conf:/etc/squid/squid.conf:ro,Z` | keep | Keep path (repo root `./squid/squid.conf`). |
| `egress-proxy` `read_only: true`, tmpfs `/var/spool/squid` (`rw,nosuid,nodev,noexec,size=128m,uid=13,gid=13,mode=0750`), `/var/log/squid` (`...size=64m,uid=13,gid=13,mode=0750`), `/run` (`...size=16m`), `cap_drop: [ALL]`, `cap_add: [SETGID, SETUID]`, `security_opt: [no-new-privileges:true]` | keep | Keep all hardening, tmpfs sizes/uid/gid/modes and capabilities. |
| `egress-proxy` healthcheck `["CMD", "/usr/sbin/squid", "-k", "check"]` with `interval: 15s`, `timeout: 5s`, `retries: 5`, `start_period: 15s` | keep | Keep. |
| Added `extra_hosts: ["ollama-host:${OLLAMA_IP}"]` on `squid` | shared | Per decision 6 (and on the three non-Blender services in Phase 2 items 2.2–2.4). |
| network `agent-internal` (`name: opencode-internal`, `internal: true`, `ipam.config` subnet `172.30.0.0/24`) | keep | Keep `internal: true` and subnet (blender has no non-internal NIC, enforcing proxy-only egress). |
| network `egress` (`name: opencode-egress`, `driver: bridge`) | keep | Keep for Squid upstream egress. |
| network `opencode-supervisor` (`external: true`, `name: opencode-supervisor`), only referenced in commented-out lines | conflict | Drop unused external network declaration; an uncreated external network breaks `up`, and nothing attaches to it. |
| top-level volumes `opencode-data`, `opencode-state`, `blender-config` | conflict -> shared | Declare `blender` profile-scoped volumes (`blender-data`, `blender-state` or `opencode-blender-*`) and `blender-config`. |

`env.example` (blender reference):

| Variable | Label | Disposition in root `env.example` (1.7) |
|---|---|---|
| `HOST_UID=1000`, `HOST_GID=1000` | keep -> shared | Keep (`HOST_UID`, `HOST_GID` standard across all services; replaces `PUID`/`PGID` from dotnet/monogame examples). |
| `NVIDIA_GPU_UUID="GPU-EXAMPLE"` | keep | Keep placeholder (real GPU UUID set in `.env` on NVIDIA host). |
| `OPENCODE_VERSION=latest` | conflict | `OPENCODE_VERSION=2.6.7` (decision 4). |
| `BLENDER_VERSION=4.5.17` | keep | Keep. |
| `BLENDER_MCP_VERSION=latest` | conflict | `BLENDER_MCP_VERSION=2.5.2`. |
| Add `UV_VERSION` | shared | `UV_VERSION=0.13.15` if build arg exposed. |
| `OPENCODE_PASSWORD="EXAMPLE"` | keep | Placeholder only in `env.example`; real secret only in `.env`. |
| `BLENDER_SHA256=b7d09d1aa7c346fed1e56390e815dbf1589d47324734fbad9e2007fe75ca0b8d` | keep | Verified official SHA256 for 4.5.17 linux-x64. |
| Add `OPENCODE_API_KEY`, `OPENCODE_MODEL` | shared | Placeholder for API key (`EXAMPLE`); `OPENCODE_MODEL=opencode-go/deepseek-v4.1-flash` (reference default model). |
| Add `OLLAMA_BASE_URL`, `OLLAMA_IP` | shared | Exact values from decision 6: `OLLAMA_BASE_URL=http://ollama-host:11434/v1`, `OLLAMA_IP=<OLLAMA_IP>`. |
| Add `WORKSPACE_DIR` | shared | `WORKSPACE_DIR=./workspace` for `${WORKSPACE_DIR}:/workspace` mount (and Phase 2 project lookup root in `opencode-docker`). |

`scripts/entrypoint.sh` (blender reference):

| Behavior / line group | Label | Disposition for 1.6 |
|---|---|---|
| `#!/usr/bin/env bash`, `set -Eeuo pipefail` | keep | Keep. |
| `export DISPLAY="${DISPLAY:-:99}"`, `export HOME="${HOME:-/home/ubuntu}"`, `BLENDER_PORT`/`BLENDER_HOST`/`RESOLUTION` defaults | keep | Keep and explicitly `export BLENDER_HOST`/`BLENDER_PORT` per Plan 1.6 (needed for Blender/MCP child env). |
| `export UV_CACHE_DIR="${HOME}/.cache/uv"` | keep | Keep. |
| PID vars `BLENDER_PID=""`, `XVFB_PID=""`, `OPENCODE_PID=""`, `stop_process` | keep | Keep. |
| `cleanup()` trap: `trap - EXIT`, stop OpenCode then Blender then Xvfb via SIGTERM and `wait ... \|\| true`, echo `"[Sandbox] Shutdown complete."` | keep | Keep (satisfies Plan 1.8 `"Shutdown complete"` log). |
| Traps `trap cleanup EXIT`, `trap 'exit 143' TERM`, `trap 'exit 130' INT` | keep | Keep (preserves non-zero exit on SIGTERM/SIGINT while running cleanup). |
| Startup banner | keep | Keep. |
| `mkdir -p` for config/data/state/cache dirs | keep | Keep. |
| `if [[ ! -f .../opencode.json ]]; then cp /opt/opencode-defaults/opencode.json ...; fi` | conflict | Remove default-config copy per Plan 1.6 (`merge_config.py` rebuilds config before CMD). |
| `nvidia-smi` check and diagnostic log lines | keep | Keep (`command -v` guard + `nvidia-smi` non-fatal diagnostic; 1.8 tests real `nvidia-smi`). |
| Xvfb launch (`-screen 0 "${RESOLUTION}" -ac -nolisten tcp -noreset &`), `XVFB_PID=$!`, readiness loop up to 30 tries checking socket and `kill -0`, timeout exit 1 | keep | Keep, plus delete stale X lock `/tmp/.X99-lock` and socket `/tmp/.X11-unix/X99` before starting Xvfb per Plan 1.6. |
| Blender launch `blender --factory-startup --python /opt/scripts/init_blender.py > /tmp/blender.log 2>&1 &` | keep | Keep. |
| MCP socket wait loop (60 tries, checks `kill -0` on blender, python socket connect to `BLENDER_HOST:BLENDER_PORT`, timeout prints log and exits 1) | keep | Keep. |
| `exec opencode serve --hostname 0.0.0.0 --port 4096` followed by unreachable `OPENCODE_PID=$!` and single-process `wait` | conflict | Start `opencode serve --hostname 0.0.0.0 --port 4096 &` (no `exec`), set `OPENCODE_PID=$!`; `wait -n` on OpenCode, Blender and Xvfb; any child exit results in non-zero script exit (Plan 1.6); EXIT trap cleans up remaining children. |
| `cd /workspace` | keep | Keep before starting OpenCode. |

`blender/init_blender.py`:

| Item | Label | Disposition for 1.5 |
|---|---|---|
| `import bpy, addon_utils, os, traceback`, `import sys` and `importlib.util` inside `configure_mcp` | keep | Port imports; pyright skips this file per Plan 1.1. |
| `MCP_HOST = "127.0.0.1"`, `MCP_PORT = 9876`, `BLENDER_ADDONS_DIR = f"/opt/blender/{major}.{minor}/scripts/addons"` | keep | Keep. |
| `configure_cuda()` (enable `cycles` addon, `compute_device_type = "CUDA"`, `get_devices()`, `device.use` only for `type == "CUDA"`, no GPU fallback False, `scene.cycles.device = "GPU"` on CYCLES scenes, exception traceback + fallback False) | keep | Port behavior unchanged (supports Cycles GPU and CPU fallback messages). |
| `configure_mcp_addon_paths()` (defined in reference, never called; duplicates `custom_paths` inside `configure_mcp`) | keep | Port reference behavior faithfully (can keep helper or call once — keep logic present, do not break addon path injection). |
| `configure_mcp()` addon path checks, removal of `/uv/tools/blender-mcp/` and `/uv/tools/mcp-for-blender/` from `sys.path` (avoid package name collision), `addon_utils` refresh, `importlib.util.find_spec` origin verification, `addon_utils.enable(..., default_set=False, persistent=False)`, preferences/registration/`sys.modules` checks | keep | Port unchanged. Note reference uses Python `getattr` twice (`ADDON_PROTOCOL_VERSION`, `bpy.types.blendermcp_server`) — Blender runtime API introspection inside the pyright-excluded Blender script; recorded here so it is not an unlisted `getattr` occurrence. |
| `verify_mcp_server()` timer polling `bpy.types.blendermcp_server` `running` and `is_serving()` (returns `1.0` to retry, `None` when serving) | keep | Keep. |
| `initialize()` scheduled via `bpy.app.timers.register(..., first_interval=2.0)` calling `configure_cuda()` and `configure_mcp()` then registering `verify_mcp_server` | keep | Keep. |

`squid/squid.conf`:

| Directive | Label | Disposition for 1.7 (`squid/squid.conf`) |
|---|---|---|
| `http_port 3128` | keep | Keep. |
| `visible_hostname opencode-egress` | keep | Keep. |
| `acl agent_network src 172.30.0.0/24` | keep | Keep. |
| `acl Safe_ports port 80`, `acl Safe_ports port 443`, `acl SSL_ports port 443`, `acl CONNECT method CONNECT` | keep | Keep (do not add 11434 to global `Safe_ports`; Ollama gets its own narrow ACL). |
| `acl allowed_domains dstdomain` `opencode.ai`, `accounts.google.com`, `oauth2.googleapis.com`, `googleapis.com` | keep | Keep domain list (`opencode.ai`, `accounts.google.com`, `oauth2.googleapis.com`, `googleapis.com`). Verified in Squid 6.6 during 1.8: `dstdomain` needs a leading dot (`.opencode.ai`) to match subdomains like `models.opencode.ai` (plain `opencode.ai` matched only the bare host); `.opencode.ai` covers both bare `opencode.ai` and `*.opencode.ai` and was used in `squid/squid.conf`. |
| Added Ollama ACL block immediately before `http_access deny !Safe_ports` | shared | Exact block per decision 6: `acl ollama_host dstdomain ollama-host`, `acl ollama_port port 11434`, `http_access allow ollama_host ollama_port`. (`ollama-host` resolves via `extra_hosts` on squid.) |
| `http_access deny !Safe_ports` | keep | Keep directly after the Ollama allow block. |
| `http_access deny CONNECT !SSL_ports` | keep | Keep. |
| `http_access deny !agent_network` | keep | Keep (restrict proxy use to internal network). Note: Ollama allow rule placed before `deny !agent_network` per decision 6 exact placement — Squid listener is reachable on internal network; only approved agents run there. |
| `http_access allow agent_network allowed_domains` | keep | Keep. |
| `http_access deny all` | keep | Keep. |
| `dns_nameservers 1.1.1.1 8.8.8.8` | conflict (verified OK in 1.8) | Kept per reference; verified in 1.8: Squid resolves `ollama-host` from `/etc/hosts` (`extra_hosts` entry for `ollama-host` -> `OLLAMA_IP`) and reaches Ollama (`/v1/models` 200 and `ollama/qwen3.5:4b` chat `OLLAMA_OK_456`). `ollama-host` is not a public DNS name, so 200 responses prove `/etc/hosts` resolution worked despite `dns_nameservers`. |
| `cache deny all` | keep | Keep. |
| `forwarded_for delete`, `via off` | keep | Keep. |
| `access_log stdio:/var/log/squid/access.log`, `cache_log /var/log/squid/cache.log` | keep | Keep. |
| `cache_dir null /tmp` | keep | Keep. |

### C. Dotnet reference (`reference/opencode-docker/opencode-dotnet/`, Phase 2)

`Dockerfile`:

| Option | Label | Disposition (2.2) |
|---|---|---|
| `FROM mcr.microsoft.com/dotnet/sdk:10.0` | keep | Keep reference base image tag (`10.0`, not `latest`). |
| `ENV DEBIAN_FRONTEND=noninteractive` | keep | Keep. |
| `ARG OPENCODE_VERSION=2.6.7` | keep | Keep `2.6.7` default (decision 4). |
| apt packages `ca-certificates`, `curl`, `git`, `jq` (+ `rm -rf /var/lib/apt/lists/*`) | keep | Keep and add `python3` (Python >=3.12 required to run stdlib `merge_config.py` ENTRYPOINT in Phase 2). |
| `ENV HOME`, `DOTNET_CLI_HOME`, `DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1`, `DOTNET_NOLOGO=1`, `PATH=/home/ubuntu/.opencode/bin:${PATH}` | keep | Keep. |
| `USER ubuntu`, OpenCode install via `https://opencode.ai/v2/install` `bash -s -- --version "${OPENCODE_VERSION}" --no-modify-path` and `opencode --version` | keep | Keep pattern; add `ARG UID`/`ARG GID` handling per decision 8. |
| `WORKDIR /workspace` | keep | Keep. |
| `CMD ["opencode"]` | conflict | Plan 2.2 sets CMD `["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096"]` and ENTRYPOINT `merge_config.py` (copy `merge_config.py` and `/opt/config/{shared,dotnet}` into image). |

`compose.yaml`:

| Option | Label | Disposition (2.2) |
|---|---|---|
| `opencode-init` service (`image: mcr.microsoft.com/dotnet/sdk:10.0`, `container_name: opencode-dotnet-init`, `user: root`, `sh -c mkdir -p ... && chown -R ${HOST_UID:-1000}:${HOST_GID:-1000} ...`, `restart: "no"`) | conflict | Keep purpose (initializing named-volume ownership for non-root UID/GID) with `UID`/`GID` build/ARG convention aligned and service/container named per profile (`opencode-dotnet-init`). Volume mount paths in init match real volume targets (or chown `/data` etc. consistently). Root init runs once with `restart: "no"` before non-root main service. |
| Main service name `opencode-dotnet`, `container_name: opencode-dotnet`, `build`, `init: true`, `stdin_open: true`, `tty: true`, `working_dir: /workspace`, `depends_on` `service_completed_successfully`, `expose: ["4096"]`, `command: [opencode, serve, --hostname, 0.0.0.0, --port, "4096"]`, `restart: unless-stopped` | keep | Keep (`command` becomes CMD in Dockerfile/compose per Plan 2.2). No `ports`. |
| Commented `opencode-supervisor` network lines | conflict | Omit commented/unused external supervisor network (same as blender). |
| Volumes workspace bind `./workspace:/workspace` | shared | Use `${WORKSPACE_DIR}:/workspace` (consistent with blender and `WORKSPACE_DIR` in `opencode-docker`). |
| Volumes `opencode-data` -> `~/.local/share/opencode`, `opencode-state` -> `~/.local/state/opencode` | conflict -> shared | Use per-profile volume names for dotnet (avoid sharing sessions or cross-profile volume collisions in one `compose.yml`). |
| Volumes `dotnet-home` -> `~/.dotnet`, `nuget-packages` -> `~/.nuget/packages` | keep | Keep reference caches (per-profile volume names); noted in AGENTS runtime rules. |
| `read_only: true`, tmpfs (`/tmp:rw,exec,nosuid,size=2g,mode=1777`, `/run:rw,nosuid,size=64m,mode=755`, `/home/ubuntu/.cache` 512m with uid/gid, `/home/ubuntu/.config/opencode` 32m with uid/gid) | keep | Keep. |
| env `HOME`, `DOTNET_CLI_HOME`, `DOTNET_SKIP_FIRST_TIME_EXPERIENCE`, `DOTNET_NOLOGO`, `OPENCODE_PASSWORD` | keep -> shared | Keep plus four required env (`OPENCODE_PASSWORD`, `OPENCODE_API_KEY`, `OPENCODE_MODEL`, `OLLAMA_BASE_URL`) and `OPENCODE_DISABLE_PROJECT_CONFIG=1`. |
| Added `extra_hosts: ["ollama-host:${OLLAMA_IP}"]` on non-Blender services, `/api/info` healthcheck, hardening (`cap_drop`/`no-new-privileges` as consistent with reference) | shared | `extra_hosts` required by decision 6 (three non-Blender services). `/api/info` healthcheck needed for Plan 2.2 "healthy" and Plan 2.5 `--wait`. |

`env.example`:

| Variable | Label | Disposition |
|---|---|---|
| `PUID=1000`, `PGID=1000` | conflict -> shared | Standardize on `HOST_UID`/`HOST_GID` (already used by compose body). |
| `OPENCODE_VERSION=latest` | conflict | `2.6.7`. |
| `OPENCODE_PASSWORD="EXAMPLE"` | keep | Keep placeholder; real value in `.env`. |
| `NVIDIA_GPU_UUID=""` | keep | Keep (unused by dotnet, used by blender/monogame env). |

### D. MonoGame reference (`reference/opencode-docker/opencode-monogame-migrator/`, Phase 2)

`Dockerfile`:

| Option | Label | Disposition (2.3) |
|---|---|---|
| `FROM mcr.microsoft.com/dotnet/sdk:10.0`, `DEBIAN_FRONTEND=noninteractive`, `ARG OPENCODE_VERSION=2.6.7` | keep | Keep (`2.6.7`). |
| `ARG MONOGAME_VERSION=3.6` | keep | Keep `3.6` (long-standing release, >14 days old). |
| apt EULA `debconf-set-selections` and packages `ca-certificates`, `curl`, `git`, `jq`, `mono-complete`, `mono-xbuild`, `ttf-mscorefonts-installer` | keep | Keep all + `python3` (>=3.12 for `merge_config.py`). |
| MonoGame SDK installer download from `https://github.com/MonoGame/MonoGame/releases/download/v${MONOGAME_VERSION}/monogame-sdk.run`, chmod, execute, cleanup | keep | Keep for 2.3 build. |
| `ENV HOME`, `DOTNET_*`, `PATH`, `USER ubuntu`, `v2/install` OpenCode install, `WORKDIR /workspace` | keep | Keep with `ARG UID`/`ARG GID` handling. |
| `CMD ["opencode"]` | conflict | Serve CMD (`opencode serve --hostname 0.0.0.0 --port 4096`) + `merge_config.py` ENTRYPOINT. |

`compose.yaml` and `env.example`:

| Option | Label | Disposition (2.3) |
|---|---|---|
| Service names `opencode-dotnet` and `opencode-dotnet-init`, `container_name` `opencode-dotnet` / `opencode-dotnet-init` inside MonoGame compose | conflict | Rename to `opencode-monogame` and `opencode-monogame-init` (must match Plan 2.3 profile name and avoid colliding with real dotnet service in unified `compose.yml`). |
| `init: true`, `stdin_open`, `tty`, `working_dir: /workspace`, `depends_on` init `service_completed_successfully`, `expose: ["4096"]`, `command` serve 4096, `read_only: true`, tmpfs (4 entries identical to dotnet), `restart: unless-stopped` | keep | Keep (per-profile volumes and `WORKSPACE_DIR` source as for dotnet). |
| env `OPENCODE_PASSWORD` (+ missing other required env), `HOME`, `DOTNET_*` | conflict -> shared | Add `OPENCODE_API_KEY`, `OPENCODE_MODEL`, `OLLAMA_BASE_URL`, `OPENCODE_DISABLE_PROJECT_CONFIG=1`. |
| env `NVIDIA_VISIBLE_DEVICES: all`, `NVIDIA_DRIVER_CAPABILITIES: compute,utility,graphics,video`, `deploy` GPU devices (`driver: nvidia`, `count: all`, `capabilities: [gpu]`) | keep | Keep reference GPU config for monogame. |
| Commented networks block | conflict | Omit commented-out config. |
| Volumes `opencode-data`, `opencode-state`, `dotnet-home`, `nuget-packages` and workspace bind | conflict -> shared | Per-profile volume names; `${WORKSPACE_DIR}` source. |
| Add `extra_hosts: ["ollama-host:${OLLAMA_IP}"]` on non-Blender services and `/api/info` healthcheck | shared | Per decision 6 and healthy accept criterion. |
| `env.example` `PUID`/`PGID`, `OPENCODE_VERSION=latest`, `NVIDIA_GPU_UUID="GPU-EXAMPLE"`, `OPENCODE_PASSWORD` | conflict -> shared | Standardize `HOST_UID`/`HOST_GID`, `OPENCODE_VERSION=2.6.7`, keep GPU UUID/password placeholders. |

### E. Python reference (`reference/opencode-docker/opencode-python/`, Phase 2)

`Dockerfile`:

| Option | Label | Disposition (2.4) |
|---|---|---|
| `FROM ubuntu:24.04`, `ARG OPENCODE_VERSION=2.6.7` | keep | Keep (`2.6.7`). |
| `ENV DEBIAN_FRONTEND=noninteractive`, `UV_CACHE_DIR=/home/ubuntu/.cache/uv`, `PATH=/home/ubuntu/.local/bin:/home/ubuntu/.opencode/bin:${PATH}`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1` | keep | Keep. |
| `RUN id ubuntu` and apt packages `bash`, `build-essential`, `ca-certificates`, `curl`, `git`, `python3`, `python3-dev`, `python3-venv`, `ripgrep`, `tar` | keep | Keep (`python3` on Ubuntu 24.04 is 3.12, satisfies `merge_config.py` and >=3.12). |
| `COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/` | conflict | Pin `ghcr.io/astral-sh/uv:0.13.15` (same uv pin as blender, released 2026-12-12). |
| Duplicate `USER ubuntu` and duplicate `WORKDIR /workspace` | keep -> dedupe | Keep single `USER ubuntu` and `WORKDIR /workspace` (harmless duplicates removed). |
| OpenCode install via `v2/install` with `--version` / `--no-modify-path` | keep | Keep with `2.6.7`. |
| `CMD ["opencode"]` | conflict | Serve CMD (`opencode serve --hostname 0.0.0.0 --port 4096`) and `merge_config.py` ENTRYPOINT with `/opt/config/{shared,python}` (and Python dev tools `ruff`, `pyright`, `pytest` installed at build time per 2.4 accept). |

`compose.yaml` and `env.example`:

| Option | Label | Disposition (2.4) |
|---|---|---|
| Top-level `name: opencode-development` | conflict | Omit (unified `compose.yml`). |
| Service name `dev`, `container_name: opencode-dev` | conflict | Rename to `opencode-python` (`container_name` aligned). |
| `build.dockerfile: Dockerfile.dev` | conflict | `dockerfiles/python/Dockerfile` with context `.` (repo root). |
| `build.args.OPENCODE_VERSION: "2.6.7"` | keep | Keep `2.6.7` (also `UID`/`GID` build args). |
| `working_dir: /workspace/opencode-telegram-bot` | conflict | `working_dir: /workspace` (project chosen via `opencode-docker`, Plan 2.5). |
| `command` `opencode serve --hostname 0.0.0.0 --port 4096` | keep | Keep as serve CMD. |
| Volumes workspace bind `./workspace` and shared `opencode-data`/`opencode-state` | conflict -> shared | `${WORKSPACE_DIR}:/workspace` and per-profile data/state volume names. |
| tmpfs `/tmp` (2g exec), `/run` (64m), `/home/ubuntu/.config/opencode` (32m uid/gid), `/home/ubuntu/.cache` (512m uid/gid) | keep | Keep. Add `read_only: true` for consistency with reference hardening across other profiles (marked shared hardening, verify uv cache remains on writable tmpfs). |
| env `OPENCODE_PASSWORD`, `UV_CACHE_DIR`, `PYTHONDONTWRITEBYTECODE`, `PYTHONUNBUFFERED` | keep -> shared | Add remaining required env and `OPENCODE_DISABLE_PROJECT_CONFIG=1`. |
| `init: true`, `stdin_open: true`, `tty: true`, `restart: unless-stopped` | keep | Keep. Add `/api/info` healthcheck and `extra_hosts: ["ollama-host:${OLLAMA_IP}"]`. |
| `env.example` `HOST_UID=1000`, `HOST_GID=1000`, `OPENCODE_PASSWORD="EXAMPLE"` | keep | Covered by shared root `env.example` conventions above. |

### F. Cross-tree summary of resolved conflicts (all listed above in detail)

1. Merge-contract allowed keys: `default_agent` added; `small_model` removed (`agents.title.model` set). (Decision 2.)
2. V1 OpenCode keys (`provider`/`npm`/`options`, `agent`, `tools`, MCP direct server keys with `enabled`, frontmatter `tools` and `temperature`): all mapped to V2 equivalents or removed as recorded; zero non-deny agent permissions. (Decisions 3, 7.)
3. Pinning: OpenCode `2.6.7` via `v2/install` everywhere; Blender `4.5.17` (2026-11-24), uv `0.13.15` (2026-12-12), `mcp-for-blender` `2.5.2` (2026-12-08), Squid `6.6-24.04_edge` tag+digest (2026-11-18); all `latest` tags removed including `ghcr.io/astral-sh/uv:latest`. OpenCode 2.6.7 release date (2026-12-22) exception explicitly approved by user. (Decision 4.)
4. Required env: four variables everywhere (`OPENCODE_PASSWORD`, `OPENCODE_API_KEY`, `OPENCODE_MODEL`, `OLLAMA_BASE_URL`), plus `OPENCODE_DISABLE_PROJECT_CONFIG=1`. (Decision 5.)
5. Ollama routing and Squid: `ollama-host` extra_hosts, `NO_PROXY=localhost,127.0.0.1`, narrow Squid Ollama ACL before `deny !Safe_ports`. (Decision 6.)
6. Blender MCP key: `mcp.servers.blender-mcp`, `enabled` dropped. (Decision 7.)
7. UID/GID: `ARG UID`/`ARG GID` everywhere including volume dirs; `HOST_UID`/`HOST_GID` replaces `PUID`/`PGID`. (Decision 8.)
8. Unified compose naming/volumes: per-profile services (`opencode-blender`, `opencode-dotnet`, `opencode-monogame`, `opencode-python`, `squid`), per-profile data/state volumes, `WORKSPACE_DIR` mount, unused `opencode-supervisor` external network omitted. Reference `blender-config` and Phase 2 tool cache mounts preserved per profile and recorded in `AGENTS.md`. (Decisions 6, 8, 9.)
9. Python 3.11 -> Python >=3.12 in Blender; Python >=3.12 ensured in dotnet/monogame images for `merge_config.py`. Compose `UV_TOOL_DIR` tmpfs override rejected so prebuilt MCP tools are not hidden.
