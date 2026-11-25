"""Tests for the "light" area template: an area as an on/off light."""

import pytest

import dynalite_devices_lib.const as dyn_const
from dynalite_devices_lib.dynet import DynetPacket


def light_area(**extra):
    """Return the config of area 1, "Kids room", with the light template."""
    return {
        dyn_const.CONF_ACTIVE: False,
        dyn_const.CONF_AREA: {
            "1": {
                dyn_const.CONF_NAME: "Kids room",
                dyn_const.CONF_TEMPLATE: dyn_const.CONF_LIGHT,
                **extra,
            }
        },
    }


def by_category(devices):
    """Return devices sorted by category: light before select."""
    return sorted(devices, key=lambda device: device.category)


async def settle(mock_gateway):
    """Forget the updates and notifications so far."""
    await mock_gateway.check_writes(mock_gateway_writes(mock_gateway))
    mock_gateway.update_dev_func.reset_mock()
    mock_gateway.notification_func.reset_mock()


def mock_gateway_writes(mock_gateway):
    """Return the packets written so far, to check nothing else is pending."""
    data = mock_gateway.in_buffer
    return [DynetPacket(msg=list(data[i : i + 8])) for i in range(0, len(data), 8)]


async def recall(mock_gateway, preset):
    """Recall a preset from a keypad."""
    await mock_gateway.receive(DynetPacket.select_area_preset_packet(1, preset, 0))
    await settle(mock_gateway)


@pytest.mark.asyncio
async def test_light_area(mock_gateway):
    """Test an area light: on unless the off preset is selected."""
    [light] = mock_gateway.configure_dyn_dev(
        light_area(
            **{
                dyn_const.CONF_PRESET: {"2": {dyn_const.CONF_NAME: "Medium"}},
                dyn_const.CONF_PRESET_SCENES: False,
            }
        )
    )
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    assert light.category == "light"
    assert light.name == "Kids room"
    assert light.unique_id == "dynalite_area_1_room_light"
    assert light.available
    assert not light.is_on  # nothing known yet
    # turn on recalls preset 1, turn off preset 4
    await light.async_turn_on()
    await mock_gateway.check_single_write(
        DynetPacket.select_area_preset_packet(1, 1, 0)
    )
    await settle(mock_gateway)
    assert light.is_on
    assert light.current_preset == 1
    await light.async_turn_off()
    await mock_gateway.check_single_write(
        DynetPacket.select_area_preset_packet(1, 4, 0)
    )
    await settle(mock_gateway)
    assert not light.is_on
    # any other preset counts as on, including ones that aren't configured
    for preset in (2, 6):
        await recall(mock_gateway, preset)
        assert light.is_on
        assert light.current_preset == preset
    await recall(mock_gateway, 4)
    assert not light.is_on


@pytest.mark.asyncio
async def test_light_area_on_off_presets(mock_gateway):
    """Test an area light uses the area's room_on and room_off presets."""
    [light] = mock_gateway.configure_dyn_dev(
        light_area(
            **{
                dyn_const.CONF_ROOM_ON: "2",
                dyn_const.CONF_ROOM_OFF: "5",
                dyn_const.CONF_NO_DEFAULT: True,
            }
        )
    )
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    await light.async_turn_on()
    await mock_gateway.check_single_write(
        DynetPacket.select_area_preset_packet(1, 2, 0)
    )
    await settle(mock_gateway)
    await light.async_turn_off()
    await mock_gateway.check_single_write(
        DynetPacket.select_area_preset_packet(1, 5, 0)
    )
    await settle(mock_gateway)
    assert not light.is_on
    await recall(mock_gateway, 4)  # just another preset here
    assert light.is_on


@pytest.mark.asyncio
async def test_light_area_with_preset_select(mock_gateway):
    """Test preset_select adds a select of the area's presets beside the light."""
    light, select = by_category(
        mock_gateway.configure_dyn_dev(
            light_area(
                **{
                    dyn_const.CONF_PRESET_SELECT: True,
                    dyn_const.CONF_PRESET_SCENES: False,
                    dyn_const.CONF_PRESET: {"3": {dyn_const.CONF_NAME: "Dim"}},
                }
            ),
            2,
        )
    )
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    assert light.category == "light"
    assert select.category == "select"
    assert select.unique_id == "dynalite_area_1_preset_select"
    assert select.available
    # the default presets keep their names; no switches for any preset
    assert select.options == ["On", "Dim", "Off"]
    await select.async_select_option("Dim")
    await mock_gateway.check_single_write(
        DynetPacket.select_area_preset_packet(1, 3, 0)
    )
    await settle(mock_gateway)
    assert light.is_on
    assert select.current_option == "Dim"
    await light.async_turn_off()
    await mock_gateway.check_single_write(
        DynetPacket.select_area_preset_packet(1, 4, 0)
    )
    await settle(mock_gateway)
    assert select.current_option == "Off"
    # turning the option off removes the select, and only the select
    mock_gateway.configure_dyn_dev(light_area(), 0)
    assert not select.available
    assert light.available


@pytest.mark.asyncio
async def test_light_area_without_defaults(mock_gateway):
    """Test nodefault: the on and off presets are just numbered."""
    _, select = by_category(
        mock_gateway.configure_dyn_dev(
            light_area(
                **{dyn_const.CONF_NO_DEFAULT: True, dyn_const.CONF_PRESET_SELECT: True}
            ),
            2,
        )
    )
    assert select.options == ["Preset 1", "Preset 4"]


@pytest.mark.asyncio
async def test_light_area_restore(mock_gateway):
    """Test restoring on or off, which doesn't override a known preset."""
    [light] = mock_gateway.configure_dyn_dev(light_area())
    light.init_level(1)
    assert light.current_preset == 1
    light.init_level(0)  # already known
    assert light.current_preset == 1
    [other] = mock_gateway.configure_dyn_dev(
        {
            dyn_const.CONF_ACTIVE: False,
            dyn_const.CONF_AREA: {
                "2": {dyn_const.CONF_TEMPLATE: dyn_const.CONF_LIGHT},
            },
        }
    )
    other.init_level(0)
    assert other.current_preset == 4
    assert not other.is_on


@pytest.mark.asyncio
async def test_room_area_is_not_a_light(mock_gateway):
    """Test a room area's switch is unchanged, and isn't a light."""
    devices = mock_gateway.configure_dyn_dev(
        {
            dyn_const.CONF_ACTIVE: False,
            dyn_const.CONF_AREA: {"1": {dyn_const.CONF_TEMPLATE: dyn_const.CONF_ROOM}},
        }
    )
    assert [device.category for device in devices] == ["switch"]
    assert devices[0].unique_id == "dynalite_area_1_room_switch"


@pytest.mark.asyncio
async def test_light_area_scenes(mock_gateway):
    """Test the scenes of a lighting area's named presets (on by default)."""
    devices = mock_gateway.configure_dyn_dev(
        light_area(
            **{
                dyn_const.CONF_PRESET: {
                    "2": {dyn_const.CONF_NAME: "Medium"},
                    "3": {dyn_const.CONF_NAME: "Dim"},
                    "5": {},  # no name of its own: no scene
                }
            }
        ),
        3,
    )
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    scenes = sorted(
        (device for device in devices if device.category == "scene"),
        key=lambda device: device.preset,
    )
    # not the on (1, "On") and off (4, "Off") presets: the light does those
    assert [scene.preset for scene in scenes] == [2, 3]
    medium, dim = scenes
    assert medium.name == "Kids room Medium"
    assert medium.unique_id == "dynalite_area_1_preset_2_scene"
    assert medium.available
    await dim.async_activate()
    await mock_gateway.check_single_write(
        DynetPacket.select_area_preset_packet(1, 3, 0)
    )
    await settle(mock_gateway)
    [light] = [device for device in devices if device.category == "light"]
    assert light.is_on
    dim.init_level(1)  # nothing to restore
    # renaming a preset away, or turning scenes off, makes it unavailable
    mock_gateway.configure_dyn_dev(
        light_area(**{dyn_const.CONF_PRESET: {"2": {dyn_const.CONF_NAME: "Medium"}}}),
        0,
    )
    assert medium.available
    assert not dim.available
    mock_gateway.configure_dyn_dev(
        light_area(
            **{
                dyn_const.CONF_PRESET: {"2": {dyn_const.CONF_NAME: "Medium"}},
                dyn_const.CONF_PRESET_SCENES: False,
            }
        ),
        0,
    )
    assert not medium.available


@pytest.mark.asyncio
async def test_no_scenes_outside_lighting(mock_gateway):
    """Test only lighting areas get scenes."""
    devices = mock_gateway.configure_dyn_dev(
        {
            dyn_const.CONF_ACTIVE: False,
            dyn_const.CONF_AREA: {
                "1": {
                    dyn_const.CONF_TEMPLATE: dyn_const.CONF_SELECT,
                    dyn_const.CONF_PRESET_SCENES: True,
                    dyn_const.CONF_PRESET: {"2": {dyn_const.CONF_NAME: "Open"}},
                }
            },
        }
    )
    assert [device.category for device in devices] == ["select"]
