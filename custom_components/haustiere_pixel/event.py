"""Meldungen, zum Beispiel für einen Push."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import MELDUNGEN
from .entity import TierEntity
from .zentrale import TierEntry


async def async_setup_entry(hass: HomeAssistant, entry: TierEntry, hinzu: AddConfigEntryEntitiesCallback) -> None:
    """Anlegen."""
    z = entry.runtime_data
    for k in z.tiere:
        hinzu([Meldung(z, k, "meldung")], config_subentry_id=k)


class Meldung(TierEntity, EventEntity):
    """Termin steht an, Futter wird knapp."""

    bereich = "event"
    _attr_icon = "mdi:bell-ring-outline"
    _attr_event_types = MELDUNGEN

    @callback
    def _los(self, art: str | None, daten: dict[str, Any]) -> None:
        if art is not None:
            self._trigger_event(art, daten)
            self.async_write_ha_state()
