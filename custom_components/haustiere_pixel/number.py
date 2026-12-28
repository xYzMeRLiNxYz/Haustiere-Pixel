"""Vorrat, von Hand änderbar."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_EINHEIT, EINHEITEN
from .entity import TierEntity
from .zentrale import TierEntry, Zentrale


async def async_setup_entry(hass: HomeAssistant, entry: TierEntry, hinzu: AddConfigEntryEntitiesCallback) -> None:
    """Anlegen."""
    z = entry.runtime_data
    for k in z.futter:
        hinzu([Vorrat(z, k, "vorrat")], config_subentry_id=k)


class Vorrat(TierEntity, NumberEntity):
    """Was noch da ist."""

    bereich = "number"
    _attr_icon = "mdi:sack"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 1000000

    def __init__(self, z: Zentrale, tier: str, schluessel: str) -> None:
        """Einheit aus dem Formular."""
        super().__init__(z, tier, schluessel)
        e = z.tiere[tier][CONF_EINHEIT]
        self._attr_native_unit_of_measurement = EINHEITEN[e]
        self._attr_native_step = 1 if e == "g" else 0.25

    @property
    def native_value(self) -> float:
        """Menge."""
        return self.z.futter[self.tier].vorrat

    async def async_set_native_value(self, value: float) -> None:
        """Nachgezählt."""
        self.z.vorrat_setzen(self.tier, value)
