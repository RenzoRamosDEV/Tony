import sys

import pytest

WINDOWS = sys.platform == "win32"

posix_only = pytest.mark.skipif(WINDOWS, reason="relies on POSIX-only OS behavior")
windows_only = pytest.mark.skipif(not WINDOWS, reason="relies on Windows-only OS behavior")
