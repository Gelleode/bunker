#!/usr/bin/env bash
# Python static checks: baseline for the shared runtime tree plus strict checks
# for modules already rewritten/typed. Run from anywhere; tools come from PATH
# (scripts/requirements-static.txt pins versions and typing deps for CI).
# MYPY_PYTHON optionally points mypy at an environment with runtime deps when
# the tools live in a separate virtualenv.
set -euo pipefail
cd "$(dirname "$0")/.."

ruff_bin=${RUFF:-ruff}
mypy_bin=${MYPY:-mypy}
mypy_python=()
if [ -n "${MYPY_PYTHON:-}" ]; then
    mypy_python=(--python-executable "$MYPY_PYTHON")
fi

test_files=()
for dir in scripts android/tools ios/tools web; do
    while IFS= read -r path; do
        test_files+=("$path")
    done < <(find "$dir" -maxdepth 1 \( -name 'test_*.py' -o -name '*_testlib.py' -o -name 'conftest.py' \) -print | sort)
done
"$ruff_bin" check android/app/src/main/python
"$ruff_bin" check --config ruff-tests.toml "${test_files[@]}"
"$ruff_bin" format --check --config ruff-tests.toml "${test_files[@]}"
"$mypy_bin" --config-file pyproject.toml "${mypy_python[@]}"
# Test directories share conftest.py basenames; check each directory separately
# so mypy does not treat them as the same module.
for dir in scripts android/tools ios/tools web; do
    dir_tests=()
    while IFS= read -r path; do
        dir_tests+=("$path")
    done < <(find "$dir" -maxdepth 1 \( -name 'test_*.py' -o -name '*_testlib.py' -o -name 'conftest.py' \) -print | sort)
    "$mypy_bin" --config-file pyproject.toml "${mypy_python[@]}" "${dir_tests[@]}"
done

strict=(android/app/src/main/python/pod_static.py)
if [ -d android/app/src/main/python/bunker_http ]; then
    strict+=(android/app/src/main/python/bunker_http)
fi
"$ruff_bin" check --config ruff-strict.toml "${strict[@]}"
"$ruff_bin" format --check --config ruff-strict.toml "${strict[@]}"
"$mypy_bin" --config-file mypy-strict.toml "${mypy_python[@]}" "${strict[@]}"
