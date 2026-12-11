# kodekantor/sandbox-node: the image for node.* profiles (ARCHITECTURE §8, ADR-026 (2)).
#
# Runs as uid 10001 with a read-only rootfs and no network; the manager adds every runtime limit.
# The base is pinned by digest (22-trixie-slim: Debian 13, like the Python images). BASE_REPO may name a mirror;
# the digest stays the same.
ARG BASE_REPO=docker.io/library/node
FROM ${BASE_REPO}@sha256:2117f713a417f3aff682ac8f5bc2ebbdf1beed51f36e67ab1e0fd3866b6d2d8f

ENV NPM_CONFIG_UPDATE_NOTIFIER=false \
    NPM_CONFIG_FUND=false \
    NPM_CONFIG_AUDIT=false \
    NPM_CONFIG_OFFLINE=true

# apt and libapt-pkg7.0 are upgraded to the archive's current revision: the base digest carries apt 3.0.3
# (CVE-2026-109518, fixed in 3.0.4). Not pinned (DL3008), as for git: the archive serves only the latest.
# zlib1g likewise: the base carries 1:1.3.dfsg+really1.3.1-1+b1 (CVE-2026-76844, CVE-2026-85091, fixed in +deb13u1).
# libc6/libc-bin, libssl3t64/openssl-provider-legacy and libzstd1 likewise (Trivy, 11 Dec 2026): the base
# carries glibc 2.41-12+deb13u4 and zstd 1.5.7+dfsg-1; fixed in +deb13u6 and +deb13u1.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends apt libapt-pkg7.0 zlib1g \
        libc6 libc-bin libssl3t64 openssl-provider-legacy libzstd1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 sandbox \
    && useradd --uid 10001 --gid 10001 --home-dir /home/sandbox --no-create-home --shell /usr/sbin/nologin sandbox \
    && mkdir -p /workspace /home/sandbox \
    && chown 10001:10001 /home/sandbox \
    && find / -xdev -perm /6000 -type f -exec chmod a-s {} +

USER 10001:10001
WORKDIR /workspace
