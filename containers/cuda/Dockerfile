# syntax=docker/dockerfile:1

ARG NODE_VERSION
ARG PYTHON_VERSION
ARG UV_VERSION
ARG RUST_VERSION
ARG BUILD_HASH=dev-build
ARG BUILD_CHANNEL=main
ARG EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
ARG AUXILIARY_EMBEDDING_MODEL=TaylorAI/bge-micro-v2

# ------------------------------------------------------------------
# WebAssembly encryption builder
# ------------------------------------------------------------------
FROM --platform=$BUILDPLATFORM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/rust:${RUST_VERSION}-dev AS wasm-builder
ARG RUST_VERSION

# This intermediate build stage is not shipped as a runtime image.
# hadolint ignore=DL3002,DL3066
USER root
WORKDIR /app

# Use current packages from the configured Chainguard APK repository.
# hadolint ignore=DL3018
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
    --target wasm32-unknown-unknown && \
    rustup default "${RUST_VERSION}"
COPY openwebui/crypto/encryption/src/ \
    ./openwebui/crypto/encryption/src/

# Verify compiler and WASM target
RUN rustc --version && \
    cargo --version && \
    rustdoc --version && \
    rustup target list --installed && \
    rustc_version="$(rustc --version)" && \
    rustc_version="${rustc_version#rustc }" && \
    test "${rustc_version%% *}" = "$RUST_VERSION" && \
    rustdoc_version="$(rustdoc --version)" && \
    rustdoc_version="${rustdoc_version#rustdoc }" && \
    test "${rustdoc_version%% *}" = "$RUST_VERSION" && \
    target_libdir="$(rustc --print target-libdir --target wasm32-unknown-unknown)" && \
    test -d "$target_libdir"

# Install matching wasm-bindgen CLI
RUN cargo install wasm-bindgen-cli \
    --version "$(sed -n 's/^wasm-bindgen = "=\([^"]*\)"/\1/p' Cargo.toml)" \
    --locked \
    --root /usr/local

# Test Rust dependencies, compile WASM, and generate browser artifacts
RUN cargo test --locked && \
    cargo build --locked \
    --release \
    --target wasm32-unknown-unknown && \
    /usr/local/bin/wasm-bindgen \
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

# This intermediate build stage is not shipped as a runtime image.
# hadolint ignore=DL3002,DL3066
USER root
WORKDIR /app

# Use current packages from the configured Chainguard APK repository.
# hadolint ignore=DL3018
RUN apk add --no-cache git
ENV ONNXRUNTIME_NODE_INSTALL_CUDA=skip \
    CYPRESS_INSTALL_BINARY=0 \
    NODE_OPTIONS=--max-old-space-size=12288
COPY package.json package-lock.json .npmrc ./
RUN npm install -g "npm@$(node -p "require('./package.json').engines.npm")"

# hadolint ignore=DL3059
RUN npm --version && npm ci
COPY openwebui/ ./

# Apply centrally managed frontend configuration
COPY vite.config.ts tsconfig.json ./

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
    --metadata /tmp/wasm-metadata.json && \
    npm run crypto:verify
ENV APP_BUILD_HASH=${BUILD_HASH} \
    APP_BUILD_CHANNEL=${BUILD_CHANNEL}

# Full frontend, not slim. Preserve the existing build options.
RUN USE_SLIM=false npm run build -- --sourcemap false --minify false

# ------------------------------------------------------------------
# Dependency management
# ------------------------------------------------------------------
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# ------------------------------------------------------------------
# Python dependency builder
# ------------------------------------------------------------------
FROM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/python:${PYTHON_VERSION}-dev AS python-builder

# This intermediate build stage is not shipped as a runtime image.
# hadolint ignore=DL3002,DL3066
USER root

# Build tools for dependencies that do not have compatible wheels.
# hadolint ignore=DL3018
RUN apk add --no-cache build-base pkgconf
ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /app
COPY pyproject.toml uv.lock ./

# The CUDA extra selects the centrally locked PyTorch CUDA 12.8 wheels and full dependencies.
RUN --mount=from=uv,source=/uv,target=/tmp/uv \
    /tmp/uv sync --project /app \
    --locked \
    --no-dev \
    --no-install-project \
    --extra cuda \
    --python /usr/bin/python \
    --no-cache

# Expose the locked NVIDIA wheel libraries at a Python-version-independent path.
# The symlink remains inside /opt/venv when it is copied into either runtime.
# hadolint ignore=DL3059
RUN /opt/venv/bin/python -c "from pathlib import Path; import sysconfig; root = Path(sysconfig.get_path('purelib')) / 'nvidia'; assert all((root / name / 'lib').is_dir() for name in ('cublas', 'cudnn', 'cuda_runtime', 'cuda_nvrtc', 'nvjitlink')), 'Missing CUDA wheel libraries'; Path('/opt/venv/cuda-libs').symlink_to(root, target_is_directory=True)"

RUN mkdir -p /app/backend/data \
    /app/model-cache/embedding/models \
    /app/model-cache/whisper/models \
    /app/model-cache/tiktoken

# ------------------------------------------------------------------
# Prepare distroless runtime APKs
# ------------------------------------------------------------------
FROM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/python:${PYTHON_VERSION} AS python-base

FROM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/python:${PYTHON_VERSION}-dev AS runtime-packages

# This intermediate build stage is not shipped as a runtime image.
# hadolint ignore=DL3002,DL3066
USER root

# Install into the actual production filesystem, not the development image.
# Preserve the APK database so installed packages remain visible to Trivy.
COPY --from=python-base / /runtime-root

# Use the configured Chainguard repositories and resolve runtime dependencies.
# FFmpeg's unversioned name resolves to an available versioned package.
# hadolint ignore=DL3018
RUN apk add --no-cache --no-scripts --root /runtime-root \
    ffmpeg \
    git \
    libstdc++ \
    libgomp && \
    ldconfig -r /runtime-root

# ------------------------------------------------------------------
# Python runtime
# ------------------------------------------------------------------
FROM python-base AS runtime-base
ARG BUILD_HASH
ARG EMBEDDING_MODEL
ARG AUXILIARY_EMBEDDING_MODEL

# Chainguard's documented distroless APK installation approach.
COPY --from=runtime-packages /runtime-root/ /
ENV ENV=prod \
    PORT=8080 \
    DOCKER=true \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/nonroot \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    USE_CUDA_DOCKER=true \
    USE_CUDA_DOCKER_VER=cu128 \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility \
    USE_OLLAMA_DOCKER=false \
    USE_SLIM_DOCKER=false \
    ENABLE_OLLAMA_API=false \
    VECTOR_DB=pgvector \
    SCARF_NO_ANALYTICS=true \
    DO_NOT_TRACK=true \
    ANONYMIZED_TELEMETRY=false

# CTranslate2 loads CUDA libraries independently of PyTorch.
# Reuse the libraries installed by uv; the GPU host supplies the driver.
ENV LD_LIBRARY_PATH=/opt/venv/cuda-libs/cublas/lib:/opt/venv/cuda-libs/cudnn/lib:/opt/venv/cuda-libs/cuda_runtime/lib:/opt/venv/cuda-libs/cuda_nvrtc/lib:/opt/venv/cuda-libs/nvjitlink/lib:/usr/local/nvidia/lib64:/usr/local/nvidia/lib

# Model configuration
# hadolint ignore=DL3064
ENV RAG_EMBEDDING_MODEL=${EMBEDDING_MODEL} \
    AUXILIARY_EMBEDDING_MODEL=${AUXILIARY_EMBEDDING_MODEL} \
    RAG_RERANKING_MODEL="" \
    WHISPER_MODEL=base \
    TIKTOKEN_ENCODING_NAME=cl100k_base

# Keep preloaded models outside DATA_DIR so a data volume cannot hide them.
# hadolint ignore=DL3064
ENV DATA_DIR=/app/backend/data \
    HF_HOME=/app/model-cache/embedding/models \
    SENTENCE_TRANSFORMERS_HOME=/app/model-cache/embedding/models \
    WHISPER_MODEL_DIR=/app/model-cache/whisper/models \
    TIKTOKEN_CACHE_DIR=/app/model-cache/tiktoken \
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
COPY --chown=nonroot:nonroot --from=python-builder \
    /app/backend/data /app/backend/data
COPY --chown=nonroot:nonroot --from=python-builder \
    /app/model-cache /app/model-cache
COPY --chown=nonroot:nonroot --from=frontend \
    /app/backend/open_webui/static /app/backend/open_webui/static

# Container startup script
COPY monkey-patch/container-startup-script/startup.py /app/backend/startup.py

# hadolint ignore=DL3066
USER nonroot

# Validate native Python libraries and CUDA-enabled PyTorch without a GPU.
# SoundFile Linux wheels normally bundle libsndfile; the import verifies this.
RUN ["/opt/venv/bin/python", "-c", "import torch, torchvision, torchaudio, cv2, onnxruntime, soundfile, av, pyarrow; assert torch.version.cuda == '12.8', f'Expected CUDA 12.8, got {torch.version.cuda}'; print(torch.__version__, torch.version.cuda)"]

# Check CUDA userspace libraries in a fresh process, without relying on PyTorch imports.
# hadolint ignore=DL3059
RUN ["/opt/venv/bin/python", "-c", "import ctypes; ctypes.CDLL('libcudart.so.12'); ctypes.CDLL('libcublas.so.12'); ctypes.CDLL('libcublasLt.so.12'); ctypes.CDLL('libcudnn.so.9'); import ctranslate2; print('CUDA userspace libraries loaded; CTranslate2', ctranslate2.__version__)"]

# Validate the document and audio processing executables as nonroot.
# hadolint ignore=DL3059
RUN ["/opt/venv/bin/python", "-c", "import subprocess; import pypandoc; print(pypandoc.get_pandoc_version()); subprocess.run(['ffmpeg', '-version'], check=True); subprocess.run(['ffprobe', '-version'], check=True); subprocess.run(['git', '--version'], check=True)"]

# Preload the same models on CPU so CI builds do not require an NVIDIA GPU.
# hadolint ignore=DL3059
RUN ["/opt/venv/bin/python", "-c", "import os; from sentence_transformers import SentenceTransformer; SentenceTransformer(os.environ['RAG_EMBEDDING_MODEL'], device='cpu'); SentenceTransformer(os.environ['AUXILIARY_EMBEDDING_MODEL'], device='cpu')"]

# Download Whisper on CPU; the runtime selects the GPU when available.
# hadolint ignore=DL3059
RUN ["/opt/venv/bin/python", "-c", "import os; from faster_whisper import WhisperModel; WhisperModel(os.environ['WHISPER_MODEL'], device='cpu', compute_type='int8', download_root=os.environ['WHISPER_MODEL_DIR'])"]

# hadolint ignore=DL3059
RUN ["/opt/venv/bin/python", "-c", "import os, tiktoken; tiktoken.get_encoding(os.environ['TIKTOKEN_ENCODING_NAME'])"]
EXPOSE 8080
HEALTHCHECK CMD ["/opt/venv/bin/python", "-c", "import os,json,urllib.request,sys; sys.exit(0 if json.load(urllib.request.urlopen('http://localhost:'+os.getenv('PORT','8080')+'/health',timeout=5)).get('status') is True else 1)"]
ENTRYPOINT ["/opt/venv/bin/python"]
CMD ["startup.py"]

# ------------------------------------------------------------------
# Development image
# ------------------------------------------------------------------
FROM artifacts-artefacts.devops.cloud-nuage.canada.ca/docker-chainguard-remote/ssc-spc.gc.ca/python:${PYTHON_VERSION}-dev AS debug
ARG BUILD_HASH
ARG EMBEDDING_MODEL
ARG AUXILIARY_EMBEDDING_MODEL

# Temporarily run as root to install development tools.
# hadolint ignore=DL3066
USER root

# Install equivalent runtime dependencies and development tools.
# hadolint ignore=DL3018
RUN apk add --no-cache \
    bash \
    curl \
    ffmpeg \
    git \
    jq \
    libgomp \
    libstdc++ \
    vim

# Install centrally managed uv version
COPY --from=uv /uv /usr/local/bin/uv

# Reuse the production application, dependencies and preloaded models.
COPY --chown=nonroot:nonroot --from=runtime-base /opt/venv /opt/venv
COPY --chown=nonroot:nonroot --from=runtime-base /app /app

# Include dependency management files for developers
COPY --chown=nonroot:nonroot pyproject.toml uv.lock /app/
ENV ENV=prod \
    PORT=8080 \
    DOCKER=true \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/nonroot \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    USE_CUDA_DOCKER=true \
    USE_CUDA_DOCKER_VER=cu128 \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility \
    USE_OLLAMA_DOCKER=false \
    USE_SLIM_DOCKER=false \
    ENABLE_OLLAMA_API=false \
    VECTOR_DB=pgvector \
    SCARF_NO_ANALYTICS=true \
    DO_NOT_TRACK=true \
    ANONYMIZED_TELEMETRY=false

# CTranslate2 loads CUDA libraries independently of PyTorch.
# Reuse the libraries installed by uv; the GPU host supplies the driver.
ENV LD_LIBRARY_PATH=/opt/venv/cuda-libs/cublas/lib:/opt/venv/cuda-libs/cudnn/lib:/opt/venv/cuda-libs/cuda_runtime/lib:/opt/venv/cuda-libs/cuda_nvrtc/lib:/opt/venv/cuda-libs/nvjitlink/lib:/usr/local/nvidia/lib64:/usr/local/nvidia/lib

# hadolint ignore=DL3064
ENV RAG_EMBEDDING_MODEL=${EMBEDDING_MODEL} \
    AUXILIARY_EMBEDDING_MODEL=${AUXILIARY_EMBEDDING_MODEL} \
    RAG_RERANKING_MODEL="" \
    WHISPER_MODEL=base \
    TIKTOKEN_ENCODING_NAME=cl100k_base

# hadolint ignore=DL3064
ENV DATA_DIR=/app/backend/data \
    HF_HOME=/app/model-cache/embedding/models \
    SENTENCE_TRANSFORMERS_HOME=/app/model-cache/embedding/models \
    WHISPER_MODEL_DIR=/app/model-cache/whisper/models \
    TIKTOKEN_CACHE_DIR=/app/model-cache/tiktoken \
    WEBUI_SECRET_KEY_FILE=/app/backend/data/.webui_secret_key
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy
ENV WEBUI_BUILD_HASH=${BUILD_HASH}
WORKDIR /app/backend

# hadolint ignore=DL3066
USER nonroot

# Validate CUDA userspace libraries in the development runtime as well.
RUN ["/opt/venv/bin/python", "-c", "import ctypes; ctypes.CDLL('libcudart.so.12'); ctypes.CDLL('libcublas.so.12'); ctypes.CDLL('libcublasLt.so.12'); ctypes.CDLL('libcudnn.so.9'); import ctranslate2; print('CUDA userspace libraries loaded; CTranslate2', ctranslate2.__version__)"]

EXPOSE 8080
HEALTHCHECK CMD ["/opt/venv/bin/python", "-c", "import os,json,urllib.request,sys; sys.exit(0 if json.load(urllib.request.urlopen('http://localhost:'+os.getenv('PORT','8080')+'/health',timeout=5)).get('status') is True else 1)"]
ENTRYPOINT ["/opt/venv/bin/python"]
CMD ["startup.py"]

# Standard runtime image (default target)
FROM runtime-base AS runtime
