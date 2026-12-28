"""Gemeinsames aller Entitäten."""

from __future__ import annotations

from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.util import slugify

from .const import CONF_ART, CONF_NAME, CONF_TIER, CONF_WAS, DOMAIN, NAME, WAS
from .zentrale import Zentrale


class TierEntity(Entity):
    """Hängt an einem Tier."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    bereich: str

    def __init__(self, z: Zentrale, tier: str, schluessel: str) -> None:
        """Name und Kennung."""
        self.z, self.tier = z, tier
        d = z.tiere[tier]
        self.entity_id = f"{self.bereich}.haustier_{slugify(d[CONF_NAME])}_{schluessel}"
        self._attr_translation_key = schluessel
        self._attr_unique_id = f"{tier}_{schluessel}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, tier)}, name=d[CONF_NAME], manufacturer=NAME, model=d[CONF_ART].capitalize())

    async def async_added_to_hass(self) -> None:
        """Zuhören."""
        await super().async_added_to_hass()
        self.async_on_remove(self.z.zuhoeren(self.tier, self._los))

    @callback
    def _los(self, art: str | None, daten: dict[str, Any]) -> None:
        if art is None:
            self.async_write_ha_state()


class TerminEntity(TierEntity):
    """Ein Termin, hängt am Gerät des Tieres."""

    def __init__(self, z: Zentrale, termin: str, schluessel: str) -> None:
        """Name kommt vom Termin."""
        p = z.plan[termin]
        super().__init__(z, p[CONF_TIER], schluessel)
        self.termin = termin
        self.entity_id = f"{self.bereich}.haustier_{slugify(z.tiere[p[CONF_TIER]][CONF_NAME])}_{slugify(p[CONF_NAME])}_{schluessel}"
        self._attr_unique_id = f"{termin}_{schluessel}"
        self._attr_translation_placeholders = {"termin": p[CONF_NAME]}
        self._attr_icon = WAS.get(p[CONF_WAS], "mdi:calendar-heart")
