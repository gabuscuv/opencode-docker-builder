# Plan

## Preconditions

- `reference/opencode-dockers/{opencode-blender,opencode-dotnet,opencode-monogame-migrator,opencode-python}/`
- `reference/opencode/{AGENTS.md,opencode.json,agents/{explore,reviewer,tester}.md}`
- No real `.env` files or literal API keys under `reference/`.
- Build host has an NVIDIA GPU and nvidia-container-toolkit.

## Phase 1 [agent: greenfield | Kimi K3.2 Flash]

- [ ] 1.0 Audit both reference trees. Append to `PLAN.md`: each service option marked
      keep, shared or conflict; each OpenCode key and permission with its V2 equivalent.
      Accept: nothing unlisted. STOP on any conflict.
- [ ] 1.1 `pyproject.toml`, `.dockerignore`: Python >=3.12, pyright strict, ruff, pytest.
      Tools skip `reference/`; pyright skips `dockerfiles/blender/init_blender.py`.
      Accept: `ruff check . && pyright` exit 0.
- [ ] 1.2 `scripts/merge_config.py` with `--shared`, `--profile`, `--out`, `--assets`,
      `--require-env`, `-- CMD...`; `tests/test_merge_config.py` (one success, one error).
      Accept: all Python checks pass.
- [ ] 1.3 `config/shared/{opencode.json,AGENTS.md,agents/*.md}` from `reference/opencode/`.
      Keep prompts, models and modes. Move agent permissions into JSON (deny only;
      STOP if `allow` or `ask` is needed). Add only what is missing: `model` = `{env:OPENCODE_MODEL}`,
      Ollama with `settings.baseURL` = `{env:OLLAMA_BASE_URL}`, `opencode-go`,
      deny `shell` `git push *` and `read` `*.env`. STOP on value conflicts.
      Accept: no agent frontmatter has `permission`, `permissions` or `tools`.
- [ ] 1.4 `config/{blender,dotnet,monogame,python}/opencode.json`: blender adds
      `mcp.servers.blender` (`type: local`, command from the reference); others `{}`.
      Accept: all four merge.
- [ ] 1.5 `dockerfiles/blender/{Dockerfile,init_blender.py}`: port. Add Python >=3.12, curl,
      pinned OpenCode; copy `config/{shared,blender}` under `/opt/config/`.
      ENTRYPOINT: `merge_config.py` with `--assets /opt/config/shared` and `--require-env` for
      `OPENCODE_PASSWORD`, `OPENCODE_API_KEY`, `OPENCODE_MODEL`, `OLLAMA_BASE_URL`.
      CMD: `/opt/scripts/entrypoint.sh`. Accept: build passes.
- [ ] 1.6 `dockerfiles/blender/entrypoint.sh`: port, then export `BLENDER_HOST`/`BLENDER_PORT`;
      remove the default-config copy; delete stale X lock and socket before Xvfb;
      start `opencode serve --hostname 0.0.0.0 --port 4096` with `&`, not `exec`;
      `wait -n` on OpenCode, Blender and Xvfb; any child exit is non-zero.
      Accept: shellcheck clean.
- [ ] 1.7 `compose.yml`, `env.example`, `squid/squid.conf`: blender and squid services; `init: true`;
      `${WORKSPACE_DIR}:/workspace`; data and state volumes; GPU;
      `OPENCODE_DISABLE_PROJECT_CONFIG=1`; healthcheck `GET /api/info` with user `opencode`;
      Squid allowlist for OpenCode Go and Ollama; `NO_PROXY=localhost,127.0.0.1`.
      Accept: `config -q` passes; no published ports.
- [ ] 1.8 Blender bring-up. Accept: healthy; `nvidia-smi` works; MCP returns scene info;
      Cycles uses the GPU; Go and Ollama reachable; other hosts blocked even without proxy variables;
      killing Blender exits non-zero; `docker compose stop` logs "Shutdown complete".

## Phase 2 [agent: build | DeepSeek V4.1 Flash]
- [ ] 2.1 `tests/test_merge_config.py`: deep merge, array replace, rule order, deny override,
      agent non-deny, unknown and duplicate keys, missing env, no partial write, CMD not run on
      failure, asset replacement, agent frontmatter, all four profiles. Accept: `pytest -q` passes.
- [ ] 2.2 `dockerfiles/dotnet/Dockerfile`, service in `compose.yml`: port; same ENTRYPOINT;
      CMD `opencode serve --hostname 0.0.0.0 --port 4096`.
      Accept: healthy; `dotnet new console && dotnet build` succeeds.
- [ ] 2.3 `dockerfiles/monogame/Dockerfile`, service: port from `opencode-monogame-migrator`.
      Accept: healthy; DesktopGL project with a texture and an effect builds.
- [ ] 2.4 `dockerfiles/python/Dockerfile`, service: port.
      Accept: healthy; `ruff`, `pyright`, `pytest` report versions.
- [ ] 2.5 `scripts/opencode-docker --name <profile> [project]`: validate both; project is one
      directory name under `WORKSPACE_DIR`; `docker compose up -d --wait opencode-<profile>`, then
      `docker compose exec -w <dir> opencode-<profile> opencode --server http://127.0.0.1:4096 <dir>`,
      `<dir>` = `/workspace[/project]`. Accept: works from any cwd; bad name exits 2.
- [ ] 2.6 End to end, all four: TUI attaches; project `AGENTS.md` loads; three agents listed;
      workspace config and agents cannot `git push`; sessions survive `down && up`.
- [ ] 2.7 Delete `reference/` after 2.6 passes.