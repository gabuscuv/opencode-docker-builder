# syntax=docker/dockerfile:1

# ============================================================
# OpenCode + Blender MCP Sandbox
# Base: Ubuntu 24.04 LTS (system python3 is Python 3.12)
# Architecture: x86_64
# ============================================================

FROM ubuntu:24.04

# ------------------------------------------------------------
# Build arguments
# ------------------------------------------------------------

ARG UID=1000
ARG GID=1000

ARG OPENCODE_VERSION=2.6.7
ARG BLENDER_VERSION=4.5.17
ARG BLENDER_SHA256=b7d09d1aa7c346fed1e56390e815dbf1589d47324734fbad9e2007fe75ca0b8d

ARG BLENDER_MCP_VERSION=2.5.2
ARG UV_VERSION=0.13.15

# ------------------------------------------------------------
# Environment
# ------------------------------------------------------------

ENV DEBIAN_FRONTEND=noninteractive

ENV HOME=/home/ubuntu

ENV PATH="/home/ubuntu/.opencode/bin:/opt/uv/tools/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

ENV UV_TOOL_DIR=/opt/uv/tools
ENV UV_TOOL_BIN_DIR=/usr/local/bin
ENV UV_PYTHON_INSTALL_DIR=/opt/uv/python
ENV UV_CACHE_DIR=/opt/uv/cache

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

ENV BLENDER_USER_CONFIG=/home/ubuntu/.config/blender

ENV DISPLAY=:99

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# ------------------------------------------------------------
# 1. System dependencies
# ------------------------------------------------------------

# hadolint ignore=DL3008
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        wget \
        gnupg \
        xz-utils \
        tar \
        gzip \
        git \
        which \
        passwd \
        procps \
        iproute2 \
        iputils-ping \
        hostname \
        util-linux \
        build-essential \
        python3 \
        python3-pip \
        python3-venv \
        python3-dev \
        libstdc++6 \
        zlib1g \
        libx11-6 \
        libxext6 \
        libxrender1 \
        libxfixes3 \
        libxcursor1 \
        libxi6 \
        libxinerama1 \
        libxrandr2 \
        libxxf86vm1 \
        libxcb1 \
        libxkbcommon0 \
        libsm6 \
        libice6 \
        libgl1 \
        libegl1 \
        libglx0 \
        libglib2.0-0 \
        libdbus-1-3 \
        libfontconfig1 \
        libfreetype6 \
        libxcomposite1 \
        libxdamage1 \
        libxkbcommon-x11-0 \
        xvfb \
        xauth \
        x11-utils \
    && rm -rf /var/lib/apt/lists/*

# ------------------------------------------------------------
# 2. Prepare installation directories and permissions
# ------------------------------------------------------------

RUN groupmod -g "${GID}" ubuntu && \
    usermod -u "${UID}" -g "${GID}" ubuntu && \
    mkdir -p \
        /workspace \
        /opt/blender \
        /opt/scripts \
        /opt/config/shared \
        /opt/config/blender \
        /opt/uv/tools \
        /opt/uv/python \
        /opt/uv/cache \
        /home/ubuntu/.config/opencode \
        /home/ubuntu/.local/share/opencode \
        /home/ubuntu/.local/state/opencode \
        /home/ubuntu/.config/blender \
    && chown -R "${UID}:${GID}" \
        /home/ubuntu \
        /workspace

# ------------------------------------------------------------
# 3. Install OpenCode CLI (pinned)
# ------------------------------------------------------------

USER ubuntu
RUN curl -fsSL https://opencode.ai/v2/install \
        | bash -s -- --version "${OPENCODE_VERSION}" --no-modify-path \
    && opencode --version

USER root

# ------------------------------------------------------------
# 4. Install uv (pinned)
# ------------------------------------------------------------

RUN curl -fsSL "https://astral.sh/uv/${UV_VERSION}/install.sh" \
        -o /tmp/install-uv.sh && \
    UV_INSTALL_DIR=/usr/local/bin INSTALLER_NO_MODIFY_PATH=1 sh /tmp/install-uv.sh && \
    rm -f /tmp/install-uv.sh && \
    uv --version

# ------------------------------------------------------------
# 5. Install managed Python 3.12
# ------------------------------------------------------------

ENV UV_PYTHON_PREFERENCE=only-managed

RUN uv python install 3.12 && \
    uv python find 3.12 && \
    python3 -c 'import sys; assert sys.version_info >= (3, 12), sys.version'

# ------------------------------------------------------------
# 6. Install Blender 4.5 LTS (pinned, SHA256 verified)
# ------------------------------------------------------------

RUN test -n "${BLENDER_SHA256}" || \
        (echo "ERROR: BLENDER_SHA256 is required" && exit 1) && \
    curl -fL \
        "https://download.blender.org/release/Blender4.5/blender-${BLENDER_VERSION}-linux-x64.tar.xz" \
        -o /tmp/blender.tar.xz && \
    echo "${BLENDER_SHA256}  /tmp/blender.tar.xz" | sha256sum -c - && \
    tar -xf /tmp/blender.tar.xz \
        --directory /opt/blender \
        --strip-components=1 && \
    rm -f /tmp/blender.tar.xz && \
    ln -s /opt/blender/blender /usr/local/bin/blender && \
    blender --version

# ------------------------------------------------------------
# 7. Install Blender MCP server (pinned)
# ------------------------------------------------------------

RUN uv tool install --python 3.12 \
        "mcp-for-blender==${BLENDER_MCP_VERSION}" && \
    mcp-for-blender --help

# ------------------------------------------------------------
# 8. Install Blender MCP addon
# ------------------------------------------------------------

RUN set -eux; \
    BLENDER_SERIES="${BLENDER_VERSION%.*}"; \
    ADDON_DIR="/opt/blender/${BLENDER_SERIES}/scripts/addons"; \
    mkdir -p "${ADDON_DIR}"; \
    BLENDERMCP_ADDONS_DIR="${ADDON_DIR}" \
        mcp-for-blender install-addon; \
    test -f "${ADDON_DIR}/blender_mcp.py"; \
    chmod -R a+rX /opt/blender

ENV PATH="/opt/uv/bin:/opt/uv/tools/mcp-for-blender/bin:${PATH}"

# ------------------------------------------------------------
# 9. Copy scripts and OpenCode config fragments
# ------------------------------------------------------------

COPY dockerfiles/blender/init_blender.py /opt/scripts/init_blender.py
COPY dockerfiles/blender/entrypoint.sh /opt/scripts/entrypoint.sh
COPY scripts/merge_config.py /opt/scripts/merge_config.py
COPY config/shared /opt/config/shared
COPY config/blender /opt/config/blender

RUN chmod 0555 /opt/scripts/entrypoint.sh /opt/scripts/merge_config.py && \
    chmod 0444 /opt/scripts/init_blender.py && \
    chown -R root:root \
        /opt/scripts \
        /opt/config \
        /opt/blender \
        /opt/uv && \
    find /opt/config -type d -exec chmod 0555 {} + && \
    find /opt/config -type f -exec chmod 0444 {} + && \
    install -d -o "${UID}" -g "${GID}" \
        /home/ubuntu/.local/share/opencode \
        /home/ubuntu/.local/state/opencode \
        /home/ubuntu/.config/blender

# ------------------------------------------------------------
# 10. Runtime environment
# ------------------------------------------------------------

ENV UV_OFFLINE=1

ENV BLENDER_HOST=127.0.0.1
ENV BLENDER_PORT=9876

ENV BLENDER_MCP_SAFE_MODE=1

ENV RESOLUTION=1280x720x24

WORKDIR /workspace

# ubuntu is mapped to ${UID}:${GID} via usermod/groupmod above.
# hadolint ignore=DL3066
USER ubuntu:ubuntu

ENTRYPOINT ["/opt/scripts/merge_config.py", \
    "--shared", "/opt/config/shared/opencode.json", \
    "--profile", "/opt/config/blender/opencode.json", \
    "--assets", "/opt/config/shared", \
    "--require-env", "OPENCODE_PASSWORD", \
    "--require-env", "OPENCODE_API_KEY", \
    "--require-env", "OPENCODE_MODEL", \
    "--require-env", "OLLAMA_BASE_URL"]

CMD ["/opt/scripts/entrypoint.sh"]
