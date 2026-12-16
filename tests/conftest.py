"""Expose only the framework logger for standalone tests without AstrBot."""

import sys
from importlib.util import find_spec
from types import ModuleType
from unittest.mock import Mock

if find_spec("astrbot") is None:
    api = ModuleType("astrbot.api")
    api.logger = Mock(spec=["error", "exception", "warning", "info", "debug"])
    sys.modules["astrbot.api"] = api
