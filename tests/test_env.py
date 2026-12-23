# Copyright 2026 Commonwealth Fusion Systems (CFS), all rights reserved.
# This entire source code file represents the sole intellectual property of CFS.
# 
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
# 
#     http://www.apache.org/licenses/LICENSE-2.0
# 
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Tests for loading the site-specific environment."""

import os
import subprocess
import sys
import textwrap

import dotenv
import pytest

import nxlib
from nxlib import _env


@pytest.fixture
def environ(monkeypatch):
    """Isolate os.environ, because load_dotenv sets variables directly."""
    monkeypatch.setattr(os, "environ", os.environ.copy())
    os.environ.pop("UGII_BASE_DIR", None)
    return os.environ


@pytest.fixture
def env_file(tmp_path):
    def _env_file(contents: str):
        env_path = tmp_path / ".env"
        with open(env_path, "w") as env_fp:
            env_fp.write(contents)
        return env_path

    return _env_file


def test_load_site_env(monkeypatch, environ, env_file):
    """Test that the .site-env is used if present."""
    monkeypatch.setattr(_env, "SITE_ENV_PATH", env_file("TEST_ENV_VAR=platypus"))
    _env.load_site_env()
    assert environ["TEST_ENV_VAR"] == "platypus", "Environment variables should be set"


def test_load_site_env_fallback(monkeypatch, environ, env_file, tmp_path):
    """Test that the default .env file is used if the .site-env doesn't exist."""
    dotenv_path = env_file("TEST_ENV_VAR=platypus")
    real_load_dotenv = dotenv.load_dotenv
    calls = []

    def _patched_load_dotenv(*args, **kwargs):
        calls.append(kwargs)
        return real_load_dotenv(dotenv_path=dotenv_path)

    monkeypatch.setattr(dotenv, "load_dotenv", _patched_load_dotenv)
    monkeypatch.setattr(_env, "SITE_ENV_PATH", tmp_path / "does_not_exist")
    _env.load_site_env()
    assert calls == [{}], "The default .env search path should be used"
    assert environ["TEST_ENV_VAR"] == "platypus", "Environment variables should be set"


def test_load_site_env_machine_precedence(monkeypatch, environ, env_file):
    """Test that the machine's environment takes precedence over the .site-env."""
    environ["TEST_ENV_VAR"] = "microbus"
    monkeypatch.setattr(_env, "SITE_ENV_PATH", env_file("TEST_ENV_VAR=platypus"))
    _env.load_site_env()
    assert environ["TEST_ENV_VAR"] == "microbus", (
        "Environment variables at machine level take precedence over .site-env"
    )


@pytest.mark.parametrize("executable", ["run_journal.exe", "ugraf.exe", "UGRAF.EXE"])
def test_load_site_env_skipped_in_nx(monkeypatch, environ, env_file, executable):
    """Test that nothing is loaded when running in the NX Python interpreter."""
    monkeypatch.setattr(sys, "executable", f"C:/Siemens/DC2606/NXBIN/{executable}")
    monkeypatch.setattr(_env, "SITE_ENV_PATH", env_file("TEST_ENV_VAR=platypus"))
    _env.load_site_env()
    assert "TEST_ENV_VAR" not in environ, "Nothing should be loaded inside NX"


def test_status_uses_site_env(monkeypatch, environ, env_file, nx_install):
    """Test that NX paths in nxlib.status come from a UGII_BASE_DIR in the .site-env."""
    env_path = env_file(f"UGII_BASE_DIR={nx_install.as_posix()}")
    monkeypatch.setattr(_env, "SITE_ENV_PATH", env_path)
    _env.load_site_env()
    assert nxlib.status.nx_installed, "NX should be found from the .site-env"
    assert (
        nxlib.status.nx_headless_executable == nx_install / "NXBIN" / "run_journal.exe"
    )
    assert nxlib.status.nx_ui_executable == nx_install / "NXBIN" / "ugraf.exe"
    assert nxlib.status.nx_python_root == (nx_install / "NXBIN" / "python").resolve()


def test_site_env_loaded_on_import(nx_install):
    """Test that importing nxlib loads the site environment before nxlib.status is
    read, so that a UGII_BASE_DIR from the .site-env is used everywhere."""
    code = textwrap.dedent(
        f"""
        import os
        import dotenv

        def _patched_load_dotenv(*args, **kwargs):
            os.environ.setdefault("UGII_BASE_DIR", {str(nx_install)!r})

        dotenv.load_dotenv = _patched_load_dotenv

        import nxlib
        print(nxlib.status.nx_headless_executable)
        """
    )
    env = {k: v for k, v in os.environ.items() if k != "UGII_BASE_DIR"}
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == str(nx_install / "NXBIN" / "run_journal.exe")
