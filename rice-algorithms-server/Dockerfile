# rice-algorithms-server — Linux 容器部署
# 构建（在本目录）：
#   docker build -t rice-algorithms-server:0.2.0 .
# 运行：
#   docker run --rm -p 18088:18088 rice-algorithms-server:0.2.0
# 覆盖配置：挂载自定义 application.yml，或用 -e 覆盖环境变量
#   docker run --rm -p 18088:18088 -e ALLOW_LOCAL_TASK_STORE=1 \
#     -v ${PWD}/application.yml:/app/application.yml:ro \
#     rice-algorithms-server:0.2.0
#
# 入口：src/main.py（PYTHONPATH=src，与 scripts/run.sh 一致）
# workers 必须为 1

# Production build must pass a complete immutable image reference ending in
# ``@sha256:<64 hex>``. The release build script validates it before Docker runs.
# apt / pip 国内镜像可通过 build-arg 覆盖（阿里云通常比清华更稳）
ARG BASE_IMAGE=scratch
ARG APT_MIRROR=mirrors.aliyun.com
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
ARG PIP_TRUSTED_HOST=mirrors.aliyun.com
FROM ${BASE_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=src \
    ALLOW_LOCAL_TASK_STORE=0 \
    RICE_ALGORITHMS_HOST=0.0.0.0 \
    RICE_ALGORITHMS_PORT=18088

WORKDIR /app

# 大陆构建加速：Debian + PyPI 镜像（可按需改 APT_MIRROR / PIP_INDEX_URL）
ARG APT_MIRROR
RUN set -eux; \
    if [ -f /etc/apt/sources.list.d/debian.sources ]; then \
      sed -i "s|deb.debian.org/debian|${APT_MIRROR}/debian|g; s|security.debian.org/debian-security|${APT_MIRROR}/debian-security|g" \
        /etc/apt/sources.list.d/debian.sources; \
    fi; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      ca-certificates \
      libexpat1 \
      libgomp1 \
      libglib2.0-0 \
      libgl1 \
      libgdal32 \
      gdal-bin \
      libgeos-c1v5 \
      libproj25 \
      curl; \
    groupadd --system --gid 10001 smart-rice; \
    useradd --system --uid 10001 --gid smart-rice --home-dir /app smart-rice; \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

ARG PIP_INDEX_URL
ARG PIP_TRUSTED_HOST
RUN pip install -U pip \
      -i "${PIP_INDEX_URL}" \
      --trusted-host "${PIP_TRUSTED_HOST}" \
 && pip install -r requirements.txt \
      -i "${PIP_INDEX_URL}" \
      --trusted-host "${PIP_TRUSTED_HOST}"

COPY application.yml ./
COPY config/ config/
COPY src/ src/
COPY sql/ sql/

ARG SMART_RICE_SOURCE_COMMIT
ENV SMART_RICE_SOURCE_COMMIT=${SMART_RICE_SOURCE_COMMIT} \
    SMART_RICE_SOURCE_DIRTY=false
LABEL org.opencontainers.image.revision=${SMART_RICE_SOURCE_COMMIT}
RUN mkdir -p /app/runtime && chown -R 10001:10001 /app/runtime
USER 10001:10001

EXPOSE 18088

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
  CMD curl -fsS "http://127.0.0.1:${RICE_ALGORITHMS_PORT}/system/ready" || exit 1

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "18088", "--workers", "1"]
