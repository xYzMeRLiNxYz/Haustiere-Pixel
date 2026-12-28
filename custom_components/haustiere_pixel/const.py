"""Feste Werte."""

DOMAIN = "haustiere_pixel"
NAME = "Haustiere Pixel"
TIER = "tier"
TERMIN = "termin"

CONF_LISTE = "einkaufsliste"
CONF_UHR = "melden_ab"

CONF_NAME = "name"
CONF_ART = "art"
CONF_QUELLE = "fuetterung"
CONF_FUTTER = "futter"
CONF_EINHEIT = "einheit"
CONF_PACKUNG = "packung"
CONF_MENGE = "tagesmenge"
CONF_VORRAT = "vorrat"
CONF_KNAPP = "knapp_tage"

CONF_TIER = "tier"
CONF_WAS = "was"
CONF_ABSTAND = "abstand"
CONF_ZEIT = "zeitraum"
CONF_ZULETZT = "zuletzt"
CONF_FAELLIG = "faellig"
CONF_VORHER = "vorher_tage"
# Wann das Formular gespeichert wurde. Nur dann gelten die Werte daraus, sonst zählt der laufende Stand.
CONF_STAND = "stand"

ARTEN = {"hund": "mdi:dog", "katze": "mdi:cat", "sonstiges": "mdi:paw"}
EINHEITEN = {"g": "g", "stueck": "Stück"}
ZEITEN = ["tage", "wochen", "monate", "jahre"]
WAS = {"impfung": "mdi:needle", "wurmkur": "mdi:pill", "zeckenschutz": "mdi:bug-outline", "tierarzt": "mdi:stethoscope"}
WAS_NAMEN = {"impfung": "Impfung", "wurmkur": "Wurmkur", "zeckenschutz": "Zeckenschutz", "tierarzt": "Tierarzt"}

MELDUNGEN = ["termin_bald", "termin_faellig", "termin_ueberfaellig", "futter_knapp"]
