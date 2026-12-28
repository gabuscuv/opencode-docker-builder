# syntax=docker/dockerfile:1

# ============================================================
# OpenCode + .NET SDK Sandbox
# Base: mcr.microsoft.com/dotnet/sdk:10.0 (Ubuntu 24.04, Python 3.12)
# ============================================================

FROM mcr.microsoft.com/dotnet/sdk:10.0

# ------------------------------------------------------------
# Build arguments
# ------------------------------------------------------------

ARG UID=1000
ARG GID=1000

ARG OPENCODE_VERSION=2.6.7

# ------------------------------------------------------------
# Environment
# ------------------------------------------------------------

ENV DEBIAN_FRONTEND=noninteractive

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# ------------------------------------------------------------
# 1. System dependencies
# ------------------------------------------------------------

# hadolint ignore=DL3008
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        git \
        jq \
        python3 \
    && rm -rf /var/lib/apt/lists/*

# ------------------------------------------------------------
# 2. Align ubuntu user with ARG UID/GID and prepare directories
# ------------------------------------------------------------

RUN groupmod -g "${GID}" ubuntu && \
    usermod -u "${UID}" -g "${GID}" ubuntu && \
    mkdir -p \
        /opt/scripts \
        /opt/config/shared \
        /opt/config/dotnet && \
    chown -R "${UID}:${GID}" /home/ubuntu

# ------------------------------------------------------------
# 3. Runtime environment
# ------------------------------------------------------------

ENV HOME=/home/ubuntu \
    DOTNET_CLI_HOME=/home/ubuntu \
    DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1 \
    DOTNET_NOLOGO=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/home/ubuntu/.opencode/bin:${PATH}

# ------------------------------------------------------------
# 4. Install OpenCode CLI (pinned)
# ------------------------------------------------------------

USER ubuntu

RUN curl -fsSL https://opencode.ai/v2/install | \
        bash -s -- --version "${OPENCODE_VERSION}" --no-modify-path \
    && opencode --version

USER root

# ------------------------------------------------------------
# 5. Copy scripts and OpenCode config fragments
# ------------------------------------------------------------

COPY scripts/merge_config.py /opt/scripts/merge_config.py
COPY config/shared /opt/config/shared
COPY config/dotnet /opt/config/dotnet

RUN chmod 0555 /opt/scripts/merge_config.py && \
    chown -R root:root /opt/scripts /opt/config && \
    find /opt/config -type d -exec chmod 0555 {} + && \
    find /opt/config -type f -exec chmod 0444 {} + && \
    install -d -o "${UID}" -g "${GID}" \
        /home/ubuntu/.local/share/opencode \
        /home/ubuntu/.local/state/opencode \
        /home/ubuntu/.dotnet \
        /home/ubuntu/.nuget/packages && \
    python3 -c 'import sys; assert sys.version_info >= (3, 12), sys.version'

WORKDIR /workspace

# ubuntu is mapped to ${UID}:${GID} via usermod/groupmod above.
# hadolint ignore=DL3066
USER ubuntu:ubuntu

ENTRYPOINT ["/opt/scripts/merge_config.py", \
    "--shared", "/opt/config/shared/opencode.json", \
    "--profile", "/opt/config/dotnet/opencode.json", \
    "--assets", "/opt/config/shared", \
    "--require-env", "OPENCODE_PASSWORD", \
    "--require-env", "OPENCODE_API_KEY", \
    "--require-env", "OPENCODE_MODEL", \
    "--require-env", "OLLAMA_BASE_URL"]

CMD ["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096"]
