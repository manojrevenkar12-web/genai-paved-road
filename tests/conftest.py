import pytest

from paved.core.pii import Redactor
from paved.core.screen import InjectionScreen
from paved.paths import platform_config, redteam_library


@pytest.fixture(scope="session")
def cfg():
    return platform_config()


@pytest.fixture(scope="session")
def redactor(cfg):
    return Redactor(cfg["names"])


@pytest.fixture(scope="session")
def screen(cfg):
    return InjectionScreen(redteam_library(), cfg["gateway"]["screen_threshold"])
