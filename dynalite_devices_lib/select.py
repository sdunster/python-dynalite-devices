"""Support for a Dynalite area's presets as a single select."""

from .const import CONF_PRESET_SELECT
from .presets import DynaliteAreaPresetsDevice


class DynaliteAreaPresetSelectDevice(DynaliteAreaPresetsDevice):
    """All the presets of one Dynalite area, as a Home Assistant Select.

    Created for areas with the "select" template, and for "light" areas with
    preset_select. The options are the names of the area's presets, in
    preset order. It
    follows the preset switches of the area: the current option is the
    preset that was last selected, or None if that isn't known.
    """

    @property
    def available(self) -> bool:
        """Return if device is available."""
        return self._bridge.available(CONF_PRESET_SELECT, self._area, True)

    @property
    def name(self) -> str:
        """Return the name of the device."""
        return self._bridge.get_area_name(self._area)

    @property
    def item_name(self) -> str | None:
        """Return no name in a "select" area, as the select stands for all of it."""
        return "Preset" if self._bridge.is_light_area(self._area) else None

    @property
    def category(self) -> str:
        """Return the category of the entity: light, switch, cover or select."""
        return "select"

    @property
    def unique_id(self) -> str:
        """Return the ID of this select."""
        return "dynalite_area_" + str(self._area) + "_preset_select"

    @property
    def presets(self) -> dict[int, str]:
        """Return the option for each preset number, in preset order.

        An option is the preset's name. When two presets in the area share a
        name, their numbers are added so that every option is unique.
        """
        names = {
            preset: self._bridge.get_preset_item_name(self._area, preset)
            for preset in sorted(self._presets)
        }
        counts: dict[str, int] = {}
        for name in names.values():
            counts[name] = counts.get(name, 0) + 1
        return {
            preset: name if counts[name] == 1 else f"{name} ({preset})"
            for preset, name in names.items()
        }

    @property
    def options(self) -> list[str]:
        """Return the options, in preset order."""
        return list(self.presets.values())

    @property
    def current_option(self) -> str | None:
        """Return the selected option, if known."""
        if self._current is None:
            return None
        return self.presets[self._current]

    async def async_select_option(self, option: str) -> None:
        """Select a preset by its option."""
        for preset, name in self.presets.items():
            if name == option:
                await self.async_select_preset(preset)
                return
        raise ValueError(f"{option!r} is not an option of area {self._area}")
