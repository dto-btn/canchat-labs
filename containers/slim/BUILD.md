```shell
docker build \
  -t test \
  -f containers/slim/Dockerfile.dev \
  --build-arg NODE_VERSION="$(cat .nvmrc)" \
  --build-arg PYTHON_VERSION="$(sed -n 's/^requires-python = ">=\([0-9.]*\).*"/\1/p' pyproject.toml)" \
  --build-arg UV_VERSION="$(sed -n 's/^required-version = "==\([^"]*\)"/\1/p' pyproject.toml)" \
  .
```

```shell
docker build \
  -t test \
  -f containers/slim/Dockerfile-chain.dev \
  --build-arg CHAINGUARD_REGISTRY="$CHAINGUARD_REGISTRY" \
  --build-arg NODE_VERSION="$(cat .nvmrc)" \
  --build-arg PYTHON_VERSION="$(sed -n 's/^requires-python = ">=\([0-9.]*\).*"/\1/p' pyproject.toml)" \
  --build-arg UV_VERSION="$(sed -n 's/^required-version = "==\([^"]*\)"/\1/p' pyproject.toml)" \
  --build-arg RUST_VERSION="$(sed -n 's/^channel = "\([^"]*\)"/\1/p' rust-toolchain.toml)" \
  .
```

`export CHAINGUARD_REGISTRY="artifacts-artefacts.devops.cloud-nuage.canada.ca/chainguard"`


  ``` shell
  docker build \
  -t test \
  -f containers/slim/Dockerfile-chain.dev \
  --build-arg RUST_VERSION="$(sed -n 's/^channel = "\([^"]*\)"/\1/p' rust-toolchain.toml)" \
  --build-arg CHAINGUARD_REGISTRY="$CHAINGUARD_REGISTRY" \
  --build-arg NODE_VERSION="$(cat .nvmrc)" \
  --build-arg PYTHON_VERSION="$(sed -n 's/^requires-python = ">=\([0-9.]*\).*"/\1/p' pyproject.toml)" \
  --build-arg UV_VERSION="$(sed -n 's/^required-version = "==\([^"]*\)"/\1/p' pyproject.toml)" \
  .
  ```