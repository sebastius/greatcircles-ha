import os
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)

import pytest
from aiohttp.test_utils import TestServer

import fake_lamp

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    import custom_components
    here = os.path.join(HERE, "..", "custom_components")
    if here not in custom_components.__path__:
        custom_components.__path__.append(here)
    yield


@pytest.fixture
async def lamp_server(socket_enabled):
    app = fake_lamp.build()
    server = TestServer(app, host="127.0.0.1")
    await server.start_server()
    yield server
    await server.close()
