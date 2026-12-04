#!/usr/bin/env bash

set -eo pipefail

# Move to the repository root
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

# --------------------------------------------------
# Node.js
# --------------------------------------------------

echo "=== Installing Node.js ==="

source "$NVM_DIR/nvm.sh" --no-use

nvm install
nvm alias default "$(cat .nvmrc)"

node --version

# --------------------------------------------------
# npm
# --------------------------------------------------

echo "=== Installing npm ==="

NPM_VERSION=$(node -p 'require("./package.json").engines.npm')

npm install -g "npm@$NPM_VERSION"

npm --version

# --------------------------------------------------
# uv
# --------------------------------------------------

echo "=== Installing uv ==="

UV_VERSION=$(awk -F '"' '
    /^\[tool\.uv\][[:space:]]*$/ { section=1; next }
    /^\[/ { section=0 }
    section && /^[[:space:]]*required-version[[:space:]]*=/ && $2 ~ /^==/ {
        print substr($2,3)
        exit
    }
' pyproject.toml)

if [[ -z "$UV_VERSION" ]]; then
    echo "ERROR: Unable to determine uv version from pyproject.toml"
    exit 1
fi

echo "Required uv version: $UV_VERSION"

curl -LsSf "https://astral.sh/uv/$UV_VERSION/install.sh" \
    | UV_UNMANAGED_INSTALL="$HOME/.local/bin" sh

export PATH="$HOME/.local/bin:$PATH"

uv --version

# --------------------------------------------------
# Python virtual environment
# --------------------------------------------------

echo "=== Creating Python virtual environment ==="

uv venv --allow-existing

echo "=== Devcontainer setup complete ==="