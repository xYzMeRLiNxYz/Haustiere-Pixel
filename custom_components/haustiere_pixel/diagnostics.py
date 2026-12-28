"""Diagnose zum Herunterladen. Namen stehen nicht drin."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import CONF_FUTTER, CONF_NAME, CONF_QUELLE, CONF_TIER, CONF_WAS, WAS
from .rechnen import speichern
from .zentrale import TierEntry, fuetterung

GEHEIM = {CONF_NAME, CONF_FUTTER}

NICHT_GELADEN = {"hinweis": "Die Integration ist gerade nicht geladen."}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: TierEntry) -> dict[str, Any]:
    """Alles, was man zur Fehlersuche braucht."""
    raus: dict[str, Any] = {
        "zeit": dt_util.now().isoformat(),
        "allgemein": dict(entry.data),
        "eintraege": {k: {"typ": s.subentry_type} | async_redact_data(dict(s.data), GEHEIM) for k, s in entry.subentries.items()},
    }
    for e in raus["eintraege"].values():
        if CONF_WAS in e and e[CONF_WAS] not in WAS:
            e[CONF_WAS] = "eigener Name"
    if (z := getattr(entry, "runtime_data", None)) is None:
        return raus | NICHT_GELADEN
    quellen = {}
    for k, d in z.tiere.items():
        if e := d.get(CONF_QUELLE):
            s = hass.states.get(e)
            brauchbar, wann = fuetterung(s)
            quellen[k] = {"zustand": s.state if s else None, "brauchbar": brauchbar, "gelesen": wann and wann.isoformat()}
    return raus | {
        "status": {k: z.status(k) for k in z.tiere},
        "fuetterung": quellen,
        "termine": {
            k: speichern(t) | {"tier": z.plan[k][CONF_TIER], "status": t.status(z.heute), "tage": t.tage(z.heute)} for k, t in z.termine.items()
        },
        "futter": {k: speichern(f) | {"reicht_tage": f.reicht()} for k, f in z.futter.items()},
    }
