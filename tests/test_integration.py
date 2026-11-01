from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

DOMAIN = "greatcircles"


async def add_lamp(hass, server, key="test-key", name="Woonkamer"):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": name, "host": f"127.0.0.1:{server.port}", "api_key": key})
    await hass.async_block_till_done()
    return result


async def test_full(hass: HomeAssistant, lamp_server):
    app = lamp_server.app
    player = app["player"]
    player.cur = 3  # start on Gradient
    result = await add_lamp(hass, lamp_server)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    anims = result["data"]["animations"]
    assert [a["caption"] for a in anims] == ["Gradient", "Orbit", "Snake", "ShadowWalk", "Wobble", "Checkers",
                                             "AlienPlanet", "Spots", "Chroma", "Lorenz", "Rutherford", "Fire"]
    assert player.cur == 3 and player.is_on()
    # all posts authorised
    assert all(ok_c or ok_k for _, _, ok_c, ok_k in app["posts"])

    ids = sorted(hass.states.async_entity_ids())
    print("\n".join(f"{i} = {hass.states.get(i).state}" for i in ids))
    light = hass.states.get("light.woonkamer")
    assert light.state == "on"
    assert light.attributes["effect"] == "Gradient"
    assert len(light.attributes["effect_list"]) == 12
    assert hass.states.get("select.woonkamer_animation").state == "Gradient"
    assert hass.states.get("select.woonkamer_gradient_illuminate").state == "all"
    assert hass.states.get("number.woonkamer_lorenz_speed").state == "unavailable"

    # effect + brightness + colour in one call
    await hass.services.async_call("light", "turn_on", {"entity_id": "light.woonkamer", "effect": "Spots",
                                   "brightness": 128, "rgb_color": [0, 255, 16]}, blocking=True)
    assert player.ani[player.cur] == "spots"
    assert abs(player.brightness - 0.5) < 0.001
    assert app["store"].v["spotsa"] == (0, 255, 16)
    light = hass.states.get("light.woonkamer")
    assert light.attributes["effect"] == "Spots" and light.attributes["rgb_color"] == (0, 255, 16)
    assert light.attributes["brightness"] == 128

    # going backwards is shorter: Spots(7) -> Gradient(0) via previous? 7 steps fwd = 5 back
    n_before = len(app["posts"])
    await hass.services.async_call("select", "select_option", {"entity_id": "select.woonkamer_animation",
                                   "option": "Lorenz"}, blocking=True)
    assert player.ani[player.cur] == "lorenz"
    assert [p for p, *_ in app["posts"][n_before:]] == ["/next", "/next"]

    await hass.services.async_call("number", "set_value", {"entity_id": "number.woonkamer_lorenz_speed", "value": 3.5}, blocking=True)
    assert app["store"].v["lorenzspeed"] == 3.5
    await hass.services.async_call("text", "set_value", {"entity_id": "text.woonkamer_lorenz_color_c", "value": "#AABBCC"}, blocking=True)
    assert app["store"].v["lorenzcolor_c"] == (0xaa, 0xbb, 0xcc)
    assert hass.states.get("text.woonkamer_lorenz_color_c").state == "#aabbcc"
    await hass.services.async_call("number", "set_value", {"entity_id": "number.woonkamer_gamma", "value": 1.7}, blocking=True)
    assert abs(player.gamma - 1.7) < 1e-9

    await hass.services.async_call("select", "select_option", {"entity_id": "select.woonkamer_animation", "option": "Gradient"}, blocking=True)
    await hass.services.async_call("select", "select_option", {"entity_id": "select.woonkamer_gradient_illuminate", "option": "inside"}, blocking=True)
    assert app["store"].v["gradientmask"] == 0

    await hass.services.async_call("button", "press", {"entity_id": "button.woonkamer_next_animation"}, blocking=True)
    assert hass.states.get("light.woonkamer").attributes["effect"] == "Orbit"

    await hass.services.async_call("light", "turn_off", {"entity_id": "light.woonkamer"}, blocking=True)
    assert player.is_off()
    light = hass.states.get("light.woonkamer")
    assert light.state == "off"
    assert hass.states.get("select.woonkamer_animation").state == "Orbit"  # remembered while off

    # selecting an effect while off switches on
    await hass.services.async_call("light", "turn_on", {"entity_id": "light.woonkamer", "effect": "Fire"}, blocking=True)
    assert player.is_on() and player.ani[player.cur] == "fire"
    await hass.services.async_call("light", "turn_off", {"entity_id": "light.woonkamer"}, blocking=True)
    await hass.services.async_call("light", "turn_on", {"entity_id": "light.woonkamer"}, blocking=True)
    assert player.is_on() and player.ani[player.cur] == "fire"


async def test_scan_while_off_and_no_key(hass: HomeAssistant, lamp_server):
    """No API key: works through the CSRF cookie. Lamp off: switched off again after scan."""
    lamp_server.app["player"].off()
    result = await add_lamp(hass, lamp_server, key="")
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    assert lamp_server.app["player"].is_off()
    assert hass.states.get("light.woonkamer").state == "off"
    assert all(ok_c for _, _, ok_c, _ in lamp_server.app["posts"])


async def test_second_lamp_and_duplicate(hass: HomeAssistant, lamp_server, socket_enabled):
    from aiohttp.test_utils import TestServer
    import fake_lamp
    assert (await add_lamp(hass, lamp_server))["type"] is FlowResultType.CREATE_ENTRY
    dup = await add_lamp(hass, lamp_server, name="Dubbel")
    assert dup["type"] is FlowResultType.ABORT and dup["reason"] == "already_configured"
    second = TestServer(fake_lamp.build(), host="127.0.0.1")
    await second.start_server()
    try:
        assert (await add_lamp(hass, second, name="Slaapkamer"))["type"] is FlowResultType.CREATE_ENTRY
        assert hass.states.get("light.slaapkamer").state == "on"
        assert hass.states.get("light.woonkamer").state == "on"
        await hass.services.async_call("light", "turn_off", {"entity_id": "light.slaapkamer"}, blocking=True)
        assert second.app["player"].is_off() and lamp_server.app["player"].is_on()
    finally:
        await hass.config_entries.async_unload(hass.config_entries.async_entries(DOMAIN)[1].entry_id)
        await second.close()


async def test_cannot_connect(hass: HomeAssistant, socket_enabled):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "x", "host": "127.0.0.1:1", "api_key": ""})
    assert result["errors"] == {"base": "cannot_connect"}


async def test_rescan_and_reconfigure(hass: HomeAssistant, lamp_server, socket_enabled):
    from aiohttp.test_utils import TestServer
    import fake_lamp
    await add_lamp(hass, lamp_server)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    await hass.services.async_call("button", "press", {"entity_id": "button.woonkamer_rescan_animations"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("light.woonkamer").state == "on"
    assert len(entry.data["animations"]) == 12

    moved = TestServer(fake_lamp.build(), host="127.0.0.1")
    await moved.start_server()
    try:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": f"127.0.0.1:{moved.port}", "api_key": "test-key"})
        await hass.async_block_till_done()
        assert result["reason"] == "reconfigure_successful"
        await hass.services.async_call("light", "turn_off", {"entity_id": "light.woonkamer"}, blocking=True)
        assert moved.app["player"].is_off()
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await moved.close()


async def test_auto_advance(hass: HomeAssistant, lamp_server):
    from datetime import timedelta
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    player = lamp_server.app["player"]
    player.cur = 0
    await add_lamp(hass, lamp_server)
    assert hass.states.get("switch.woonkamer_auto_advance").state == "off"
    assert hass.states.get("number.woonkamer_auto_advance_interval").state == "300"

    await hass.services.async_call("number", "set_value", {"entity_id": "number.woonkamer_auto_advance_interval", "value": 60}, blocking=True)
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.woonkamer_auto_advance"}, blocking=True)

    async def wait(seconds):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
        await hass.async_block_till_done()

    await wait(30)
    assert player.cur == 0
    await wait(61)
    assert player.cur == 1
    assert hass.states.get("light.woonkamer").attributes["effect"] == "Rutherford"

    # lamp off: no stepping
    await hass.services.async_call("light", "turn_off", {"entity_id": "light.woonkamer"}, blocking=True)
    await wait(200)
    assert player.cur == 1 and player.is_off()

    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.woonkamer_auto_advance"}, blocking=True)
    await hass.services.async_call("light", "turn_on", {"entity_id": "light.woonkamer"}, blocking=True)
    await wait(400)
    assert player.cur == 1


async def test_color_row_served(hass: HomeAssistant, lamp_server, hass_client):
    await add_lamp(hass, lamp_server)
    client = await hass_client()
    resp = await client.get("/greatcircles/frontend/greatcircles-color-row.js")
    assert resp.status == 200
    assert "greatcircles-color-row" in await resp.text()
