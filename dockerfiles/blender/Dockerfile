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
ARG BLENDER_45_VERSION=4.5.17
ARG BLENDER_53_VERSION=5.3.1
ARG BLENDER_MCP_VERSION=2.5.2
ARG BLENDER_45_SHA256=b7d09d1aa7c346fed1e56390e815dbf1589d47324734fbad9e2007fe75ca0b8d
ARG BLENDER_53_SHA256=32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe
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
        dotnet-runtime-10.0 \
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
# 6. Install Blender 4.5 LTS and 5.3
# ------------------------------------------------------------

RUN set -eux; \
    test -n "${BLENDER_45_SHA256}" || \
        (echo "ERROR: BLENDER_45_SHA256 is required" && exit 1); \
    test -n "${BLENDER_53_SHA256}" || \
        (echo "ERROR: BLENDER_53_SHA256 is required" && exit 1); \
    \
    install_blender() { \
        version="$1"; \
        series="$2"; \
        checksum="$3"; \
        archive="blender-${version}-linux-x64.tar.xz"; \
        url="https://download.blender.org/release/Blender${series}/${archive}"; \
        destination="/opt/blender/${version}"; \
        \
        mkdir -p "${destination}"; \
        curl -fL "${url}" -o /tmp/blender.tar.xz; \
        echo "${checksum}  /tmp/blender.tar.xz" | sha256sum -c -; \
        tar -xf /tmp/blender.tar.xz \
            --directory "${destination}" \
            --strip-components=1; \
        rm -f /tmp/blender.tar.xz; \
        \
        test -x "${destination}/blender"; \
        "${destination}/blender" --version; \
    }; \
    \
    install_blender \
        "${BLENDER_45_VERSION}" \
        "4.5" \
        "${BLENDER_45_SHA256}"; \
    \
    install_blender \
        "${BLENDER_53_VERSION}" \
        "5.3" \
        "${BLENDER_53_SHA256}"; \
    \
    ln -sfn "/opt/blender/${BLENDER_45_VERSION}/blender" \
        /usr/local/bin/blender-4.5; \
    ln -sfn "/opt/blender/${BLENDER_53_VERSION}/blender" \
        /usr/local/bin/blender-5.3; \
    \
    ln -sfn /usr/local/bin/blender-4.5 /usr/local/bin/blender; \
    \
    blender-4.5 --version; \
    blender-5.3 --version

# ------------------------------------------------------------
# 7. Install Blender MCP server
# ------------------------------------------------------------

RUN set -eux; \
    if [ "${BLENDER_MCP_VERSION}" = "latest" ]; then \
        uv tool install --python 3.11 mcp-for-blender; \
    else \
        uv tool install --python 3.11 \
            "mcp-for-blender==${BLENDER_MCP_VERSION}"; \
    fi; \
    mcp-for-blender --help


# ------------------------------------------------------------
# 8. Install Blender MCP addon for both versions
# ------------------------------------------------------------

RUN set -eux; \
    install_mcp_addon() { \
        version="$1"; \
        series="$2"; \
        addon_dir="/opt/blender/${version}/${series}/scripts/addons"; \
        \
        mkdir -p "${addon_dir}"; \
        BLENDERMCP_ADDONS_DIR="${addon_dir}" \
            mcp-for-blender install-addon; \
        \
        test -f "${addon_dir}/blender_mcp.py"; \
    }; \
    \
    install_mcp_addon "${BLENDER_45_VERSION}" "4.5"; \
    install_mcp_addon "${BLENDER_53_VERSION}" "5.3"; \
    \
    chmod -R a+rX /opt/blender

ENV PATH="/opt/uv/bin:${PATH}"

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
