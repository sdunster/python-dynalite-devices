"""Support for a Dynalite lighting area's presets as scenes."""

from typing import TYPE_CHECKING

from .const import CONF_PRESET_SCENES
from .dynalitebase import DynaliteBaseDevice
from .switch import DynalitePresetSwitchDevice

if TYPE_CHECKING:  # pragma: no cover
    from .dynalite_devices import DynaliteDevices


class DynalitePresetSceneDevice(DynaliteBaseDevice):
    """A named preset of a lighting area, as a scene that recalls it.

    Created for "light" areas unless preset_scenes is false, for each preset
    with a name of its own other than the on and off presets (the area's
    light covers those).
    """

    def __init__(
        self,
        area: int,
        preset: int,
        preset_device: DynalitePresetSwitchDevice,
        bridge: "DynaliteDevices",
    ) -> None:
        """Initialize the scene."""
        self._preset = preset
        self._preset_device = preset_device
        super().__init__(area, bridge, False)

    @property
    def available(self) -> bool:
        """Return if the scene is available."""
        return self._bridge.available(CONF_PRESET_SCENES, self._area, self._preset)

    @property
    def name(self) -> str:
        """Return the name of the scene: the area's and the preset's."""
        return self._bridge.get_preset_name(self._area, self._preset)

    @property
    def item_name(self) -> str:
        """Return the name of the preset, without its area."""
        return self._bridge.get_preset_item_name(self._area, self._preset)

    @property
    def category(self) -> str:
        """Return the category of the entity: light, switch, cover or scene."""
        return "scene"

    @property
    def unique_id(self) -> str:
        """Return the ID of this scene."""
        return f"dynalite_area_{self._area}_preset_{self._preset}_scene"

    @property
    def preset(self) -> int:
        """Return the preset that the scene recalls."""
        return self._preset

    async def async_activate(self) -> None:
        """Recall the preset."""
        await self._preset_device.async_turn_on()

    def init_level(self, level):
        """Scenes have no level to restore."""
