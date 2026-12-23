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
from pathlib import Path

import pytest


@pytest.fixture
def nx_install(tmp_path) -> Path:
    """A fake NX installation with the executables that nxlib looks for."""
    ugii_base_dir = tmp_path / "Siemens" / "DC2606"
    nxbin = ugii_base_dir / "NXBIN"
    (nxbin / "python").mkdir(parents=True)
    (nxbin / "run_journal.exe").touch()
    (nxbin / "ugraf.exe").touch()
    return ugii_base_dir
