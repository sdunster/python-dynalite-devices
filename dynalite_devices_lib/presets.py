"""Tracking which preset of a Dynalite area is selected."""

from typing import TYPE_CHECKING, Dict, Optional

from .dynalitebase import DynaliteBaseDevice
from .switch import DynalitePresetSwitchDevice

if TYPE_CHECKING:  # pragma: no cover
    from .dynalite_devices import DynaliteDevices


class DynaliteAreaPresetsDevice(DynaliteBaseDevice):
    """A device that follows which of its area's presets is selected.

    It follows the area's preset switches: the current preset is the one
    that was last selected, or None if that isn't known.
    """

    def __init__(self, area: int, bridge: "DynaliteDevices", hidden: bool) -> None:
        """Initialize the device."""
        self._presets: Dict[int, DynalitePresetSwitchDevice] = {}
        self._current: Optional[int] = None
        super().__init__(area, bridge, hidden)

    def has_preset(self, preset: int) -> bool:
        """Return whether a preset is followed."""
        return preset in self._presets

    def add_preset(self, preset: int, device: DynalitePresetSwitchDevice) -> None:
        """Follow a preset of the area."""
        self._presets[preset] = device
        device.add_listener(self.listener)
        if device.is_on:
            self._current = preset

    @property
    def current_preset(self) -> Optional[int]:
        """Return the number of the selected preset, if known."""
        return self._current

    async def async_select_preset(self, preset: int) -> None:
        """Select a preset by number."""
        if preset not in self._presets:
            raise ValueError(f"Preset {preset} is not an option of area {self._area}")
        await self._presets[preset].async_turn_on()

    def listener(self, device: DynaliteBaseDevice, stop_fade: bool) -> None:
        """Follow a change in one of the preset switches."""
        # pylint: disable=unused-argument
        assert isinstance(device, DynalitePresetSwitchDevice)
        preset = device.preset
        if device.is_on:  # listeners only hear about changes
            self._current = preset
        elif self._current == preset:
            self._current = None
        else:
            return
        self._bridge.update_device(self)

    def init_level(self, level):
        """Initialize to a preset number."""
        for preset, device in self._presets.items():
            device.init_level(preset == level)
        self._current = level if level in self._presets else None
