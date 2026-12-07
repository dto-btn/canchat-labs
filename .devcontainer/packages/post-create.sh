#!/usr/bin/env bash

set -eo pipefail

# Move to the repository root
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

# --------------------------------------------------
# Node.js
# --------------------------------------------------

echo "=== Installing Node.js ==="

NODE_VERSION=$(jq -er '.engines.node' package.json)

if [[ ! "$NODE_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "ERROR: Node.js must be pinned to an exact version in package.json"
    exit 1
fi

echo "Required Node.js version: $NODE_VERSION"

source "$NVM_DIR/nvm.sh" --no-use

nvm install "$NODE_VERSION"
nvm alias default "$NODE_VERSION"
nvm use "$NODE_VERSION"

test "$(node --version)" = "v$NODE_VERSION"

node --version

# --------------------------------------------------
# npm
# --------------------------------------------------

echo "=== Installing npm ==="

NPM_VERSION=$(jq -er '.engines.npm' package.json)

if [[ ! "$NPM_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "ERROR: npm must be pinned to an exact version in package.json"
    exit 1
fi

echo "Required npm version: $NPM_VERSION"

npm install --global --ignore-scripts "npm@$NPM_VERSION"

test "$(npm --version)" = "$NPM_VERSION"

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

test "$(uv --version | awk '{print $2}')" = "$UV_VERSION"

uv --version

# --------------------------------------------------
# Python virtual environment
# --------------------------------------------------

echo "=== Creating Python virtual environment ==="

uv venv --allow-existing

echo "=== Devcontainer setup complete ==="

# --------------------------------------------------
# Prettier
# --------------------------------------------------

echo "=== Installing Prettier ==="

PRETTIER_VERSION=$(node -p 'require("./package.json").devDependencies.prettier')

npm install -g "prettier@$PRETTIER_VERSION"

prettier --version