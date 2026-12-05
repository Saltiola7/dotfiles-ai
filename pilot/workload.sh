#!/usr/bin/env bash
set -euo pipefail
src=$1
out=$2
mkdir -p "$out"
out=$(cd "$out" && pwd)
base=${PILOT_BASETEMP:-"$out/fixture"}
cd "$src"
export UV_PYTHON_DOWNLOADS=never PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy UV_NO_PROGRESS=1 LC_ALL=C.UTF-8
test "$(python -c 'import platform; print(platform.python_version())')" = 3.14.10
test "$(uv --version | cut -d' ' -f2)" = 0.13.13
{ cat /etc/os-release; uname -m; python --version; uv --version; } > "$out/identity.txt"
{ time -p uv sync --python "$(command -v python)" --frozen --group test >"$out/sync.log" 2>&1; } 2>"$out/sync.time"
{ time -p uv run --frozen --no-sync pytest -q --junitxml="$out/junit.xml" --basetemp="$base" \
  tests/test_continuous_validation.py tests/test_continuous_validation_feedback.py \
  tests/test_continuous_validation_dagger.py tests/test_continuous_validation_identity.py \
  tests/test_continuous_validation_activation.py tests/test_dotfiles_validation_adapter.py \
  >"$out/tests.log" 2>&1; } 2>"$out/time.log"
