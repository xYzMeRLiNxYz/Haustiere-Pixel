"""Formulare: einmal die Einkaufsliste, dann je Tier und je Termin eins."""

from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, ConfigSubentryFlow, SubentryFlowResult
from homeassistant.core import callback
from homeassistant.helpers import selector as sel
from homeassistant.util import dt as dt_util
import voluptuous as vol

from . import const as c


def _wahl(werte: list[str], schluessel: str, frei: bool = False) -> sel.SelectSelector:
    return sel.SelectSelector(sel.SelectSelectorConfig(options=werte, translation_key=schluessel, mode=sel.SelectSelectorMode.DROPDOWN, custom_value=frei))


def _zahl(von: float, bis: float, einheit: str | None = None, schritt: float | str = 1) -> sel.NumberSelector:
    d = sel.NumberSelectorConfig(min=von, max=bis, step=schritt, mode=sel.NumberSelectorMode.BOX)
    if einheit:
        d["unit_of_measurement"] = einheit
    return sel.NumberSelector(d)


def _entitaet(*bereiche: str) -> sel.EntitySelector:
    return sel.EntitySelector(sel.EntitySelectorConfig(filter=sel.EntityFilterSelectorConfig(domain=list(bereiche))))


ALLGEMEIN = vol.Schema({
    vol.Optional(c.CONF_LISTE): _entitaet("todo"),
    vol.Required(c.CONF_UHR, default=10): _zahl(6, 20, "Uhr"),
})
TIER = vol.Schema({
    vol.Required(c.CONF_NAME): str,
    vol.Required(c.CONF_ART, default="hund"): _wahl(list(c.ARTEN), "art"),
    vol.Optional(c.CONF_QUELLE): _entitaet("input_datetime", "datetime", "sensor", "button", "input_button"),
    vol.Optional(c.CONF_FUTTER): str,
    vol.Required(c.CONF_EINHEIT, default="g"): _wahl(list(c.EINHEITEN), "einheit"),
    vol.Optional(c.CONF_PACKUNG): _zahl(0, 100000, schritt="any"),
    vol.Optional(c.CONF_MENGE): _zahl(0, 10000, schritt="any"),
    vol.Optional(c.CONF_VORRAT): _zahl(0, 1000000, schritt="any"),
    vol.Required(c.CONF_KNAPP, default=7): _zahl(1, 60, "Tage"),
})
FUTTER = (c.CONF_FUTTER, c.CONF_PACKUNG, c.CONF_MENGE)


def _termin(tiere: dict[str, str]) -> vol.Schema:
    return vol.Schema({
        vol.Required(c.CONF_TIER): sel.SelectSelector(sel.SelectSelectorConfig(
            options=[sel.SelectOptionDict(value=k, label=n) for k, n in tiere.items()], mode=sel.SelectSelectorMode.LIST
        )),
        vol.Required(c.CONF_WAS): _wahl(list(c.WAS), "was", frei=True),
        vol.Required(c.CONF_ABSTAND): _zahl(1, 1000),
        vol.Required(c.CONF_ZEIT, default="monate"): _wahl(c.ZEITEN, "zeitraum"),
        vol.Optional(c.CONF_ZULETZT): sel.DateSelector(),
        vol.Optional(c.CONF_FAELLIG): sel.DateSelector(),
        vol.Required(c.CONF_VORHER, default=7): _zahl(0, 90, "Tage"),
    })


def _tier_pruefen(d: dict[str, Any]) -> dict[str, str]:
    d[c.CONF_NAME] = d[c.CONF_NAME].strip()
    if c.CONF_FUTTER in d:
        d[c.CONF_FUTTER] = d[c.CONF_FUTTER].strip()
    if not d[c.CONF_NAME]:
        return {c.CONF_NAME: "name"}
    # Futter ist freiwillig, aber halb ausgefüllt lässt es sich nicht rechnen
    da = [k for k in FUTTER if d.get(k)]
    return {k: "futter_fehlt" for k in FUTTER if not d.get(k)} if da and len(da) < len(FUTTER) else {}


def _termin_pruefen(d: dict[str, Any]) -> dict[str, str]:
    d[c.CONF_WAS] = d[c.CONF_WAS].strip()
    if not d[c.CONF_WAS]:
        return {c.CONF_WAS: "name"}
    if (z := d.get(c.CONF_ZULETZT)) and date.fromisoformat(z) > dt_util.now().date():
        return {c.CONF_ZULETZT: "zukunft"}
    d[c.CONF_NAME] = c.WAS_NAMEN.get(d[c.CONF_WAS], d[c.CONF_WAS])
    return {}


def _stand(d: dict[str, Any]) -> dict[str, Any]:
    return d | {c.CONF_STAND: dt_util.utcnow().isoformat()}


class HaustiereFlow(ConfigFlow, domain=c.DOMAIN):
    """Einkaufsliste und Uhrzeit."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Die Liste ist freiwillig."""
        if user_input is not None:
            return self.async_create_entry(title=c.NAME, data=user_input)
        return self.async_show_form(step_id="user", data_schema=ALLGEMEIN)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Andere Liste oder Uhrzeit."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_and_abort(entry, data=user_input)
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(ALLGEMEIN, entry.data))

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        """Tiere und Termine."""
        return {c.TIER: TierFlow, c.TERMIN: TerminFlow}


class TierFlow(ConfigSubentryFlow):
    """Ein Tier anlegen oder ändern."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Alles auf einer Seite."""
        fehler: dict[str, str] = {}
        if user_input is not None and not (fehler := _tier_pruefen(user_input)):
            return self.async_create_entry(title=user_input[c.CONF_NAME], data=_stand(user_input))
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(TIER, user_input), errors=fehler)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Mit dem Vorrat von jetzt."""
        entry, sub, fehler = self._get_entry(), self._get_reconfigure_subentry(), {}
        if user_input is not None and not (fehler := _tier_pruefen(user_input)):
            return self.async_update_and_abort(entry, sub, title=user_input[c.CONF_NAME], data=_stand(user_input))
        vor = user_input or dict(sub.data) | {c.CONF_NAME: sub.title}
        if user_input is None and (z := getattr(entry, "runtime_data", None)) and (f := z.futter.get(sub.subentry_id)):
            vor[c.CONF_VORRAT] = f.vorrat
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(TIER, vor), errors=fehler)


class TerminFlow(ConfigSubentryFlow):
    """Einen Termin anlegen oder ändern."""

    def _tiere(self) -> dict[str, str]:
        return {k: s.title for k, s in self._get_entry().subentries.items() if s.subentry_type == c.TIER}

    def _titel(self, d: dict[str, Any]) -> str:
        return f"{self._tiere()[d[c.CONF_TIER]]}: {d[c.CONF_NAME]}"

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Erst wenn es ein Tier gibt."""
        if not (tiere := self._tiere()):
            return self.async_abort(reason="kein_tier")
        fehler: dict[str, str] = {}
        if user_input is not None and not (fehler := _termin_pruefen(user_input)):
            return self.async_create_entry(title=self._titel(user_input), data=_stand(user_input))
        vor = user_input or ({c.CONF_TIER: next(iter(tiere))} if len(tiere) == 1 else {})
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(_termin(tiere), vor), errors=fehler)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Mit dem Stand von jetzt."""
        entry, sub, fehler = self._get_entry(), self._get_reconfigure_subentry(), {}
        if user_input is not None and not (fehler := _termin_pruefen(user_input)):
            return self.async_update_and_abort(entry, sub, title=self._titel(user_input), data=_stand(user_input))
        vor = user_input or dict(sub.data)
        if user_input is None and (z := getattr(entry, "runtime_data", None)) and (t := z.termine.get(sub.subentry_id)):
            vor |= {c.CONF_ZULETZT: t.zuletzt and t.zuletzt.isoformat(), c.CONF_FAELLIG: t.fest and t.fest.isoformat()}
        return self.async_show_form(
            step_id="reconfigure", errors=fehler,
            data_schema=self.add_suggested_values_to_schema(_termin(self._tiere()), {k: v for k, v in vor.items() if v is not None}),
        )
