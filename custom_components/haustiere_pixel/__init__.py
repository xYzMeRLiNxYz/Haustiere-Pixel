"""Haustiere Pixel: Gesundheitstermine und Futtervorrat."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_TIER, TERMIN
from .zentrale import TierEntry, Zentrale, ablage

PLATFORMS = [Platform.BUTTON, Platform.DATE, Platform.EVENT, Platform.NUMBER, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: TierEntry) -> bool:
    """Einrichten."""
    # Wurde ein Tier gelöscht, gehen seine Termine mit
    for k, s in list(entry.subentries.items()):
        if s.subentry_type == TERMIN and s.data[CONF_TIER] not in entry.subentries:
            hass.config_entries.async_remove_subentry(entry, k)
    # Termine hängen am Gerät des Tieres, deshalb räumt HA ihre Entitäten nicht selbst weg
    reg = er.async_get(hass)
    for e in er.async_entries_for_config_entry(reg, entry.entry_id):
        if e.unique_id.split("_")[0] not in entry.subentries:
            reg.async_remove(e.entity_id)
    z = Zentrale(hass, entry)
    await z.starten()
    entry.runtime_data = z
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    z.melden()
    entry.async_on_unload(entry.add_update_listener(_neu_laden))
    return True


async def _neu_laden(hass: HomeAssistant, entry: TierEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: TierEntry) -> bool:
    """Abmelden."""
    if ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.beenden()
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: TierEntry) -> None:
    """Beim Löschen auch den Stand entfernen."""
    await ablage(hass, entry.entry_id).async_remove()
