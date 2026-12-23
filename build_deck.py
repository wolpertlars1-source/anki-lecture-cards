#!/usr/bin/env python3
"""
Baut EIN Gesamt-Anki-Deck "Management & Corporate Governance" aus allen
Kartendateien in karten/ (eine JSON-Datei pro Vorlesung).

Stabile IDs: Deck-ID, Notiztyp-ID und Note-GUIDs (aus VL-Nummer + Frage)
sind fest. Ein erneuter Import aktualisiert also vorhandene Karten, statt
Duplikate zu erzeugen; der Lernfortschritt bleibt erhalten.

Aufruf:  python3 build_deck.py            -> baut Gesamtdeck
         python3 build_deck.py --check    -> prüft nur die Kartendateien
"""
import glob, html, json, os, re, sys

try:
    import genanki
except ImportError:
    sys.exit("genanki fehlt: pip install genanki")

HIER = os.path.dirname(os.path.abspath(__file__))
KARTEN_DIR = os.path.join(HIER, "karten")
AUSGABE = os.path.join(HIER, "Management_Corporate_Governance.apkg")

DECK_NAME = "Management & Corporate Governance"
DECK_ID = 1764170001          # NIE ändern
MODEL_ID = 1764170002         # NIE ändern

CSS = open(os.path.join(HIER, "design", "style.css"), encoding="utf-8").read()

MODEL = genanki.Model(
    MODEL_ID,
    "MCG Frage-Antwort",
    fields=[{"name": "Frage"}, {"name": "Antwort"}, {"name": "Falle"},
            {"name": "VL"}, {"name": "Typ"}],
    templates=[{
        "name": "Karte 1",
        "qfmt": open(os.path.join(HIER, "design", "front.html"), encoding="utf-8").read(),
        "afmt": open(os.path.join(HIER, "design", "back.html"), encoding="utf-8").read(),
    }],
    css=CSS,
)

TYPEN = {"Definition", "Modell", "Abgrenzung", "Beispiel", "Aufzählung", "Kritik", "Sonstiges"}


def formatiere(text):
    """Einfaches Format: Zeilen mit '- ' werden Aufzählung, **fett** wird fett."""
    zeilen = html.escape(text.strip()).split("\n")
    out, in_liste = [], False
    for z in zeilen:
        if z.lstrip().startswith("- "):
            if not in_liste:
                out.append("<ul>"); in_liste = True
            out.append("<li>" + z.lstrip()[2:] + "</li>")
        else:
            if in_liste:
                out.append("</ul>"); in_liste = False
            out.append(z + "<br>")
    if in_liste:
        out.append("</ul>")
    s = "".join(out)
    s = re.sub(r"(<br>)+$", "", s)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)


def lade():
    dateien = sorted(glob.glob(os.path.join(KARTEN_DIR, "VL*.json")))
    if not dateien:
        sys.exit(f"Keine Kartendateien in {KARTEN_DIR}")
    alle, fehler, gesehen = [], [], {}
    for pfad in dateien:
        name = os.path.basename(pfad)
        with open(pfad, encoding="utf-8") as f:
            d = json.load(f)
        vl = int(d["vl"]); thema = d["thema"].strip()
        for i, k in enumerate(d["karten"], 1):
            frage = k.get("frage", "").strip(); antwort = k.get("antwort", "").strip()
            typ = k.get("typ", "Sonstiges")
            if not frage or not antwort:
                fehler.append(f"{name} Karte {i}: Frage oder Antwort leer"); continue
            if typ not in TYPEN:
                fehler.append(f"{name} Karte {i}: unbekannter Typ '{typ}' (erlaubt: {sorted(TYPEN)})")
            schluessel = re.sub(r"\s+", " ", frage.lower())
            if schluessel in gesehen:
                fehler.append(f"{name} Karte {i}: Frage doppelt (schon in {gesehen[schluessel]})")
                continue
            gesehen[schluessel] = name
            # Kartenform-Regeln (siehe Skill anki-kartenform)
            woerter = lambda t: len(re.findall(r"\w+", t))
            stichpunkte = sum(1 for z in antwort.split("\n") if z.lstrip().startswith("- "))
            if woerter(frage) > 20:
                fehler.append(f"{name} Karte {i}: Frage zu lang ({woerter(frage)} Wörter, max 20)")
            if woerter(antwort) > 45:
                fehler.append(f"{name} Karte {i}: Antwort zu voll ({woerter(antwort)} Wörter, max 45) -> aufteilen")
            if stichpunkte > 4:
                fehler.append(f"{name} Karte {i}: {stichpunkte} Stichpunkte (max 4) -> aufteilen")
            if woerter(k.get("falle", "")) > 25:
                fehler.append(f"{name} Karte {i}: Falle zu lang (max 25 Wörter)")
            alle.append(dict(vl=vl, thema=thema, frage=frage, antwort=antwort,
                             falle=k.get("falle", "").strip(), typ=typ,
                             id=k.get("id")))
    return dateien, alle, fehler


def tagify(s):
    s = re.sub(r"[^\wÄÖÜäöüß]+", "_", s).strip("_")
    return s[:40]


def main():
    dateien, karten, fehler = lade()
    for f in fehler:
        print("WARNUNG:", f)
    if "--check" in sys.argv:
        print(f"{len(karten)} Karten aus {len(dateien)} Dateien geprüft.")
        return
    deck = genanki.Deck(DECK_ID, DECK_NAME)
    pro_vl = {}
    for k in karten:
        vl_label = f"VL{k['vl']:02d} {k['thema']}"
        # GUID bleibt stabil: optional feste 'id' in der Karte, sonst VL + Frage
        guid = genanki.guid_for("mcg", k["vl"], k["id"] or k["frage"])
        note = genanki.Note(
            model=MODEL,
            fields=[formatiere(k["frage"]), formatiere(k["antwort"]),
                    formatiere(k["falle"]) if k["falle"] else "",
                    html.escape(vl_label), k["typ"]],
            tags=[f"VL{k['vl']:02d}", f"VL{k['vl']:02d}_{tagify(k['thema'])}", k["typ"]],
            guid=guid,
        )
        deck.add_note(note)
        pro_vl[vl_label] = pro_vl.get(vl_label, 0) + 1
    genanki.Package(deck).write_to_file(AUSGABE)
    for vl, n in sorted(pro_vl.items()):
        print(f"  {vl}: {n} Karten")
    print(f"Gesamt: {len(karten)} Karten -> {AUSGABE}")


if __name__ == "__main__":
    main()
