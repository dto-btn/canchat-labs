```shell
docker build \
  -t test \
  -f containers/slim/Dockerfile.dev \
  --build-arg NODE_VERSION="$(cat .nvmrc)" \
  --build-arg PYTHON_VERSION="$(sed -n 's/^requires-python = ">=\([0-9.]*\).*"/\1/p' pyproject.toml)" \
  --build-arg UV_VERSION="$(sed -n 's/^required-version = "==\([^"]*\)"/\1/p' pyproject.toml)" \
  .
```