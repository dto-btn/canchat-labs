#!/usr/bin/env python3

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

ROOT = Path("/app")
OUTPUT = ROOT / "wasm"
METADATA = ROOT / "wasm-metadata"

UPSTREAM_VERIFIER = (
    ROOT / "openwebui/scripts/encryption/artifact.mjs"
)

OUTPUT.mkdir(parents=True, exist_ok=True)
METADATA.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def run(*args):
    return subprocess.check_output(
        args,
        cwd=ROOT,
        text=True,
    )


def download(url):
    with urlopen(url, timeout=30) as response:
        return response.read().decode("utf-8")


# ------------------------------------------------------------------
# Resolve centrally managed Cargo dependencies
# ------------------------------------------------------------------

metadata = json.loads(
    run(
        "cargo", "metadata",
        "--locked",
        "--format-version", "1",
    )
)

tree = run(
    "cargo", "tree",
    "--locked",
    "--target", "wasm32-unknown-unknown",
    "--edges", "normal,build",
    "--prefix", "none",
    "--format", "{p}",
)

used = {
    tuple(line.split()[:2])
    for line in tree.splitlines()
    if line.strip()
}

packages = [
    package
    for package in metadata["packages"]
    if (package["name"], "v" + package["version"]) in used
]

resolved = {
    (package["name"], "v" + package["version"])
    for package in packages
}

if resolved != used:
    raise RuntimeError("Cargo dependency graph mismatch")

packages.sort(key=lambda p: (p["name"], p["version"]))

# ------------------------------------------------------------------
# Determine actual toolchain versions
# ------------------------------------------------------------------

rust_version = run("rustc", "--version").split()[1]

bindgen_versions = {
    p["version"]
    for p in packages
    if p["name"] == "wasm-bindgen"
}

if len(bindgen_versions) != 1:
    raise RuntimeError("Unable to identify a unique wasm-bindgen version")

bindgen_version = bindgen_versions.pop()

print(f"Rust compiler: {rust_version}")
print(f"wasm-bindgen: {bindgen_version}")
print(f"Resolved dependencies: {len(packages)}")

# ------------------------------------------------------------------
# Generate third-party license notices
# ------------------------------------------------------------------

approved_licenses = {
    "MIT",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
    "Unicode-3.0",
    "Zlib",
    "CC0-1.0",
    "Unlicense",
    "MPL-2.0",
}

texts = {}

notices = [
    "Third-Party Licenses",
    "====================",
    "",
    "Scope: Canchat encryption WebAssembly artifact.",
    "Dependencies resolved from the centrally managed Cargo.lock.",
    f"Rust compiler: {rust_version}",
    f"wasm-bindgen: {bindgen_version}",
]

for package in packages:

    # Skip the local encryption crate.
    if package["source"] is None:
        continue

    name = package["name"]
    version = package["version"]
    license_name = package["license"] or ""

    choices = {
        item.strip(" ()")
        for item in license_name.replace("/", " OR ").split(" OR ")
    }

    if not choices.intersection(approved_licenses):
        raise RuntimeError(
            f"Review dependency license: {name} {license_name}"
        )

    directory = Path(package["manifest_path"]).parent

    documents = {
        path.name: path.read_text()
        for path in sorted(directory.iterdir())
        if path.is_file()
        and path.name.upper().startswith(
            ("LICENSE", "COPYING", "NOTICE")
        )
    }

    if package.get("license_file"):
        path = directory / package["license_file"]
        documents[path.name] = path.read_text()

    # Recover missing license notices from authoritative sources.
    if not documents:
        if license_name == "MPL-2.0":
            url = "https://www.mozilla.org/media/MPL/2.0/index.txt"
            expected = "Mozilla Public License Version 2.0"
        else:
            repository = urlparse(package["repository"] or "")

            if (
                repository.netloc != "github.com"
                or license_name not in ("MIT", "Apache-2.0")
            ):
                raise RuntimeError(
                    f"Missing license notice: {name} {version}"
                )

            repo = "/".join(
                repository.path.strip("/").split("/")[:2]
            )

            revision = json.loads(
                (directory / ".cargo_vcs_info.json").read_text()
            )["git"]["sha1"]

            url = (
                f"https://raw.githubusercontent.com/"
                f"{repo}/{revision}/LICENSE"
            )

            expected = (
                "Permission is hereby granted"
                if license_name == "MIT"
                else "Apache License"
            )

        documents[url] = download(url)

        if expected not in documents[url]:
            raise RuntimeError(f"Unexpected license notice: {url}")

    references = []

    for filename, content in documents.items():
        content = content.strip()

        if not content:
            raise RuntimeError(
                f"Empty license notice: {name}/{filename}"
            )

        number = texts.setdefault(content, len(texts) + 1)
        references.append(f"{filename}: [{number}]")

    notices.extend([
        "",
        f"Package: {name}",
        f"Version: {version}",
        f"License: {license_name}",
        f"Source: https://crates.io/api/v1/crates/{name}/{version}/download",
        *references,
    ])

for content, number in texts.items():
    notices.extend([
        "",
        f"License and notice text [{number}]",
        "--------------------------------",
        content,
    ])

(OUTPUT / "THIRD_PARTY_LICENSES.txt").write_text(
    "\n".join(notices) + "\n"
)

# ------------------------------------------------------------------
# Export dependency metadata
# ------------------------------------------------------------------

(METADATA / "metadata.json").write_text(
    json.dumps({"packages": packages}, indent=2) + "\n"
)

# ------------------------------------------------------------------
# Adapt upstream artifact verifier
# ------------------------------------------------------------------

verifier = UPSTREAM_VERIFIER.read_text()

original = "...files(source),"

replacement = """...files(source).filter((p) => ![
        'crypto/encryption/Cargo.toml',
        'crypto/encryption/Cargo.lock',
        'crypto/encryption/rust-toolchain.toml'
    ].includes(p)),
    'Cargo.toml',
    'Cargo.lock',
    'rust-toolchain.toml',"""

if verifier.count(original) != 1:
    raise RuntimeError(
        "Upstream artifact verifier has changed. Review required."
    )

verifier = verifier.replace(original, replacement)

# Replace hardcoded upstream toolchain versions.

for field, version in (
    ("toolchain", rust_version),
    ("wasmBindgen", bindgen_version),
):
    verifier, count = re.subn(
        rf"(?m)^([ \t]*){field}: '[^']*',$",
        lambda match: (
            f"{match[1]}{field}: {json.dumps(version)},"
        ),
        verifier,
    )

    if count != 1:
        raise RuntimeError(
            f"Unable to update verifier field: {field}"
        )

(METADATA / "artifact.mjs").write_text(verifier)

print("WASM license notices generated")
print("Cargo dependency metadata generated")
print("Centralized artifact verifier generated")