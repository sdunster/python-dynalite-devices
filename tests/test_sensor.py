"""Tests for Dynalite area temperature sensors."""

import asyncio
from unittest.mock import patch

import pytest

import dynalite_devices_lib.const as dyn_const
from dynalite_devices_lib.dynet import DynetPacket
from dynalite_devices_lib.opcodes import OpcodeType

from .common import packet_notification

PASSIVE = dyn_const.TEMPERATURE_PASSIVE
ACTIVE = dyn_const.TEMPERATURE_ACTIVE
WINDOW = 0.3  # seconds, instead of TEMPERATURE_AVERAGE_WINDOW


@pytest.fixture(autouse=True)
def short_window():
    """Shorten the window that collects replies."""
    with patch(
        "dynalite_devices_lib.dynalite_devices.TEMPERATURE_AVERAGE_WINDOW", WINDOW
    ):
        yield


def area_config(mode, **extra):
    """Return the config of an area with only a temperature sensor."""
    return {
        dyn_const.CONF_NO_DEFAULT: True,
        dyn_const.CONF_TEMPERATURE: mode,
        **extra,
    }


def request_packet(area):
    """Return the temperature request for an area."""
    return DynetPacket.request_area_temperature_packet(area)


async def receive_report(mock_gateway, area, temperature):
    """Receive a temperature report and check its packet notification."""
    packet = DynetPacket.report_area_temperature_packet(area, temperature)
    await mock_gateway.receive(packet)
    await mock_gateway.check_notifications([packet_notification(packet.raw_msg)])


@pytest.mark.asyncio
async def test_passive(mock_gateway):
    """Test that passive mode follows reports and sends nothing."""
    [device] = mock_gateway.configure_dyn_dev(
        {
            dyn_const.CONF_ACTIVE: dyn_const.ACTIVE_ON,
            dyn_const.CONF_AREA: {
                "23": area_config(PASSIVE, **{dyn_const.CONF_NAME: "Plant room"})
            },
        }
    )
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    # only the preset request that active=on always sends
    await mock_gateway.check_writes([DynetPacket.request_area_preset_packet(23, 1)])
    assert device.category == "sensor"
    assert device.name == "Plant room Temperature"
    assert device.unique_id == "dynalite_area_23_temperature"
    assert device.available
    assert device.temperature is None
    # 1c 17 0c 4a 1e 23 ff - a real report from the capture: 30.35 C
    packet = DynetPacket(msg=list(bytes.fromhex("1c170c4a1e23ff37")))
    await mock_gateway.receive(packet)
    await mock_gateway.check_single_update(device)
    await mock_gateway.check_notifications([packet_notification(packet.raw_msg)])
    assert device.temperature == pytest.approx(30.35)
    # each report counts on its own
    await receive_report(mock_gateway, 23, 26.04)
    await mock_gateway.check_single_update(device)
    assert device.temperature == pytest.approx(26.04)
    await asyncio.sleep(0.3)
    await mock_gateway.check_writes([])


@pytest.mark.asyncio
async def test_active_requests_and_averages(mock_gateway):
    """Test that active mode asks only when told to, and averages the replies."""
    [device] = mock_gateway.configure_dyn_dev(
        {
            dyn_const.CONF_ACTIVE: dyn_const.ACTIVE_ON,
            dyn_const.CONF_AREA: {"3": area_config(ACTIVE)},
        }
    )
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    # nothing is sent on its own, apart from active=on's preset request
    await mock_gateway.check_writes([DynetPacket.request_area_preset_packet(3, 1)])
    assert device.temperature_mode == ACTIVE
    device.request_temperature()
    await mock_gateway.check_single_write(request_packet(3))
    # two panels answer: one value is set, after the window
    await receive_report(mock_gateway, 3, 24.37)
    await receive_report(mock_gateway, 3, 24.8)
    await mock_gateway.check_updates([])
    await asyncio.sleep(WINDOW)
    await mock_gateway.check_single_update(device)
    assert device.temperature == pytest.approx(24.59)
    # a single reply, or a report sent on its own, is used as it is
    await receive_report(mock_gateway, 3, 25.0)
    await asyncio.sleep(WINDOW + 0.01)
    await mock_gateway.check_single_update(device)
    assert device.temperature == pytest.approx(25.0)
    await asyncio.sleep(0.3)
    await mock_gateway.check_writes([])


@pytest.mark.asyncio
async def test_request_skipped_while_disconnected(mock_gateway):
    """Test that requests aren't queued while disconnected."""
    [device] = mock_gateway.configure_dyn_dev(
        {
            dyn_const.CONF_ACTIVE: False,
            dyn_const.CONF_AREA: {"1": area_config(ACTIVE)},
        }
    )
    device.request_temperature()
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    await mock_gateway.check_writes([])


@pytest.mark.asyncio
async def test_reconfigure(mock_gateway):
    """Test switching modes after setup."""
    config = {
        dyn_const.CONF_ACTIVE: False,
        dyn_const.CONF_AREA: {"1": area_config(PASSIVE)},
    }
    [device] = mock_gateway.configure_dyn_dev(config)
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    assert device.temperature_mode == PASSIVE
    config[dyn_const.CONF_AREA]["1"] = area_config(ACTIVE)
    mock_gateway.configure_dyn_dev(config, 0)
    assert device.temperature_mode == ACTIVE
    await mock_gateway.check_writes([])
    # off: no mode, the sensor becomes unavailable and ignores reports
    device.init_level(22.5)
    assert device.temperature == 22.5
    config[dyn_const.CONF_AREA]["1"] = {dyn_const.CONF_NO_DEFAULT: True}
    mock_gateway.configure_dyn_dev(config, 0)
    assert device.temperature_mode is None
    assert not device.available
    await receive_report(mock_gateway, 1, 30.0)
    await mock_gateway.check_updates([])
    assert device.temperature == 22.5


@pytest.mark.asyncio
async def test_reset_cancels_average(mock_gateway):
    """Test that reset cancels a pending average."""
    [device] = mock_gateway.configure_dyn_dev(
        {
            dyn_const.CONF_ACTIVE: False,
            dyn_const.CONF_AREA: {"1": area_config(ACTIVE)},
        }
    )
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    await receive_report(mock_gateway, 1, 21.0)
    dyn_dev = mock_gateway.dyn_dev
    [(_, reply_handle)] = dyn_dev._temperature_replies.values()
    # master's reset waits for the gateway to close (as the fixture teardown does)
    await mock_gateway.shutdown()
    await dyn_dev.async_reset()
    assert reply_handle.cancelled()
    # an average that already fired does nothing once resetting
    dyn_dev._temperature_replies[1] = ([21.0], reply_handle)
    dyn_dev._average_temperature(1)
    await mock_gateway.check_updates([])
    assert device.temperature is None


@pytest.mark.asyncio
async def test_temperature_ignored(mock_gateway):
    """Test reports that must not change any sensor."""
    [device] = mock_gateway.configure_dyn_dev(
        {
            dyn_const.CONF_ACTIVE: False,
            dyn_const.CONF_AREA: {
                "1": area_config(PASSIVE),
                "2": {dyn_const.CONF_NO_DEFAULT: True},
                "4": area_config("sometimes"),
            },
        }
    )
    assert await mock_gateway.async_setup_dyn_dev()
    await mock_gateway.check_single_update(None)
    for packet_to_send in [
        # an area without temperature enabled, or an unknown mode
        DynetPacket.report_area_temperature_packet(2, 21.5),
        DynetPacket.report_area_temperature_packet(4, 21.5),
        # an area that isn't configured at all
        DynetPacket.report_area_temperature_packet(3, 21.5),
        # another user preference code
        DynetPacket(
            area=1, command=OpcodeType.REPORT_AREA_TEMP.value, data=[0x0D, 21, 50]
        ),
        # hundredths out of range
        DynetPacket(
            area=1,
            command=OpcodeType.REPORT_AREA_TEMP.value,
            data=[dyn_const.PREFERENCE_TEMPERATURE, 21, 100],
        ),
    ]:
        await mock_gateway.receive(packet_to_send)
        await mock_gateway.check_updates([])
        await mock_gateway.check_notifications(
            [packet_notification(packet_to_send.raw_msg)]
        )
    assert device.temperature is None


def test_temperature_packets():
    """Test the temperature packet builders against captured packets."""
    assert DynetPacket.request_area_temperature_packet(3).raw_msg == list(
        bytes.fromhex("1c030c490000ff8d")
    )
    assert DynetPacket.report_area_temperature_packet(23, 30.35).raw_msg == list(
        bytes.fromhex("1c170c4a1e23ff37")
    )
