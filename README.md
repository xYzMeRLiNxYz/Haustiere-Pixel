# Haustiere Pixel 1.1.0

Behält Gesundheitstermine und Futtervorrat deiner Tiere im Blick. Läuft komplett lokal und braucht keine Zusatzpakete.

## Einbauen
1. Im Marketplace (früher HACS) `https://github.com/xYzMeRLiNxYz/Haustiere-Pixel` als eigenes Repository hinzufügen, Kategorie Integration, und herunterladen.
   Von Hand geht es auch: Ordner `haustiere_pixel` nach `/config/custom_components/` kopieren.
2. Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → „Haustiere Pixel“.
4. Erst „Tier hinzufügen“, danach je Impfung, Wurmkur und so weiter „Termin hinzufügen“.

## Gut zu wissen
- **Abstände:** Es gibt absichtlich keine Vorgaben. Bitte nach Impfpass, Packungsbeilage oder Tierarzt eintragen.
- **Nächster Termin steht schon fest?** Zum Beispiel „gültig bis“ aus dem Impfpass eintragen. Er gilt, bis du ihn abhakst, danach zählt der Abstand.
- **Futter:** Je Tag mit Fütterung geht eine Tagesmenge weg, egal wie oft am Tag eingetragen wird. Nimmst du eine Fütterung zurück, ist das Futter wieder da.
  Tage ohne Eintrag zählen nicht mit. Stimmt der Vorrat nicht mehr, einfach bei „Futtervorrat“ die echte Menge eintragen.
- **Einkaufsliste:** Wird es knapp, kommt das Futter einmal drauf, außer es steht schon da. „Neue Packung“ füllt den Vorrat auf.
- **Tier gelöscht:** Seine Termine werden mit gelöscht.

## Für Automationen
`event.haustier_<name>_meldung` mit `termin_bald`, `termin_faellig`, `termin_ueberfaellig` (danach jede Woche) und `futter_knapp`.
Bei Terminen stehen `tier`, `termin`, `faellig`, `tage` und `knopf` (der Knopf zum Abhaken) dabei, beim Futter `tier`, `futter`, `reicht_tage` und `auf_liste`.

## Fehlersuche
Bei der Integration unter ⋮ „Diagnose herunterladen“. Drin stehen Einstellungen und Stand, aber keine Namen.

## Lizenz
MIT, siehe `LICENSE`.
