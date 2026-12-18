#!/usr/bin/env bash
# Local Linux release build (mirrors .github/workflows/release.yml build-linux).
# Usage: ./scripts/build_release_linux.sh [version]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VERSION="${1:-0.0.1}"
VERSION="${VERSION#v}"

export PATH="${HOME}/.local/bin:${PATH}"
export APP_VERSION="${VERSION}"

echo "==> Local Linux release build (CI-equivalent)"
echo "    Root:    ${ROOT}"
echo "    Version: ${VERSION}"
echo "    Python:  $(python3 --version 2>&1)"
echo

if ! python3 -m pip --version >/dev/null 2>&1; then
  echo "pip not found for python3. Install with: python3 /tmp/get-pip.py --user" >&2
  exit 1
fi

echo "==> Write version metadata"
python3 scripts/set_version.py "${VERSION}"

echo "==> Install dependencies"
python3 -m pip install --user --upgrade pip
python3 -m pip install --user -r requirements.txt -r requirements-build.txt

echo "==> Build executable (PyInstaller)"
python3 -m PyInstaller packaging/KeyManager-linux.spec --noconfirm --clean

echo "==> Package tarball"
python3 scripts/package_linux.py

PORTABLE="${ROOT}/dist/KeyManager-${VERSION}"
ARCHIVE="${ROOT}/dist/KeyManager-${VERSION}-linux-x64.tar.gz"

if [[ ! -f "${PORTABLE}" ]]; then
  echo "Expected binary missing: ${PORTABLE}" >&2
  exit 1
fi
if [[ ! -f "${ARCHIVE}" ]]; then
  echo "Expected archive missing: ${ARCHIVE}" >&2
  exit 1
fi

chmod +x "${PORTABLE}"

echo
echo "Build complete."
echo "  Binary:  ${PORTABLE}"
echo "  Archive: ${ARCHIVE}"
file "${PORTABLE}" || true
ls -lh "${PORTABLE}" "${ARCHIVE}"
