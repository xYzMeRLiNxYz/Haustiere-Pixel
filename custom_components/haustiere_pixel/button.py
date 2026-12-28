"""Abhaken und auffüllen."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_TIER
from .entity import TerminEntity, TierEntity
from .zentrale import TierEntry


async def async_setup_entry(hass: HomeAssistant, entry: TierEntry, hinzu: AddConfigEntryEntitiesCallback) -> None:
    """Anlegen."""
    z = entry.runtime_data
    for k in z.futter:
        hinzu([Packung(z, k, "packung")], config_subentry_id=k)
    for k, p in z.plan.items():
        hinzu([Erledigt(z, k, "erledigt")], config_subentry_id=p[CONF_TIER])


class Packung(TierEntity, ButtonEntity):
    """Neue Packung dazu."""

    bereich = "button"
    _attr_icon = "mdi:package-variant-plus"

    async def async_press(self) -> None:
        """Auffüllen."""
        self.z.vorrat_setzen(self.tier, self.z.futter[self.tier].packung, dazu=True)


class Erledigt(TerminEntity, ButtonEntity):
    """Heute gemacht."""

    bereich = "button"

    async def async_press(self) -> None:
        """Abhaken."""
        self.z.erledigt(self.termin)
