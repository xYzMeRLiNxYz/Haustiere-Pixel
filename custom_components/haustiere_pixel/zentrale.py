"""Führt Buch über Termine und Futter."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
import logging
from typing import Any

from homeassistant.components.todo import DOMAIN as TODO, TodoListEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CoreState, Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_state_change_event, async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
import voluptuous as vol

from . import const as c
from .rechnen import Futter, Termin, speichern, tag

_LOGGER = logging.getLogger(__name__)
BIS_UHR = 21
WARTEN = 15

type TierEntry = ConfigEntry[Zentrale]


def ablage(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Wo der Stand liegt."""
    return Store(hass, 1, f"{c.DOMAIN}.{entry_id}", private=True)


def fuetterung(s: State | None) -> tuple[bool, datetime | None]:
    """(brauchbar?, Zeitpunkt). Mitternacht genau heißt bei Datum-Helfern: noch nie eingetragen."""
    if s is None or s.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        return False, None
    z = dt_util.parse_datetime(s.state)
    if z is None:
        return False, None
    z = dt_util.as_local(z) if z.tzinfo else z.replace(tzinfo=dt_util.get_default_time_zone())
    if s.domain == "input_datetime" and (z.hour, z.minute, z.second) == (0, 0, 0):
        return True, None
    return True, z.replace(microsecond=0)


class Zentrale:
    """Eine je Einrichtung."""

    def __init__(self, hass: HomeAssistant, entry: TierEntry) -> None:
        """Tiere und Termine aus den Formularen."""
        self.hass, self.entry = hass, entry
        self._ablage = ablage(hass, entry.entry_id)
        self.tiere = {k: dict(s.data) | {c.CONF_NAME: s.title} for k, s in entry.subentries.items() if s.subentry_type == c.TIER}
        self.plan = {
            k: dict(s.data) for k, s in entry.subentries.items() if s.subentry_type == c.TERMIN and s.data[c.CONF_TIER] in self.tiere
        }
        self.termine: dict[str, Termin] = {}
        self.futter: dict[str, Futter] = {}
        self._hoerer: dict[str, list[Callable[[str | None, dict[str, Any]], None]]] = {}
        self._kauft: set[str] = set()

    @property
    def heute(self) -> date:
        """Heute hier."""
        return dt_util.now().date()

    async def starten(self) -> None:
        """Alten Stand holen und zuhören."""
        alt = await self._ablage.async_load() or {}
        for k, d in self.plan.items():
            s, a = d[c.CONF_STAND], alt.get("termine", {}).get(k, {})
            t = Termin(int(d[c.CONF_ABSTAND]), d[c.CONF_ZEIT], int(d[c.CONF_VORHER]), tag(d.get(c.CONF_ZULETZT)), tag(d.get(c.CONF_FAELLIG)))
            if a.get("stand") == s:
                t.zuletzt, t.fest, t.gemeldet = tag(a["zuletzt"]), tag(a["fest"]), a["gemeldet"]
            self.termine[k] = t
        for k, d in self.tiere.items():
            if not d.get(c.CONF_MENGE):
                continue
            s, a = d[c.CONF_STAND], alt.get("futter", {}).get(k, {})
            f = Futter(d[c.CONF_MENGE], d[c.CONF_PACKUNG], d.get(c.CONF_VORRAT) or 0.0)
            gueltig, z = fuetterung(self._quelle(k))
            if a.get("quelle") == d.get(c.CONF_QUELLE) and a:
                f.seit, f.letzte, f.tage = a["seit"], a["letzte"], a["tage"]
                if a.get("stand") == s:
                    f.vorrat, f.bestellt = a["vorrat"], a["bestellt"]
                else:
                    # Neu eingetragener Vorrat: Was heute schon gefüttert ist, steckt da schon drin
                    f.tage = dict.fromkeys(f.tage, 0.0)
            else:
                f.seit = self.heute.isoformat()
                f.letzte = z.isoformat(timespec="seconds") if z else None
                if f.letzte:
                    f.tage[f.letzte[:10]] = 0.0
            self.futter[k] = f
            if gueltig:
                f.gefuettert(z)
        quellen = {d[c.CONF_QUELLE] for d in self.tiere.values() if d.get(c.CONF_QUELLE)}
        ab = self.entry.async_on_unload
        ab(async_track_state_change_event(self.hass, list(quellen), self._gefuettert))
        ab(async_track_time_change(self.hass, self._stunde, minute=0, second=5))
        await self._sichern()

    @callback
    def melden(self) -> None:
        """Kurz nach dem Start zum ersten Mal, danach stündlich."""
        self.entry.async_on_unload(async_at_started(self.hass, self._nach_start))

    async def beenden(self) -> None:
        """Stand sichern."""
        await self._sichern()

    async def _sichern(self) -> None:
        await self._ablage.async_save({
            "termine": {k: speichern(t) | {"stand": self.plan[k][c.CONF_STAND]} for k, t in self.termine.items()},
            "futter": {
                k: speichern(f) | {"stand": self.tiere[k][c.CONF_STAND], "quelle": self.tiere[k].get(c.CONF_QUELLE)} for k, f in self.futter.items()
            },
        })

    def _quelle(self, tier: str) -> State | None:
        return self.hass.states.get(e) if (e := self.tiere[tier].get(c.CONF_QUELLE)) else None

    # ---- Zuhören

    @callback
    def zuhoeren(self, tier: str, wer: Callable[[str | None, dict[str, Any]], None]) -> Callable[[], None]:
        """Bei Änderungen (None) und Meldungen Bescheid bekommen."""
        self._hoerer.setdefault(tier, []).append(wer)
        return lambda: self._hoerer[tier].remove(wer)

    @callback
    def _bescheid(self, tier: str, art: str | None = None, daten: dict[str, Any] | None = None) -> None:
        for wer in list(self._hoerer.get(tier, [])):
            wer(art, daten or {})

    @callback
    def _geaendert(self, tier: str) -> None:
        """Speichern, anzeigen, Vorrat prüfen."""
        self.entry.async_create_task(self.hass, self._sichern(), "sichern")
        self._bescheid(tier)
        self._knapp(tier)

    @callback
    def _gefuettert(self, ereignis: Event[EventStateChangedData]) -> None:
        gueltig, z = fuetterung(ereignis.data["new_state"])
        if not gueltig:
            return
        for k, d in self.tiere.items():
            if d.get(c.CONF_QUELLE) == ereignis.data["entity_id"]:
                if k in self.futter:
                    self.futter[k].gefuettert(z)
                self._geaendert(k)

    @callback
    def _stunde(self, jetzt: datetime) -> None:
        self._pruefen()

    @callback
    def _nach_start(self, hass: HomeAssistant) -> None:
        # HA legt die Entitäten erst nach dem Einrichten an, so lange hört noch niemand zu
        self.entry.async_on_unload(async_call_later(hass, WARTEN, self._stunde))

    # ---- Bedienen

    @callback
    def erledigt(self, termin: str, am: date | None = None) -> None:
        """Abhaken oder Datum ändern."""
        self.termine[termin].erledigt(am or self.heute)
        self._geaendert(self.plan[termin][c.CONF_TIER])

    @callback
    def vorrat_setzen(self, tier: str, menge: float, dazu: bool = False) -> None:
        """Nachgezählt, oder neue Packung."""
        f = self.futter[tier]
        f.vorrat = round(menge + (f.vorrat if dazu else 0), 3)
        self._geaendert(tier)

    # ---- Melden

    @callback
    def _pruefen(self) -> None:
        """Stündlich, damit nach einem Neustart nichts verloren geht. Nachts ist Ruhe."""
        stunde = dt_util.now().hour
        melden = int(self.entry.data.get(c.CONF_UHR, 10)) <= stunde < BIS_UHR and self.hass.state is CoreState.running
        for k, t in self.termine.items():
            p = self.plan[k]
            # Beim Neuladen hört kurz niemand zu, dann erst beim nächsten Mal abhaken
            if melden and self._hoerer.get(p[c.CONF_TIER]) and (art := t.melden(self.heute)):
                self._bescheid(p[c.CONF_TIER], art, {
                    "tier": self.tiere[p[c.CONF_TIER]][c.CONF_NAME], "termin": p[c.CONF_NAME], "faellig": t.faellig.isoformat(),
                    "tage": t.tage(self.heute), "knopf": self.knopf(k),
                })
        for k in self.tiere:
            self._bescheid(k)
            if melden:
                self._knapp(k)
        self.entry.async_create_task(self.hass, self._sichern(), "sichern")

    @callback
    def _knapp(self, tier: str) -> None:
        f, d = self.futter.get(tier), self.tiere[tier]
        if f is None or not self._hoerer.get(tier) or self.hass.state is not CoreState.running:
            return
        if f.reicht() > d[c.CONF_KNAPP]:
            f.bestellt = False
        elif not f.bestellt and tier not in self._kauft:
            self._kauft.add(tier)
            self.entry.async_create_task(self.hass, self._einkaufen(tier), "einkaufen")

    async def _einkaufen(self, tier: str) -> None:
        """Einmal je Engpass auf die Liste, dann melden. Klappt es nicht, wird es stündlich neu versucht."""
        f, d, liste = self.futter[tier], self.tiere[tier], self.entry.data.get(c.CONF_LISTE)
        try:
            auf_liste = await self._auf_liste(liste, d) if liste else False
        except (HomeAssistantError, vol.Invalid) as err:
            _LOGGER.warning("„%s“ kam nicht auf die Einkaufsliste %s: %s", d[c.CONF_FUTTER], liste, err or type(err).__name__)
            return
        finally:
            self._kauft.discard(tier)
        f.bestellt = True
        await self._sichern()
        self._bescheid(tier, "futter_knapp", {
            "tier": d[c.CONF_NAME], "futter": d[c.CONF_FUTTER], "reicht_tage": f.reicht(), "auf_liste": auf_liste,
        })
        self._bescheid(tier)

    async def _auf_liste(self, liste: str, d: dict[str, Any]) -> bool:
        s = self.hass.states.get(liste)
        if s is None or s.state == STATE_UNAVAILABLE:
            raise HomeAssistantError("die Liste ist nicht erreichbar")
        ziel = {ATTR_ENTITY_ID: liste}
        da = await self.hass.services.async_call(TODO, "get_items", {"status": ["needs_action"]}, target=ziel, blocking=True, return_response=True)
        name = d[c.CONF_FUTTER]
        if any(str(x.get("summary", "")).casefold() == name.casefold() for x in da.get(liste, {}).get("items", [])):
            return True
        daten = {"item": name}
        if s.attributes.get("supported_features", 0) & TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM:
            daten["description"] = f"für {d[c.CONF_NAME]}"
        await self.hass.services.async_call(TODO, "add_item", daten, target=ziel, blocking=True)
        return True

    # ---- Anzeigen

    def knopf(self, termin: str) -> str | None:
        """Der Knopf „Erledigt“, für Automationen und die Kachel."""


        return er.async_get(self.hass).async_get_entity_id("button", c.DOMAIN, f"{termin}_erledigt")

    def zuletzt(self, tier: str) -> datetime | None:
        """Letzte Fütterung."""
        return fuetterung(self._quelle(tier))[1]

    def status(self, tier: str) -> str:
        """Das Dringendste zählt."""
        alle = {t.status(self.heute) for k, t in self.termine.items() if self.plan[k][c.CONF_TIER] == tier}
        f = self.futter.get(tier)
        if alle & {"faellig", "ueberfaellig"} or (f and f.reicht() < 1):
            return "faellig"
        return "bald" if "bald" in alle or (f and f.reicht() <= self.tiere[tier][c.CONF_KNAPP]) else "gut"

    def bild(self, tier: str) -> dict[str, Any]:
        """Alles für die Kachel."""
        d, f, h = self.tiere[tier], self.futter.get(tier), self.heute
        reg = {"vorrat": ("number", "vorrat"), "packung": ("button", "packung")}


        r = er.async_get(self.hass)
        z = self.zuletzt(tier)
        liste = [
            {"name": self.plan[k][c.CONF_NAME], "was": self.plan[k][c.CONF_WAS], "status": t.status(h), "tage": t.tage(h),
             "faellig": t.faellig and t.faellig.isoformat(), "zuletzt": t.zuletzt and t.zuletzt.isoformat(), "knopf": self.knopf(k)}
            for k, t in self.termine.items() if self.plan[k][c.CONF_TIER] == tier
        ]
        return {
            "art": d[c.CONF_ART], "name": d[c.CONF_NAME], "gefuettert": z and z.isoformat(), "quelle": d.get(c.CONF_QUELLE),
            "termine": sorted(liste, key=lambda x: (x["tage"] is None, x["tage"] or 0)),
            "futter": f and {
                "name": d[c.CONF_FUTTER], "vorrat": f.vorrat, "einheit": c.EINHEITEN[d[c.CONF_EINHEIT]], "packung": f.packung, "menge": f.menge,
                "reicht": f.reicht(), "knapp": f.reicht() <= d[c.CONF_KNAPP], "auf_liste": f.bestellt and bool(self.entry.data.get(c.CONF_LISTE)),
            } | {f"{n}_id": r.async_get_entity_id(b, c.DOMAIN, f"{tier}_{s}") for n, (b, s) in reg.items()},
        }
