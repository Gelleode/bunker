"""Smoke checks for the uv development environment, lock file and runners."""

from __future__ import annotations

import tomllib
from pathlib import Path

import unit_tests

ROOT = Path(__file__).resolve().parents[1]


def _load_toml(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def test_pyproject_declares_the_uv_development_groups():
    data = _load_toml(ROOT / "pyproject.toml")
    assert data["tool"]["uv"]["default-groups"] == "all"
    groups = data["dependency-groups"]
    assert {"runtime", "build", "notices", "web-tests", "test", "static"} <= groups.keys()
    flattened = {
        name: [entry if isinstance(entry, str) else entry["include-group"] for entry in entries] for name, entries in groups.items()
    }
    assert {"build", "runtime", "web-tests"} <= set(flattened["test"])
    assert "runtime" in flattened["static"]
    assert "ruff==0.17.7" in flattened["static"]
    assert "mypy==2.4.1" in flattened["static"]
    assert "html5lib==1.1" in flattened["notices"]
    assert "pytest==9.2.0" in flattened["test"]


def test_uv_lock_covers_all_development_groups():
    project = _load_toml(ROOT / "pyproject.toml")
    lock = _load_toml(ROOT / "uv.lock")
    assert project["project"]["version"] == (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert project["project"]["requires-python"] == ">=3.11"
    assert lock["requires-python"] == ">=3.11"
    assert (ROOT / ".python-version").read_text(encoding="utf-8").strip() == "3.11"
    packages = {package["name"] for package in lock["package"]}
    assert {"ruff", "mypy", "pytest", "html5lib", "playwright", "fastapi", "pycryptodome", "pillow"} <= packages


def test_unit_test_suite_lists_existing_files():
    groups = (
        ("scripts", ("test_shared_mods.py", *unit_tests.SCRIPTS_XDIST)),
        ("android/tools", (*unit_tests.ANDROID_XDIST, *unit_tests.ANDROID_BROWSER, "test_archive_launcher.py", "test_pod_static.py")),
        ("ios/tools", unit_tests.IOS_XDIST),
        ("web", ("test_build_site.py",)),
    )
    for directory, names in groups:
        for name in names:
            assert (ROOT / directory / name).is_file(), f"{directory}/{name}"
    assert "test_uv_config.py" in unit_tests.SCRIPTS_XDIST


def test_pyproject_holds_the_static_check_profiles():
    data = _load_toml(ROOT / "pyproject.toml")
    ignores = data["tool"]["ruff"]["lint"]["per-file-ignores"]
    assert {"android/app/src/main/python/**", "**/*test*.py"} <= ignores.keys()
    overrides = data["tool"]["mypy"]["overrides"]
    assert any("pod_static" in override.get("module", []) and override.get("disallow_any_explicit") for override in overrides)
    for old in ("mypy-strict.toml", "ruff-strict.toml", "ruff-tests.toml"):
        assert not (ROOT / old).exists()


def test_envrc_uses_direnvs_uv_layout_and_loads_local_env():
    lines = (ROOT / ".envrc").read_text(encoding="utf-8").splitlines()
    code = [line for line in lines if line.strip() and not line.lstrip().startswith("#")]
    assert code == [
        "dotenv_if_exists .env",
        "source_env_if_exists .envrc.local",
        "layout uv",
    ]
    assert any("layout_uv()" in line for line in lines)
    assert any("direnv/direnvrc" in line for line in lines)
