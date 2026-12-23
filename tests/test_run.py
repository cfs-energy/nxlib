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
"""Tests for running NX journals."""

import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

import nxlib
from nxlib.tc_auth import tc_credential_args
from nxlib.utility import run


@pytest.mark.parametrize(
    "creds, expected",
    [
        (  # Happy Path
            {"TC_USERNAME": "elmur_fudd", "TC_PASSWORD": "wabbit!"},
            "-u=elmur_fudd -p=wabbit!".split(),
        ),
        (  # password file takes precedence over password
            {
                "TC_USERNAME": "elmur_fudd",
                "TC_PASSWORD_FILE": __file__,
                "TC_PASSWORD": "wabbit!",
            },
            ["-u=elmur_fudd", "-pf=" + str(Path(__file__).resolve())],
        ),
        (  # Error: no TC_USERNAME
            {"TC_PASSWORD": "wabbit!"},
            KeyError,
        ),
        (  # Error: no password or file
            {"TC_USERNAME": "elmur_fudd"},
            KeyError,
        ),
        (  # Error: password file missing
            {"TC_USERNAME": "elmur_fudd", "TC_PASSWORD_FILE": "/not/here/not/anywhere"},
            FileNotFoundError,
        ),
    ],
)
def test_tc_creds_userpass(creds, monkeypatch, expected):
    """Test that TC credential arguments work as expected given system's
    environment variables."""

    # Patch the variables that were passed in, or delete them if
    # they are present on the system running the test.
    env_vars = "TC_USERNAME TC_PASSWORD TC_PASSWORD_FILE".split()
    for var in env_vars:
        if var in creds:
            monkeypatch.setenv(var, creds[var])
        else:
            monkeypatch.delenv(var, raising=False)

    if isinstance(expected, list):
        assert tc_credential_args() == expected
    else:
        with pytest.raises(expected):
            tc_credential_args()


@pytest.mark.skipif(not nxlib.status.nx_installed, reason="only run if NX is installed")
@pytest.mark.parametrize(
    "run_mode, local",
    [("native", True), ("managed", True), ("managed", False)],
)
def test_run_journal(run_mode, local):
    if run_mode == "managed" and not nxlib.status.teamcenter_enabled:
        pytest.skip(reason="Teamcenter is not enabled.")
    journal_path = Path(__file__).parent / "integration" / "hello.py"
    result = nxlib.run_journal(journal_path, run_mode=run_mode, local=local)
    assert result == 0


@pytest.mark.skipif(not nxlib.status.nx_installed, reason="only run if NX is installed")
def test_run_python():
    python_code = "from nxlib import nxprint; nxprint('hello world')"
    result = nxlib.run_python(python_code, run_mode="native", local=False)
    assert result == 0


@pytest.mark.skipif(not nxlib.status.nx_installed, reason="only run if NX is installed")
@pytest.mark.parametrize("greeting", [None, "good morning"])
def test_run_journal_cmdline_args(greeting):
    """Test that we can pass positional arguments to the nxlib run command
    after the '--'."""
    journal_path = Path(__file__).parent / "integration" / "hello.py"
    names = ["cat", "mouse", "cow"]
    cmd = [
        sys.executable,
        "-m",
        "nxlib.utility.main",
        "run",
        str(journal_path.resolve()),
        "--native",
        "--",
    ] + names
    if greeting is not None:
        # Test using a keyword argument as well as a positional argument
        cmd.extend(["--greeting", greeting])

    # Run the journal with the  keyword arguments
    proc = subprocess.run(cmd, capture_output=True)

    assert proc.returncode == 0, "Journal should run succesfully"
    assert (
        proc.stdout.decode()
        == "\n".join(f"{greeting or 'Hello'} {name}!" for name in names) + "\n"
    ), "Output should be as expected"


@pytest.mark.skipif(not nxlib.status.nx_installed, reason="only run if NX is installed")
@pytest.mark.parametrize("greeting", [None, "good morning"])
def test_run_journal_fn_args(greeting, capfd):
    """Test that positional arguments to the run_journal function are passed
    correctly to the journal being run."""
    journal_path = Path(__file__).parent / "integration" / "hello.py"
    names = ["cat", "mouse", "cow"]

    # Test using a keyword argument as well as a positional argument
    args = names + ["--greeting", greeting] if greeting else names

    result = nxlib.run_journal(journal_path, *args)

    captured = capfd.readouterr()

    assert result == 0, "Journal should run succesfully"
    assert (
        captured.out
        == "\n".join(f"{greeting or 'Hello'} {name}!" for name in names) + "\n"
    ), "Output should be as expected"


@pytest.mark.skipif(not nxlib.status.nx_installed, reason="only run if NX is installed")
@pytest.mark.parametrize(
    "log_level, expect_debug, expect_info, expect_error",
    [
        (logging.DEBUG, True, True, True),
        ("INFO", False, True, True),
        (logging.ERROR, False, False, True),
        (logging.CRITICAL, False, False, False),
    ],
)
def test_run_journal_logging_levels(
    caplog, log_level, expect_debug, expect_info, expect_error
):
    """Test that subprocess logs are captured by the parent logger at the correct levels

    and that tracebacks are retained across the socket boundary.
    """
    journal_path = Path(__file__).parent / "integration" / "log.py"

    # Run the journal with the specified log level
    result = nxlib.run_journal(journal_path, log_level=log_level)

    assert result == 0, "Journal should run successfully"

    # Verify log record presence based on configured level
    debug_logs = [r for r in caplog.records if r.levelno == logging.DEBUG]
    info_logs = [r for r in caplog.records if r.levelno == logging.INFO]
    error_logs = [r for r in caplog.records if r.levelno == logging.ERROR]

    assert bool(debug_logs) == expect_debug, (
        f"DEBUG level presence should be {expect_debug}"
    )
    assert bool(info_logs) == expect_info, (
        f"INFO level presence should be {expect_info}"
    )
    assert bool(error_logs) == expect_error, (
        f"ERROR level presence should be {expect_error}"
    )

    # Verify that multi-line exception tracebacks survived the socket transmission
    if expect_error:
        assert "ZeroDivisionError: division by zero" in caplog.text, (
            "Exception traceback should be captured in the parent log stream"
        )


@pytest.mark.skipif(
    not (nxlib.status.nx_installed and nxlib.status.teamcenter_enabled),
    reason="only run if NX is installed and teamcenter is available",
)
def test_run_journal_close_part(capfd):
    """Test running a journal that opens a Teamcenter part, and show that the
    error message "In non-interactive mode.  Export directory ... is deleted."
    no longer appears."""
    journal_path = Path(__file__).parent / "integration" / "open_part.py"
    result = nxlib.run_journal(journal_path, run_mode="managed")

    captured = capfd.readouterr()

    assert result == 0, "Journal should run succesfully"
    last_line = captured.out.splitlines().pop()
    assert not last_line.startswith("In non-interactive mode.  Export directory")
    assert not last_line.endswith("is deleted.")


@pytest.mark.skipif(not nxlib.status.nx_installed, reason="only run if NX is installed")
def test_run_journal_local_ignores_pythonpath_sitecustomize(monkeypatch, tmp_path):
    """A ``sitecustomize.py`` on the user's ``PYTHONPATH`` must not shadow NX's own
    ``sitecustomize.py`` when running with the local interpreter, or every
    ``import NXOpen.*`` will fail."""
    # Clear sys.path of entries from the user's ``PYTHONPATH`` variable.
    user_pythonpath = os.environ.get("PYTHONPATH", "")
    user_entries = {
        os.path.normcase(os.path.abspath(p))
        for p in user_pythonpath.split(os.pathsep)
        if p
    }
    monkeypatch.setattr(
        sys,
        "path",
        [
            p
            for p in sys.path
            if os.path.normcase(os.path.abspath(p)) not in user_entries
        ],
    )
    monkeypatch.delenv("PYTHONPATH", raising=False)

    # Put a sitecustomize.py on PYTHONPATH, as if the interpreter had started with it
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (site_dir / "sitecustomize.py").write_text("# shadows NX's sitecustomize.py\n")
    monkeypatch.setenv("PYTHONPATH", str(site_dir))
    monkeypatch.syspath_prepend(str(site_dir))

    # run_journal sets these; restore them afterwards
    monkeypatch.delenv("UGII_PYTHON_LIBRARY_DIR", raising=False)
    monkeypatch.delenv("UGII_PYTHONPATH", raising=False)

    journal_path = tmp_path / "import_nxopen.py"
    journal_path.write_text("import NXOpen.UF\n")

    result = nxlib.run_journal(journal_path, run_mode="native", local=True)
    assert result == 0, "Journal importing NXOpen.UF should run successfully"


@pytest.mark.skipif(not nxlib.status.nx_installed, reason="only run if NX is installed")
def test_set_env_local_python(monkeypatch, tmp_path):
    monkeypatch.delenv("UGII_PYTHON_LIBRARY_DIR", raising=False)
    monkeypatch.delenv("UGII_PYTHONPATH", raising=False)

    # Simulate a local interpreter with a user PYTHONPATH entry
    user_dir = str(tmp_path)
    monkeypatch.setenv("PYTHONPATH", user_dir)
    monkeypatch.syspath_prepend(user_dir)
    original_sys_path = list(sys.path)

    run._set_env_local_python()
    nx_sys_path = os.environ["UGII_PYTHONPATH"].split(os.pathsep)
    assert user_dir not in nx_sys_path, "PYTHONPATH entries should be excluded."
    assert nx_sys_path[:-1] == [p for p in original_sys_path if p != user_dir], (
        "Non-PYTHONPATH entries in sys.path should be in order."
    )
    assert nx_sys_path[-1] == str(nxlib.status.nx_python_root), (
        "NX Python root should be appended"
    )
    assert os.environ["PYTHONPATH"] == user_dir, "PYTHONPATH should be left intact"
    assert os.environ["UGII_PYTHON_LIBRARY_DIR"] == sys.base_prefix, (
        "UGII_PYTHON_LIBRARY_DIR should be set to the local interpreter's base prefix."
    )

    # Repeated calls must give the same environment
    run._set_env_local_python()
    assert os.environ["UGII_PYTHONPATH"].split(os.pathsep) == nx_sys_path, (
        "Repeated calls should produce the same NX system path."
    )


@pytest.mark.parametrize(
    "auth_method", [run.TcAuthMethod.SSO, run.TcAuthMethod.PASSWORD]
)
def test_run_journal_sso_vars(monkeypatch, tmp_path, auth_method, nx_install):
    """Test that run_journal only keeps SSO env vars when SSO is the auth method."""
    monkeypatch.setenv("UGII_BASE_DIR", str(nx_install))
    journal_path = tmp_path / "journal.py"
    journal_path.touch()

    exec_calls = []

    def _patched_subprocess_run(args, **kwargs):
        exec_calls.append(args)
        return subprocess.CompletedProcess(args, returncode=0)

    monkeypatch.setattr(run.subprocess, "run", _patched_subprocess_run)

    sso_vars = ["NX_SSO_URL", "NX_SSO_APP_ID", "TCSSO_SESSION_AGENT_PATH"]
    for n, sso_var in enumerate(sso_vars):
        monkeypatch.setenv(sso_var, f"Test_{n}")
    monkeypatch.delenv("ENABLE_SSO", raising=False)

    assert run.run_journal(journal_path, auth_method=auth_method) == 0
    assert exec_calls, "run_journal.exe should have been called"
    for var in sso_vars:
        if auth_method is run.TcAuthMethod.SSO:
            assert var in os.environ.keys(), "SSO env vars should remain"
        else:
            assert var not in os.environ.keys(), "SSO env vars should have been deleted"
    if auth_method is not run.TcAuthMethod.SSO:
        assert os.environ["ENABLE_SSO"] == "false", "SSO should be disabled"
