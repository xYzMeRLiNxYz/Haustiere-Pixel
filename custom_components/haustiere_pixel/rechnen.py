"""Rechnen ohne Home Assistant: Termine und Futterbuch."""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from math import floor
from typing import Any


def weiter(von: date, abstand: int, zeit: str) -> date:
    """Nächster Termin. Der 31. rutscht in kurzen Monaten auf den letzten Tag."""
    if zeit in ("tage", "wochen"):
        return von + timedelta(days=abstand * (7 if zeit == "wochen" else 1))
    m = von.year * 12 + von.month - 1 + abstand * (12 if zeit == "jahre" else 1)
    jahr, monat = m // 12, m % 12 + 1
    return date(jahr, monat, min(von.day, monthrange(jahr, monat)[1]))


@dataclass
class Termin:
    """Etwas, das regelmäßig wiederkommt."""

    abstand: int
    zeit: str
    vorher: int
    zuletzt: date | None = None
    fest: date | None = None  # vorgegebener nächster Termin, gilt bis „Erledigt“
    gemeldet: int = 0

    @property
    def faellig(self) -> date | None:
        """Wann wieder?"""
        return self.fest or (weiter(self.zuletzt, self.abstand, self.zeit) if self.zuletzt else None)

    def tage(self, heute: date) -> int | None:
        """Tage bis dahin, negativ wenn drüber."""
        return (f - heute).days if (f := self.faellig) else None

    def status(self, heute: date) -> str:
        """Offen heißt: noch kein Datum eingetragen."""
        t = self.tage(heute)
        return "offen" if t is None else "ueberfaellig" if t < 0 else "faellig" if t == 0 else "bald" if t <= self.vorher else "gut"

    def erledigt(self, am: date) -> None:
        """Abhaken, der nächste Termin steht damit fest."""
        self.zuletzt, self.fest, self.gemeldet = am, None, 0

    def melden(self, heute: date) -> str | None:
        """Jede Stufe einmal: bald, am Tag, danach jede Woche."""
        s = self.status(heute)
        stufe = {"bald": 1, "faellig": 2}.get(s, 0)
        if s == "ueberfaellig":
            # Der erste Hinweis zählt für die ganze Woche danach
            stufe = 2 + -self.tage(heute) // 7  # type: ignore[operator]
        if stufe <= self.gemeldet:
            if stufe == 0:
                self.gemeldet = 0
            return None
        self.gemeldet = stufe
        return f"termin_{s}"


@dataclass
class Futter:
    """Vorrat. Je Tag mit Fütterung geht eine Tagesmenge weg."""

    menge: float
    packung: float
    vorrat: float = 0.0
    seit: str = ""  # erster Tag, der zählt
    letzte: str | None = None  # letzte gesehene Fütterung
    tage: dict[str, float] = field(default_factory=dict)  # Tag -> abgezogen
    bestellt: bool = False

    def reicht(self) -> int:
        """Für so viele weitere Tage."""
        return floor(self.vorrat / self.menge + 1e-9) if self.menge > 0 else 0

    def gefuettert(self, neu: datetime | None) -> bool:
        """Neue, geänderte oder zurückgenommene Fütterung. True, wenn sich etwas geändert hat."""
        n, alt = neu.isoformat(timespec="seconds") if neu else None, self.letzte
        if n == alt:
            return False
        self.letzte = n
        tag = n[:10] if n else None
        # Zurückgenommen oder auf einen früheren Tag gestellt: das Futter ist wieder da
        if alt and alt[:10] != tag and (n is None or n < alt):
            self.vorrat += self.tage.pop(alt[:10], 0.0)
        if tag and tag >= self.seit and tag not in self.tage:
            ab = min(self.vorrat, self.menge)
            self.vorrat -= ab
            self.tage[tag] = ab
            for t in sorted(self.tage)[:-14]:
                del self.tage[t]
        self.vorrat = round(self.vorrat, 3)
        return True


def speichern(x: Termin | Futter) -> dict[str, Any]:
    """Nur was sich im Betrieb ändert."""
    if isinstance(x, Termin):
        return {"zuletzt": x.zuletzt and x.zuletzt.isoformat(), "fest": x.fest and x.fest.isoformat(), "gemeldet": x.gemeldet}
    return {k: getattr(x, k) for k in ("vorrat", "seit", "letzte", "tage", "bestellt")}


def tag(x: Any) -> date | None:
    """Datum aus Text."""
    try:
        return date.fromisoformat(str(x)[:10]) if x else None
    except ValueError:
        return None
