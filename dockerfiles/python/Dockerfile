# syntax=docker/dockerfile:1

# ============================================================
# OpenCode + Python Sandbox
# Base: Ubuntu 24.04 LTS (Python 3.12)
# ============================================================

FROM ubuntu:24.04

# ------------------------------------------------------------
# Build arguments
# ------------------------------------------------------------

ARG UID=1000
ARG GID=1000

ARG OPENCODE_VERSION=2.6.7

# ------------------------------------------------------------
# Environment
# ------------------------------------------------------------

ENV DEBIAN_FRONTEND=noninteractive \
    UV_CACHE_DIR=/home/ubuntu/.cache/uv \
    PYRIGHT_PYTHON_ENV_DIR=/opt/pyright/nodeenv \
    PATH=/home/ubuntu/.local/bin:/home/ubuntu/.opencode/bin:${PATH} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# ------------------------------------------------------------
# 1. System dependencies
# ------------------------------------------------------------

# hadolint ignore=DL3008
RUN id ubuntu && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        bash \
        build-essential \
        ca-certificates \
        curl \
        git \
        python3 \
        python3-dev \
        python3-venv \
        ripgrep \
        tar \
    && rm -rf /var/lib/apt/lists/*

# ------------------------------------------------------------
# 2. Install uv (pinned)
# ------------------------------------------------------------

# hadolint ignore=DL3022
COPY --from=ghcr.io/astral-sh/uv:0.13.15 \
    /uv /uvx /usr/local/bin/

# ------------------------------------------------------------
# 3. Align ubuntu user with ARG UID/GID and prepare directories
# ------------------------------------------------------------

RUN groupmod -g "${GID}" ubuntu && \
    usermod -u "${UID}" -g "${GID}" ubuntu && \
    mkdir -p \
        /opt/scripts \
        /opt/config/shared \
        /opt/config/python \
        /opt/pyright && \
    chown -R "${UID}:${GID}" /home/ubuntu /opt/pyright

# ------------------------------------------------------------
# 4. Install OpenCode CLI (pinned) and Python dev tools
# ------------------------------------------------------------

USER ubuntu

RUN curl -fsSL https://opencode.ai/v2/install | \
        bash -s -- --version "${OPENCODE_VERSION}" --no-modify-path \
    && opencode --version

RUN uv tool install ruff==0.17.7 && \
    uv tool install pyright==1.1.414 && \
    uv tool install pytest==9.2.0 && \
    pyright --version && \
    ruff --version && \
    pytest --version

USER root

# ------------------------------------------------------------
# 5. Copy scripts and OpenCode config fragments
# ------------------------------------------------------------

COPY scripts/merge_config.py /opt/scripts/merge_config.py
COPY config/shared /opt/config/shared
COPY config/python /opt/config/python

RUN chmod 0555 /opt/scripts/merge_config.py && \
    chown -R root:root /opt/scripts /opt/config /opt/pyright && \
    chmod -R a+rX /opt/pyright && \
    find /opt/config -type d -exec chmod 0555 {} + && \
    find /opt/config -type f -exec chmod 0444 {} + && \
    install -d -o "${UID}" -g "${GID}" \
        /home/ubuntu/.local/share/opencode \
        /home/ubuntu/.local/state/opencode && \
    python3 -c 'import sys; assert sys.version_info >= (3, 12), sys.version'

WORKDIR /workspace

# ubuntu is mapped to ${UID}:${GID} via usermod/groupmod above.
# hadolint ignore=DL3066
USER ubuntu:ubuntu

ENTRYPOINT ["/opt/scripts/merge_config.py", \
    "--shared", "/opt/config/shared/opencode.json", \
    "--profile", "/opt/config/python/opencode.json", \
    "--assets", "/opt/config/shared", \
    "--require-env", "OPENCODE_PASSWORD", \
    "--require-env", "OPENCODE_API_KEY", \
    "--require-env", "OPENCODE_MODEL", \
    "--require-env", "OLLAMA_BASE_URL"]

CMD ["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096"]
