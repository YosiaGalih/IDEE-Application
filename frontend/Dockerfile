# kodekantor/web: the SPA built from frontend/, served by nginx-unprivileged (DEPLOYMENT §2, spec WP-1.4a).
# Build context: the repository root (infra/compose.yml). Runs as uid 101 on a read-only rootfs (tmpfs /tmp).
#
# Both bases are pinned by digest: node 22-trixie-slim (the digest of sandbox-images/node) and
# nginx-unprivileged 1.30-alpine. *_REPO may name a mirror; the digests stay the same.
# build_ca (optional BuildKit secret): CA bundle of a TLS-intercepting proxy, never stored in a layer.
ARG NODE_REPO=docker.io/library/node
ARG NGINX_REPO=docker.io/nginxinc/nginx-unprivileged

FROM ${NODE_REPO}@sha256:2117f713a417f3aff682ac8f5bc2ebbdf1beed51f36e67ab1e0fd3866b6d2d8f AS build
ENV NPM_CONFIG_UPDATE_NOTIFIER=false \
    NPM_CONFIG_FUND=false
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
# --ignore-scripts: no dependency runs code at install time (supply chain, SECURITY_MODEL T8).
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -s /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi \
    && npm ci --no-audit --ignore-scripts
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/public ./public
COPY frontend/src ./src
RUN npx vite build

FROM ${NGINX_REPO}@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03
# The base still carries brotli-libs with CVE-2026-111497 and curl with CVE-2026-92392 (Trivy, 31 Oct 2026),
# and libexpat 2.9.0-r0 with CVE-2026-113351, CVE-2026-117610 and CVE-2026-118370 (Trivy, 4 Nov 2026), and zlib
# 1.3.2-r0 with CVE-2026-85091 (Trivy, 6 Nov 2026; nginx links zlib for gzip), and musl 1.2.6-r2 with
# CVE-2026-107891 (Trivy, 7 Nov 2026; every binary links musl), and libxslt 1.1.43-r3 with CVE-2026-87636 and
# CVE-2026-9947 (Trivy, 11 Nov 2026).
# We build this stage ourselves, so we fix them here instead of excepting them: curl is not used (the
# healthcheck runs busybox wget), and brotli-libs (needed by freetype), libexpat, zlib, musl and libxslt move to the
# fixed release.
# Trivy, 11 Dec 2026: the base also carries nginx 1.30.6-r1 (CVE-2026-113425, -121810, -123007, -123633, -118899,
# -123634; fixed in 1.30.7), busybox 1.37.0-r31, OpenSSL 3.5.9-r0 and libxml2 2.13.9-r2. nginx-unprivileged has no
# 1.30.7 image yet, so nginx moves to 1.30.7 from nginx.org's own Alpine repository, the one the base installed it
# from (its signing key is already in /etc/apk/keys). The base's optional nginx modules (geoip, image-filter, njs,
# xslt) pin the old nginx and are not loaded by our config (no load_module), so they are removed first.
USER root
RUN apk del --no-cache curl nginx-module-geoip nginx-module-image-filter nginx-module-njs nginx-module-xslt \
    && apk add --no-cache 'brotli-libs>=1.2.1-r0' 'libexpat>=2.10.0-r0' 'zlib>=1.3.2-r1' \
        'musl>=1.2.6-r3' 'musl-utils>=1.2.6-r3' 'libxslt>=1.1.43-r4' \
        'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32' \
        'libcrypto3>=3.5.9-r2' 'libssl3>=3.5.9-r2' 'libxml2>=2.13.9-r5' \
    && apk add --no-cache --repository https://nginx.org/packages/alpine/v3.24/main 'nginx>=1.30.7' \
    && nginx -v
USER 101:101
COPY frontend/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
USER 101:101
EXPOSE 8080
