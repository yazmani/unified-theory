#!/bin/sh
# bench/visual/setup.sh: what the visual bench needs besides Google Chrome.
#   - Playwright for Python in .venv (it drives the installed Chrome: no browser download)
#   - three.js r187 in .local/visual/vendor, which the 3D tasks import as ./vendor/three.module.js
set -eu
R=$(cd "$(dirname "$0")/../.." && pwd)
V=$R/.local/visual/vendor
[ -x "$R/.venv/bin/python" ] || python3 -m venv "$R/.venv"
if command -v uv >/dev/null; then uv pip install -q --python "$R/.venv/bin/python" playwright
else "$R/.venv/bin/python" -m pip install -q playwright; fi
T=$(mktemp -d)
(cd "$T" && npm pack --silent three@0.187.0 >/dev/null && tar xzf three-0.187.0.tgz)
mkdir -p "$V"
cp "$T/package/build/three.module.js" "$T/package/build/three.core.js" "$V/"
rm -rf "$V/addons"
cp -R "$T/package/examples/jsm" "$V/addons"
rm -rf "$T"
echo "ready: Playwright $("$R/.venv/bin/python" -m playwright --version | awk '{print $2}'), three.js r187 in $V"
