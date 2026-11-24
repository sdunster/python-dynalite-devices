"""Support for Dynalite area sensors."""

from typing import TYPE_CHECKING

from .const import CONF_TEMPERATURE
from .dynalitebase import DynaliteBaseDevice

if TYPE_CHECKING:  # pragma: no cover
    from .dynalite_devices import DynaliteDevices


class DynaliteTemperatureSensorDevice(DynaliteBaseDevice):
    """The temperature reported for a Dynalite area, in degrees Celsius.

    In passive mode it follows the reports panels send on their own when the
    temperature changes, so the last value stays current until a new one
    arrives. In active mode the caller asks for the temperature with
    request_temperature() (e.g. on a schedule), and the replies of all the
    area's panels are averaged.
    """

    def __init__(self, area: int, bridge: "DynaliteDevices", hidden: bool) -> None:
        """Initialize the sensor."""
        self._temperature: float | None = None
        super().__init__(area, bridge, hidden)

    @property
    def available(self) -> bool:
        """Return if device is available."""
        return self._bridge.available(CONF_TEMPERATURE, self._area, True)

    @property
    def name(self) -> str:
        """Return the name of the device."""
        return f"{self.area_name} {self.item_name}"

    @property
    def item_name(self) -> str:
        """Return what is measured, without the name of the area."""
        return "Temperature"

    @property
    def category(self) -> str:
        """Return the category of the entity: light, switch, cover or sensor."""
        return "sensor"

    @property
    def unique_id(self) -> str:
        """Return the ID of this sensor."""
        return "dynalite_area_" + str(self._area) + "_temperature"

    @property
    def temperature(self) -> float | None:
        """Return the last reported temperature, or None if there wasn't one."""
        return self._temperature

    @property
    def temperature_mode(self) -> str | None:
        """Return "passive", "active", or None if the option was turned off."""
        return self._bridge.get_temperature_mode(self._area)

    def request_temperature(self) -> None:
        """Ask the area for its temperature (does nothing while disconnected)."""
        self._bridge.request_area_temperature(self._area)

    def update_temperature(self, temperature: float) -> None:
        """Set the temperature from a report."""
        self._temperature = temperature

    def init_level(self, level: float) -> None:
        """Initialize the temperature, e.g. from the last known state."""
        self._temperature = float(level)
