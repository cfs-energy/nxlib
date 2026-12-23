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
"""Load the site-specific environment for NX and Teamcenter."""

import importlib.resources
import logging
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

SITE_ENV_PATH = importlib.resources.files("nxlib") / "utility" / ".site-env"
"""Package resource for the site-specific environment file that may be packaged with
nxlib."""

NX_EXECUTABLE_NAMES = ("run_journal.exe", "ugraf.exe")
"""Names of the NX executables that run nxlib with the NX Python interpreter."""


def load_site_env() -> None:
    """Load environment variables from the .site-env file or from a .env file.

    If the .site-env file was included in the "utility" module of the nxlib
    distribution, the environment variables from this file will be used, otherwise
    a .env file from the project root will be used, if it exists.

    The .site-env or .env file is intended to have environment variables specific to
    the user's NX and Teamcenter installation, authentication, and licensing.

    Variables that are already set in the machine's environment always take
    precedence over the values in these files.

    """
    # Only load the site environment outside of NX
    if Path(sys.executable).name.lower() in NX_EXECUTABLE_NAMES:
        return

    # python-dotenv is usually not available to the built-in NX Python interpreter
    from dotenv import load_dotenv

    if SITE_ENV_PATH.is_file():
        # as_file gives a real path on disk, extracting the file first if needed
        with importlib.resources.as_file(SITE_ENV_PATH) as envfile:
            logger.debug("Loading environment from %s", envfile.resolve())
            load_dotenv(dotenv_path=envfile)
    else:  # Fallback to default .env file if it exists
        logger.debug("Loading environment from default path...")
        load_dotenv()

    logger.debug("UGII_BASE_DIR=%s", os.environ.get("UGII_BASE_DIR"))
