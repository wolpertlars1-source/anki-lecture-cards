#!/usr/bin/env python3
"""Spielt eine Kartendatei (VLxx_*.json) direkt per AnkiConnect in Anki ein.
Upsert: gleiche Frage (gleiche VL) -> Antwort wird aktualisiert, sonst neue Notiz.
Danach AnkiWeb-Sync. Nur Python-Standardbibliothek.
Aufruf: python3 anki_upsert.py karten/VL01_xyz.json [--delete-tag VL00] [--style]
"""
import html, json, re, sys, urllib.request

DECK = "Management & Corporate Governance"
MODEL = "MCG Frage-Antwort"

def ac(action, **params):
    req = urllib.request.Request("http://127.0.0.1:8765",
        json.dumps({"action": action, "version": 6, "params": params}).encode())
    r = json.load(urllib.request.urlopen(req, timeout=60))
    if r.get("error"):
        raise RuntimeError(f"{action}: {r['error']}")
    return r["result"]

def formatiere(text):
    zeilen = html.escape(text.strip()).split("\n")
    out, in_liste = [], False
    for z in zeilen:
        if z.lstrip().startswith("- "):
            if not in_liste: out.append("<ul>"); in_liste = True
            out.append("<li>" + z.lstrip()[2:] + "</li>")
        else:
            if in_liste: out.append("</ul>"); in_liste = False
            out.append(z + "<br>")
    if in_liste: out.append("</ul>")
    s = re.sub(r"(<br>)+$", "", "".join(out))
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)

def tagify(s):
    return re.sub(r"[^\wÄÖÜäöüß]+", "_", s).strip("_")[:40]

def style():
    import os
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "design")
    lies = lambda f: open(os.path.join(d, f), encoding="utf-8").read()
    ac("updateModelStyling", model={"name": MODEL, "css": lies("style.css")})
    ac("updateModelTemplates", model={"name": MODEL, "templates": {
        "Karte 1": {"Front": lies("front.html"), "Back": lies("back.html")}}})
    print("Design aktualisiert")

def main():
    args = sys.argv[1:]
    if "--style" in args:
        args.remove("--style"); style()
    if "--delete-tag" in args:
        i = args.index("--delete-tag"); tag = args[i + 1]; del args[i:i + 2]
        ids = ac("findNotes", query=f'"deck:{DECK}" tag:{tag}')
        if ids: ac("deleteNotes", notes=ids)
        print(f"Gelöscht (tag:{tag}): {len(ids)} Notizen")
    for pfad in args:
        d = json.load(open(pfad, encoding="utf-8"))
        vl = f"VL{int(d['vl']):02d}"; label = f"{vl} {d['thema']}"
        ac("createDeck", deck=DECK)
        vorhanden = {}
        ids = ac("findNotes", query=f'"deck:{DECK}" tag:{vl}')
        for n in (ac("notesInfo", notes=ids) if ids else []):
            vorhanden[n["fields"]["Frage"]["value"]] = n["noteId"]
        neu = upd = 0
        for k in d["karten"]:
            felder = {"Frage": formatiere(k["frage"]), "Antwort": formatiere(k["antwort"]),
                      "Falle": formatiere(k["falle"]) if k.get("falle") else "",
                      "VL": html.escape(label), "Typ": k.get("typ", "Sonstiges")}
            tags = [vl, f"{vl}_{tagify(d['thema'])}", felder["Typ"]]
            if felder["Frage"] in vorhanden:
                ac("updateNoteFields", note={"id": vorhanden[felder["Frage"]], "fields": felder}); upd += 1
            else:
                ac("addNote", note={"deckName": DECK, "modelName": MODEL, "fields": felder, "tags": tags,
                                    "options": {"allowDuplicate": True}}); neu += 1
        print(f"{label}: {neu} neu, {upd} aktualisiert")
    print("Gesamt im Stapel:", len(ac("findNotes", query=f'"deck:{DECK}"')))
    try:
        ac("sync"); print("AnkiWeb-Sync: ok")
    except Exception as e:
        print("AnkiWeb-Sync fehlgeschlagen:", e)

if __name__ == "__main__":
    main()
