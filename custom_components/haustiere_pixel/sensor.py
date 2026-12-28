"""Was man sieht."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ARTEN, CONF_ART, CONF_QUELLE, CONF_TIER
from .entity import TerminEntity, TierEntity
from .zentrale import TierEntry


async def async_setup_entry(hass: HomeAssistant, entry: TierEntry, hinzu: AddConfigEntryEntitiesCallback) -> None:
    """Anlegen."""
    z = entry.runtime_data
    for k, d in z.tiere.items():
        neu: list[SensorEntity] = [Status(z, k, "status")]
        if k in z.futter:
            neu.append(Reicht(z, k, "futter_reicht"))
        if d.get(CONF_QUELLE):
            neu.append(Gefuettert(z, k, "gefuettert"))
        hinzu(neu, config_subentry_id=k)
    for k, p in z.plan.items():
        hinzu([Faellig(z, k, "faellig")], config_subentry_id=p[CONF_TIER])


class Status(TierEntity, SensorEntity):
    """Das Dringendste, dazu alles für die Kachel."""

    bereich = "sensor"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["gut", "bald", "faellig"]
    _unrecorded_attributes = frozenset({"termine", "futter", "art", "name", "quelle", "gefuettert"})

    @property
    def icon(self) -> str:
        """Hund oder Katze."""
        return ARTEN[self.z.tiere[self.tier][CONF_ART]]

    @property
    def native_value(self) -> str:
        """Stand."""
        return self.z.status(self.tier)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Für die Kachel."""
        return self.z.bild(self.tier)


class Reicht(TierEntity, SensorEntity):
    """Tage."""

    bereich = "sensor"
    _attr_icon = "mdi:food-drumstick-outline"
    _attr_native_unit_of_measurement = UnitOfTime.DAYS

    @property
    def native_value(self) -> int:
        """So lange noch."""
        return self.z.futter[self.tier].reicht()


class Gefuettert(TierEntity, SensorEntity):
    """Letzte Fütterung."""

    bereich = "sensor"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:bowl-mix-outline"

    @property
    def native_value(self) -> datetime | None:
        """Zeitpunkt."""
        return self.z.zuletzt(self.tier)


class Faellig(TerminEntity, SensorEntity):
    """Nächster Termin."""

    bereich = "sensor"
    _attr_device_class = SensorDeviceClass.DATE
    _unrecorded_attributes = frozenset({"tage"})

    @property
    def native_value(self) -> date | None:
        """Datum."""
        return self.z.termine[self.termin].faellig

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Wie dringend?"""
        t = self.z.termine[self.termin]
        return {"status": t.status(self.z.heute), "tage": t.tage(self.z.heute)}
