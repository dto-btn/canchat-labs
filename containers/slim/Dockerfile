ARG NODE_VERSION
ARG PYTHON_VERSION
ARG UV_VERSION
ARG RUST_VERSION

ARG BUILD_HASH=dev-build
ARG BUILD_CHANNEL=main

# ------------------------------------------------------------------
# WebAssembly encryption builder
# ------------------------------------------------------------------

FROM --platform=$BUILDPLATFORM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/rust:${RUST_VERSION}-dev AS wasm-builder

ARG RUST_VERSION

USER root

WORKDIR /app

RUN apk add --no-cache rustup python3

ENV RUSTUP_HOME=/opt/rustup \
    CARGO_HOME=/opt/cargo \
    PATH=/opt/cargo/bin:$PATH

# Configure rustup-managed toolchain proxies

RUN mkdir -p "$CARGO_HOME/bin" && \
    ln -s "$(command -v rustup)" "$CARGO_HOME/bin/rustc" && \
    ln -s "$(command -v rustup)" "$CARGO_HOME/bin/cargo" && \
    ln -s "$(command -v rustup)" "$CARGO_HOME/bin/rustdoc"

ENV RUSTC=/opt/cargo/bin/rustc \
    RUSTDOC=/opt/cargo/bin/rustdoc

COPY Cargo.toml Cargo.lock rust-toolchain.toml ./

# Install centrally managed Rust toolchain and WASM target

RUN rustup toolchain install "${RUST_VERSION}" \
    --profile minimal \
    --target wasm32-unknown-unknown

RUN rustup default "${RUST_VERSION}"

COPY openwebui/crypto/encryption/src/ \
    ./openwebui/crypto/encryption/src/

# Verify compiler and WASM target

RUN rustc --version && \
    cargo --version && \
    rustdoc --version && \
    rustup target list --installed

RUN test "$(rustc --version | cut -d ' ' -f 2)" = "$RUST_VERSION" && \
    test "$(rustdoc --version | cut -d ' ' -f 2)" = "$RUST_VERSION"

RUN test -d "$(rustc --print target-libdir --target wasm32-unknown-unknown)"

# Install matching wasm-bindgen CLI

RUN cargo install wasm-bindgen-cli \
    --version "$(sed -n 's/^wasm-bindgen = "=\([^"]*\)"/\1/p' Cargo.toml)" \
    --locked \
    --root /usr/local

# Test centrally managed Rust dependencies

RUN cargo test --locked

# Compile WebAssembly

RUN cargo build --locked \
    --release \
    --target wasm32-unknown-unknown

# Generate browser-compatible WASM artifacts

RUN /usr/local/bin/wasm-bindgen \
    --target web \
    --out-name encryption \
    --out-dir /app/wasm \
    /app/target/wasm32-unknown-unknown/release/encryption.wasm

# Generate WASM artifact metadata and license notices

COPY openwebui/scripts/encryption/artifact.mjs \
    /app/openwebui/scripts/encryption/artifact.mjs

COPY monkey-patch/wasm-artifact/regenerate.py \
    /app/regenerate.py

RUN python3 /app/regenerate.py

# ------------------------------------------------------------------
# Frontend
# ------------------------------------------------------------------

FROM --platform=$BUILDPLATFORM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/node:${NODE_VERSION}-dev AS frontend

ARG BUILD_HASH
ARG BUILD_CHANNEL

USER root

WORKDIR /app

RUN apk add --no-cache git

ENV ONNXRUNTIME_NODE_INSTALL_CUDA=skip \
    CYPRESS_INSTALL_BINARY=0 \
    NODE_OPTIONS=--max-old-space-size=12288

COPY package.json package-lock.json .npmrc ./

RUN npm install -g "npm@$(node -p "require('./package.json').engines.npm")"

RUN npm ci

COPY openwebui/ ./

# Copy centrally managed Rust manifests for artifact verification

COPY Cargo.toml Cargo.lock rust-toolchain.toml ./

# Remove upstream precompiled encryption artifacts

RUN rm -rf /app/src/lib/encryption/vendor

# Copy our independently compiled WASM artifacts

COPY --from=wasm-builder /app/wasm/ \
    /app/src/lib/encryption/vendor/

# Copy regenerated artifact verification script

COPY --from=wasm-builder /app/wasm-metadata/artifact.mjs \
    /app/scripts/encryption/artifact.mjs

COPY --from=wasm-builder /app/wasm-metadata/metadata.json \
    /tmp/wasm-metadata.json

# Generate and verify artifact manifest

RUN CRYPTO_SOURCE_REVISION="${BUILD_HASH}" \
    node scripts/encryption/artifact.mjs \
        --write \
        --metadata /tmp/wasm-metadata.json

RUN npm run crypto:verify

ENV APP_BUILD_HASH=${BUILD_HASH} \
    APP_BUILD_CHANNEL=${BUILD_CHANNEL}

RUN USE_SLIM=true npm run build -- --sourcemap false --minify false

# ------------------------------------------------------------------
# Dependency management
# ------------------------------------------------------------------

FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# ------------------------------------------------------------------
# Python dependency builder
# ------------------------------------------------------------------

FROM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/python:${PYTHON_VERSION}-dev AS python-builder

USER root

ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

COPY pyproject.toml uv.lock ./

RUN --mount=from=uv,source=/uv,target=/tmp/uv \
    /tmp/uv sync --project /app \
    --locked \
    --no-dev \
    --no-install-project \
    --extra slim \
    --python /usr/bin/python \
    --no-cache

RUN mkdir -p /app/backend/data

# ------------------------------------------------------------------
# Python runtime
# ------------------------------------------------------------------

FROM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/python:${PYTHON_VERSION} AS production-runtime

ARG BUILD_HASH

ENV ENV=prod \
    PORT=8080 \
    DOCKER=true \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/nonroot \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    USE_CUDA_DOCKER=false \
    USE_OLLAMA_DOCKER=false \
    USE_SLIM_DOCKER=true \
    ENABLE_OLLAMA_API=false \
    SCARF_NO_ANALYTICS=true \
    DO_NOT_TRACK=true \
    ANONYMIZED_TELEMETRY=false

ENV DATA_DIR=/app/backend/data \
    TIKTOKEN_ENCODING_NAME=cl100k_base \
    TIKTOKEN_CACHE_DIR=/app/backend/data/cache/tiktoken \
    WEBUI_SECRET_KEY_FILE=/app/backend/data/.webui_secret_key

ENV WEBUI_BUILD_HASH=${BUILD_HASH}

WORKDIR /app/backend

# Copy Python dependencies

COPY --from=python-builder /opt/venv /opt/venv

# Copy application

COPY --from=frontend /app/build /app/build
COPY --from=frontend /app/backend /app/backend
COPY --from=frontend /app/CHANGELOG.md /app/CHANGELOG.md
COPY --from=frontend /app/package.json /app/package.json

# Prepare writable directories

COPY --chown=65532:65532 --from=python-builder \
    /app/backend/data /app/backend/data

COPY --chown=65532:65532 --from=frontend \
    /app/backend/open_webui/static /app/backend/open_webui/static

# Container startup script

COPY monkey-patch/container-startup-script/startup.py /app/backend/startup.py

USER 65532:65532

EXPOSE 8080

HEALTHCHECK CMD ["/opt/venv/bin/python", "-c", "import os,json,urllib.request,sys; sys.exit(0 if json.load(urllib.request.urlopen('http://localhost:'+os.getenv('PORT','8080')+'/health',timeout=5)).get('status') is True else 1)"]

ENTRYPOINT ["/opt/venv/bin/python"]

CMD ["startup.py"]



# ------------------------------------------------------------------
# Development image
# ------------------------------------------------------------------

FROM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/python:${PYTHON_VERSION}-dev AS development

ARG BUILD_HASH

USER root

# Development and troubleshooting tools

RUN apk add --no-cache \
    bash \
    git \
    curl \
    jq \
    vim

# Install centrally managed uv version

COPY --from=uv /uv /usr/local/bin/uv

# Reuse the production application and dependencies

COPY --chown=65532:65532 --from=production-runtime /opt/venv /opt/venv
COPY --chown=65532:65532 --from=production-runtime /app /app

# Include dependency management files for developers

COPY --chown=65532:65532 pyproject.toml uv.lock /app/

ENV ENV=prod \
    PORT=8080 \
    DOCKER=true \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/nonroot \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    USE_CUDA_DOCKER=false \
    USE_OLLAMA_DOCKER=false \
    USE_SLIM_DOCKER=true \
    ENABLE_OLLAMA_API=false \
    SCARF_NO_ANALYTICS=true \
    DO_NOT_TRACK=true \
    ANONYMIZED_TELEMETRY=false

ENV DATA_DIR=/app/backend/data \
    TIKTOKEN_ENCODING_NAME=cl100k_base \
    TIKTOKEN_CACHE_DIR=/app/backend/data/cache/tiktoken \
    WEBUI_SECRET_KEY_FILE=/app/backend/data/.webui_secret_key

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy

ENV WEBUI_BUILD_HASH=${BUILD_HASH}

WORKDIR /app/backend

USER 65532:65532

EXPOSE 8080

HEALTHCHECK CMD ["/opt/venv/bin/python", "-c", "import os,json,urllib.request,sys; sys.exit(0 if json.load(urllib.request.urlopen('http://localhost:'+os.getenv('PORT','8080')+'/health',timeout=5)).get('status') is True else 1)"]

ENTRYPOINT ["/opt/venv/bin/python"]

CMD ["startup.py"]

# ------------------------------------------------------------------
# Production image (default target)
# ------------------------------------------------------------------

FROM production-runtime AS production
