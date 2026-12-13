"""Meriter, medaljer och nivåer för Skolan.

Meriter delas ut på servern (inte i webbläsaren) när barnet själv:
- lägger in en läxa i tid enligt läxschemat som föräldern har satt upp,
- övar på glosor (extra i god tid före förhöret),
- gör förhör på distans.
Allt sparas i barnets data.json under "meriter". Varje utdelning har en nyckel
så att samma sak aldrig ger meriter två gånger.
"""

from __future__ import annotations

import math
import random
from datetime import date, datetime, timedelta

from homeassistant.util import dt as dt_util

# Poäng
P_I_TID = 20  # läxan inlagd samma dag eller dagen efter den brukar komma
P_SENT = 5  # inlagd senare samma vecka
P_OVNING = 5  # en genomförd övning (max 3 per glosläxa och dag)
P_OVNING_ALLA_RATT = 5
P_TIDIGT = 10  # övat minst 2 dagar före förhöret (en gång per glosläxa och dag)
P_FORHOR_RATT = 2  # per rätt ord på förhör på distans
P_FORHOR_ALLA = 20
P_FORHOR_DIREKT = 5  # gjort förhöret samma dag som det skickades
P_MEDALJ = 25

NIVAER = ["Nybörjare", "Lärling", "Utforskare", "Kunnig", "Skicklig", "Expert", "Mästare", "Stormästare", "Legend"]
NIVA_STEG = 100

# id, ikon, namn, beskrivning, räknare, gräns
MEDALJER = [
    ("forsta", "🐣", "Första steget", "Gjort din första övning", "ovningar", 1),
    ("flitig", "📚", "Flitig", "Gjort 25 övningar", "ovningar", 25),
    ("glosmaskin", "🤖", "Glosmaskin", "Gjort 100 övningar", "ovningar", 100),
    ("rulle", "🔥", "På rulle", "Pluggat eller övat 3 dagar i rad", "streak", 3),
    ("veckostjarna", "⭐", "Veckostjärna", "Pluggat eller övat 7 dagar i rad", "streak", 7),
    ("manadsmastare", "🏆", "Månadsmästare", "Pluggat eller övat 30 dagar i rad", "streak", 30),
    ("punktlig", "⏰", "Punktlig", "Lagt in en läxa i tid", "i_tid", 1),
    ("ordning", "🗂️", "Ordningsmästare", "Lagt in 10 läxor i tid", "i_tid", 10),
    ("tidig", "🐦", "Tidig fågel", "Övat 3 olika dagar före ett förhör", "tidig_max", 3),
    ("fullpott", "🎯", "Full pott", "Alla rätt på ett förhör", "full_pott", 1),
    ("prickskytt", "🏹", "Prickskytt", "Alla rätt på 5 förhör", "full_pott", 5),
    ("blixt", "⚡", "Snabb som blixten", "Gjort ett förhör samma dag som det kom", "forhor_direkt", 1),
    ("lasare", "📖", "Läshäst", "Klarat en läsläxa", "las_klara", 1),
    ("bokmal", "🐛", "Bokmal", "Klarat 5 läsläxor", "las_klara", 5),
    ("provproffs", "📝", "Provproffs", "Pluggat klart inför ett prov i tid", "prov_klara", 1),
    ("provstjarna", "🌟", "Provstjärna", "Toppresultat (minst 90 %) på ett prov", "prov_topp", 1),
    ("provgeni", "🧠", "Provgeni", "Toppresultat på 5 prov", "prov_topp", 5),
    ("utmanare", "🎯", "Utmanare", "Klarat dagens utmaning", "utmaningar", 1),
    ("utmaningskung", "👑", "Utmaningskung", "Klarat dagens utmaning 10 gånger", "utmaningar", 10),
    ("snabbfinger", "⚡", "Snabbfinger", "Fått 20 rätt i Glosrekord", "rekord_max", 20),
    ("raket", "🚀", "Raket", "Fått 35 rätt i Glosrekord", "rekord_max", 35),
    ("passmastare", "🎟️", "Passmästare", "Klarat alla 30 nivåer i läxpasset", "pass_klara", 1),
    ("bossjagare", "⚔️", "Bossjägare", "Besegrat en världsboss på kartan", "bossar", 1),
    ("aventyrare", "🗺️", "Äventyrare", "Klarat 10 nivåer på kartan", "nivaer", 10),
    ("kartans_hjalte", "🏆", "Kartans hjälte", "Klarat 50 nivåer på kartan", "nivaer", 50),
    ("arenamastare", "🏟️", "Arenamästare", "Vunnit 10 strider i arenan", "arena_vinster", 10),
    ("lagspelare", "🏳️", "Lagspelare", "Besegrat 3 lagbossar med ditt lag", "lagbossar", 3),
    ("lagkapten", "🤝", "Lagkapten", "Vunnit 5 lagstrider", "lagstrid_vinster", 5),
]

P_LAS_I_TID = 30  # läsläxan läst och kontrollfrågorna klarade före slutdatum
P_LAS_SENT = 10
P_PROV_KLART = 40  # allt inför provet läst och kontrollerat före provdagen
P_PROV_DAG = 10  # pluggat inför provet en dag (minst 1 dag före, max 5 dagar)
P_REG_PROV = 10  # barnet registrerade provet minst 3 dagar innan

P_HOGL_DAG = 6  # högläsning en dag, godkänd av förälder
P_HOGL_ALLA = 20  # alla dagar i veckan
P_SKRIV_I_TID = 25  # läxboken klar senast inlämningsdagen
P_SKRIV_SENT = 10

VECKODAGAR = ["måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag"]


def _m(data: dict) -> dict:
    m = data.setdefault("meriter", {})
    m.setdefault("logg", [])
    m.setdefault("nycklar", [])
    m.setdefault("medaljer", {})
    m.setdefault("raknare", {})
    m.setdefault("ovningsdagar", [])
    d = m.get("djur")
    if d and "husdjur" not in d:
        # Förr hade barnet ett enda husdjur som växte av allt barnet gjort. Det blir det första djuret i stallet.
        pid = f"h{len(m['logg'])}{random.randint(100, 999)}"
        d["husdjur"] = [{"id": pid, "art": d.get("art"), "namn": d.get("namn") or "Kompis", "tillvaxt": m.get("intjanat", 0),
                         "raknare": {x: m["raknare"].get(x, 0) for x in FORM_RAKNARE}, "skapad": dt_util.now().isoformat(timespec="minutes")}]
        d["aktiv"] = pid
    return m


# ---------- flera husdjur: varje djur växer och utvecklas för sig ----------
P_NYTT_DJUR = 100  # varje nytt husdjur kostar (det allra första är gratis)
FORM_RAKNARE = ("rekord_max", "las_klara", "full_pott", "ovningar", "bossar")


def _aktivt(data: dict) -> dict | None:
    """Det aktiva husdjurets egna uppgifter (tillväxt, räknare för utvecklingen)."""
    d = _m(data).get("djur")
    if not d:
        return None
    return next((h for h in d.get("husdjur", []) if h["id"] == d.get("aktiv")), None)


def _djur_rakna(data: dict, namn: str, n: int = 0, varde: int | None = None) -> None:
    h = _aktivt(data)
    if not h or namn not in FORM_RAKNARE:
        return
    r = h.setdefault("raknare", {})
    r[namn] = max(r.get(namn, 0), varde) if varde is not None else max(0, r.get(namn, 0) + n)


# Det som hör till varje husdjur och sparas hos djuret när man byter: attacker (med nivåer), försvarsträning och kompisar.
PER_DJUR = {"attacker": list, "attack_niva": dict, "traning": int, "uppsattning": list}


def _ar_kompis(sak_id: str) -> bool:
    return (_sak(sak_id) or {}).get("typ") == "kompis"


def _byt_till(data: dict, h: dict) -> None:
    """Gör h till det aktiva husdjuret. Liv, XP, attacker och kompisar sparas hos djuret man lämnar."""
    m = _m(data)
    d = m["djur"]
    k = _karta(data)
    gammal = _aktivt(data)
    if gammal is h:
        return
    if gammal:
        gammal["xp"] = k.get("djur_xp", 0)
        gammal["liv"] = k.get("liv")
        gammal["liv_rest"] = k.get("liv_rest", 0)
        for nyckel, tom in PER_DJUR.items():
            gammal[nyckel] = m.pop(nyckel, tom())
        agt = d.setdefault("agt", [])
        gammal["kompisar"] = [x for x in agt if _ar_kompis(x)]
        gammal["kompis_pa"] = d.setdefault("pa", {}).pop("kompis", None)
        d["agt"] = [x for x in agt if not _ar_kompis(x)]
    for nyckel, tom in PER_DJUR.items():
        m[nyckel] = h.pop(nyckel, tom())
    d.setdefault("agt", []).extend(x for x in h.pop("kompisar", []) if x not in d["agt"])
    kp = h.pop("kompis_pa", None)
    if kp:
        d.setdefault("pa", {})["kompis"] = kp
    k["djur_xp"] = h.get("xp", 0)
    k["liv"] = h.get("liv")
    k["liv_rest"] = h.get("liv_rest", 0)
    d["aktiv"] = h["id"]
    d["art"] = h["art"]
    d["namn"] = h["namn"]


def _nytt_djur(data: dict, art: str, namn: str) -> dict:
    d = _m(data)["djur"]
    h = {"id": f"h{random.randint(10**6, 10**7)}", "art": art, "namn": namn or "Kompis", "tillvaxt": 0, "raknare": {},
         "xp": 0, "liv": None, "skapad": dt_util.now().isoformat(timespec="minutes")}
    d.setdefault("husdjur", []).append(h)
    return h


def ge(data: dict, poang: int, orsak: str, nyckel: str | None = None, ikon: str = "⭐") -> bool:
    """Ge meriter. Returnerar False om nyckeln redan har gett meriter."""
    m = _m(data)
    if nyckel:
        if nyckel in m["nycklar"]:
            return False
        m["nycklar"].append(nyckel)
        del m["nycklar"][:-3000]
    m["logg"].append({"tid": dt_util.now().isoformat(timespec="minutes"), "p": int(poang), "orsak": orsak, "ikon": ikon})
    del m["logg"][:-500]
    if poang > 0:
        m["intjanat"] = m.get("intjanat", 0) + int(poang)
        h = _aktivt(data)
        if h:
            h["tillvaxt"] = h.get("tillvaxt", 0) + int(poang)
        if ikon not in EJ_SKADA:  # belöningar (pass, nivåer, bossar) ger inte pass-XP eller skada
            _pass_xp(m, int(poang))
            _karta_energi(data, int(poang))
            _djur_laka(data, int(poang))
            _djur_xp(data, int(poang))
            _karta_skada(data, int(poang))
            _kort_dela(data)
        if ikon not in IKAPP_EJ and ikon not in EJ_SKADA:
            _ikapp_rakna(data, int(poang))
    m["saldo"] = m.get("saldo", 0) + int(poang)
    return True


def _rakna(data: dict, namn: str, n: int = 1) -> None:
    r = _m(data)["raknare"]
    r[namn] = r.get(namn, 0) + n
    _djur_rakna(data, namn, n)


def _streak(dagar: list[str], slut: date | None = None) -> int:
    """Dagar i rad med läxarbete (alla dagar, även helger)."""
    s = set(dagar)
    d = slut or dt_util.now().date()
    if d.isoformat() not in s:
        d -= timedelta(days=1)  # sviten lever kvar tills dagen är slut
    n = 0
    for _ in range(400):
        if d.isoformat() in s:
            n += 1
        else:
            break
        d -= timedelta(days=1)
    return n


P_STREAK_MAX = 10  # bonus per dag i rad: dag 2 = +2, dag 3 = +3 … max +10
SKYDD_MAX = 2  # svitskydd: ett per 7 dagar i rad, högst 2 sparade
SCHEMA_START = ""  # schemaposter räknas från "fran" (sätts när de sparas); äldre utan "fran" räknas alltid
P_UTMANING = 15  # alla mål i dagens utmaning klara
P_REKORD = 5  # nytt personligt rekord i Glosrekord (en gång per lista och dag)
REKORD_MIN = 5  # så många rätt krävs för att Glosrekord ska räknas för sviten

DJUR = ["🐶", "🐱", "🦊", "🐼", "🐉", "🐢", "🦄", "🐧", "🐰", "🦖",
        "🐻", "🐨", "🐷", "🐸", "🐯", "🦁", "🐭", "🐮", "🐵", "🐹", "🦉", "🦝",
        "🌭", "🍉", "🍞", "🌵", "🍕", "🍦", "🧦", "🪨", "🍌",  # larviga husdjur
        "🐙", "🍩", "🥑", "🍄", "☁️", "🦷", "🥔", "👻", "🤖", "🍫",
        "🐍",  # Snake: Emils gosorm
        "🐕"]  # Layla: familjens hund
P_BYT_DJUR = 50  # byta till ett annat djur (första valet är gratis)
# Husdjursbutiken: saker köps för saldot (intjänade meriter och djurets storlek påverkas inte)
DJURBUTIK = [
    {"id": "keps", "typ": "hatt", "ikon": "🧢", "namn": "Keps", "pris": 30, "steg": 0},
    {"id": "rosett", "typ": "hatt", "ikon": "🎀", "namn": "Rosett", "pris": 40, "steg": 0},
    {"id": "solglas", "typ": "hatt", "ikon": "🕶️", "namn": "Solglasögon", "pris": 60, "steg": 0},
    {"id": "horlurar", "typ": "hatt", "ikon": "🎧", "namn": "Hörlurar", "pris": 80, "steg": 1},
    {"id": "hogHatt", "typ": "hatt", "ikon": "🎩", "namn": "Hög hatt", "pris": 100, "steg": 1},
    {"id": "krona", "typ": "hatt", "ikon": "👑", "namn": "Krona", "pris": 250, "steg": 3},
    {"id": "hav", "typ": "bakgrund", "ikon": "🌊", "namn": "Havet", "pris": 60, "steg": 0,
     "bg": "linear-gradient(160deg,#4fc3f7,#0277bd)", "fg": "#fff", "deko": "🐠"},
    {"id": "djungel", "typ": "bakgrund", "ikon": "🌴", "namn": "Djungeln", "pris": 80, "steg": 0,
     "bg": "linear-gradient(160deg,#9ccc65,#2e7d32)", "fg": "#fff", "deko": "🌿"},
    {"id": "vinter", "typ": "bakgrund", "ikon": "❄️", "namn": "Vinter", "pris": 100, "steg": 1,
     "bg": "linear-gradient(160deg,#e3f2fd,#90caf9)", "fg": "#0d47a1", "deko": "⛄"},
    {"id": "rymd", "typ": "bakgrund", "ikon": "🌌", "namn": "Rymden", "pris": 150, "steg": 2,
     "bg": "radial-gradient(circle at 30% 20%,#5c6bc0,#1a1040 70%)", "fg": "#fff", "deko": "🪐"},
    {"id": "slott", "typ": "bakgrund", "ikon": "🏰", "namn": "Slottet", "pris": 200, "steg": 2,
     "bg": "linear-gradient(160deg,#f8bbd0,#8e24aa)", "fg": "#fff", "deko": "🏰"},
    {"id": "glitter", "typ": "effekt", "ikon": "✨", "namn": "Glitter", "pris": 120, "steg": 1, "partikel": "✨"},
    {"id": "regnbage", "typ": "effekt", "ikon": "🌈", "namn": "Regnbågsglöd", "pris": 300, "steg": 3, "glod": "regnbage"},
    # ---- fler hattar ----
    {"id": "blomma", "typ": "hatt", "ikon": "🌻", "namn": "Solros", "pris": 50, "steg": 0},
    {"id": "svamp", "typ": "hatt", "ikon": "🍄", "namn": "Svamphatt", "pris": 70, "steg": 0},
    {"id": "ballong", "typ": "hatt", "ikon": "🎈", "namn": "Ballong", "pris": 70, "steg": 0},
    {"id": "tarta", "typ": "hatt", "ikon": "🧁", "namn": "Muffinhatt", "pris": 90, "steg": 0},
    {"id": "munk", "typ": "hatt", "ikon": "🍩", "namn": "Munk", "pris": 90, "steg": 0},
    {"id": "melon", "typ": "hatt", "ikon": "🍉", "namn": "Melonhatt", "pris": 110, "steg": 1},
    {"id": "hamburgare", "typ": "hatt", "ikon": "🍔", "namn": "Hamburgare", "pris": 120, "steg": 1},
    {"id": "studentmossa", "typ": "hatt", "ikon": "🎓", "namn": "Studentmössa", "pris": 150, "steg": 1},
    {"id": "hjalm", "typ": "hatt", "ikon": "⛑️", "namn": "Räddningshjälm", "pris": 150, "steg": 1},
    {"id": "dykmask", "typ": "hatt", "ikon": "🤿", "namn": "Dykmask", "pris": 180, "steg": 1},
    {"id": "stjarna", "typ": "hatt", "ikon": "⭐", "namn": "Stjärna", "pris": 200, "steg": 1},
    {"id": "blixt", "typ": "hatt", "ikon": "⚡", "namn": "Blixt", "pris": 250, "steg": 2},
    {"id": "eld", "typ": "hatt", "ikon": "🔥", "namn": "Eldfrisyr", "pris": 300, "steg": 2},
    {"id": "planet", "typ": "hatt", "ikon": "🪐", "namn": "Planet", "pris": 350, "steg": 2},
    {"id": "kaktus", "typ": "hatt", "ikon": "🌵", "namn": "Kaktus", "pris": 120, "steg": 1},
    {"id": "blackfisk", "typ": "hatt", "ikon": "🐙", "namn": "Bläckfiskhatt", "pris": 400, "steg": 2},
    {"id": "pokal", "typ": "hatt", "ikon": "🏆", "namn": "Pokal", "pris": 600, "steg": 3},
    {"id": "diamant", "typ": "hatt", "ikon": "💎", "namn": "Diamant", "pris": 900, "steg": 3},
    {"id": "enhorning", "typ": "hatt", "ikon": "🦄", "namn": "Enhörningshorn", "pris": 1200, "steg": 4},
    {"id": "diamantkrona", "typ": "hatt", "ikon": "💠", "namn": "Diamantkrona", "pris": 2500, "steg": 5},
    # ---- fler bakgrunder ----
    {"id": "solnedgang", "typ": "bakgrund", "ikon": "🌅", "namn": "Solnedgång", "pris": 90, "steg": 0, "bg": "linear-gradient(180deg,#ff7043,#ffb74d 50%,#7e57c2)", "fg": "#fff", "deko": "🌅"},
    {"id": "bondgard", "typ": "bakgrund", "ikon": "🐄", "namn": "Bondgården", "pris": 90, "steg": 0, "bg": "linear-gradient(180deg,#b3e5fc,#c5e1a5 60%,#8d6e63)", "fg": "#33691e", "deko": "🚜"},
    {"id": "fotboll", "typ": "bakgrund", "ikon": "⚽", "namn": "Fotbollsplanen", "pris": 110, "steg": 0, "bg": "repeating-linear-gradient(90deg,#43a047 0 30px,#388e3c 30px 60px)", "fg": "#fff", "deko": "⚽"},
    {"id": "godis", "typ": "bakgrund", "ikon": "🍭", "namn": "Godislandet", "pris": 130, "steg": 1, "bg": "linear-gradient(160deg,#f48fb1,#ce93d8,#80deea)", "fg": "#4a148c", "deko": "🍭"},
    {"id": "cirkus", "typ": "bakgrund", "ikon": "🎪", "namn": "Cirkusen", "pris": 150, "steg": 1, "bg": "repeating-linear-gradient(90deg,#e53935 0 24px,#fafafa 24px 48px)", "fg": "#b71c1c", "deko": "🎪"},
    {"id": "tivoli", "typ": "bakgrund", "ikon": "🎡", "namn": "Tivolit", "pris": 160, "steg": 1, "bg": "linear-gradient(160deg,#311b92,#e91e63)", "fg": "#fff", "deko": "🎡"},
    {"id": "oken", "typ": "bakgrund", "ikon": "🌵", "namn": "Öknen", "pris": 160, "steg": 1, "bg": "linear-gradient(180deg,#ffe0b2,#ffb74d 60%,#e65100)", "fg": "#5d4037", "deko": "🐪"},
    {"id": "berg", "typ": "bakgrund", "ikon": "⛰️", "namn": "Fjällen", "pris": 180, "steg": 1, "bg": "linear-gradient(180deg,#90caf9,#e0e0e0 60%,#78909c)", "fg": "#263238", "deko": "🏔️"},
    {"id": "korallrev", "typ": "bakgrund", "ikon": "🪸", "namn": "Korallrevet", "pris": 220, "steg": 2, "bg": "linear-gradient(180deg,#26c6da,#00838f 60%,#ff8a65)", "fg": "#fff", "deko": "🐡"},
    {"id": "regnskog", "typ": "bakgrund", "ikon": "🦜", "namn": "Regnskogen", "pris": 220, "steg": 2, "bg": "linear-gradient(160deg,#1b5e20,#43a047,#c0ca33)", "fg": "#fff", "deko": "🦜"},
    {"id": "stad", "typ": "bakgrund", "ikon": "🌃", "namn": "Stan på natten", "pris": 250, "steg": 2, "bg": "linear-gradient(180deg,#0d1b4c,#1a237e 60%,#ffab00)", "fg": "#fff", "deko": "🌃"},
    {"id": "isgrotta", "typ": "bakgrund", "ikon": "🧊", "namn": "Isgrottan", "pris": 280, "steg": 2, "bg": "linear-gradient(160deg,#e0f7fa,#4dd0e1,#006064)", "fg": "#004d40", "deko": "🧊"},
    {"id": "moln", "typ": "bakgrund", "ikon": "☁️", "namn": "Molnriket", "pris": 300, "steg": 2, "bg": "linear-gradient(180deg,#bbdefb,#fff)", "fg": "#1565c0", "deko": "☁️"},
    {"id": "dino", "typ": "bakgrund", "ikon": "🦕", "namn": "Dinosaurietiden", "pris": 350, "steg": 2, "bg": "linear-gradient(160deg,#8d6e63,#558b2f,#f57f17)", "fg": "#fff", "deko": "🌋"},
    {"id": "pirat", "typ": "bakgrund", "ikon": "🏴‍☠️", "namn": "Piratskeppet", "pris": 400, "steg": 3, "bg": "linear-gradient(180deg,#5d4037,#3e2723 50%,#1565c0)", "fg": "#fff", "deko": "⚓"},
    {"id": "norrsken", "typ": "bakgrund", "ikon": "🌠", "namn": "Norrsken", "pris": 500, "steg": 3, "bg": "linear-gradient(170deg,#0d1b2a,#1b998b,#7b2ff7,#0d1b2a)", "fg": "#fff", "deko": "🌠"},
    {"id": "vulkan", "typ": "bakgrund", "ikon": "🌋", "namn": "Vulkanen", "pris": 600, "steg": 3, "bg": "linear-gradient(180deg,#212121,#bf360c 60%,#ff6f00)", "fg": "#fff", "deko": "🌋"},
    {"id": "rymdstation", "typ": "bakgrund", "ikon": "🛰️", "namn": "Rymdstationen", "pris": 800, "steg": 4, "bg": "radial-gradient(circle at 70% 30%,#90a4ae,#263238 40%,#000 80%)", "fg": "#fff", "deko": "🛰️"},
    {"id": "regnbagsland", "typ": "bakgrund", "ikon": "🌈", "namn": "Regnbågslandet", "pris": 1000, "steg": 4, "bg": "linear-gradient(160deg,#f44336,#ff9800,#ffeb3b,#4caf50,#2196f3,#9c27b0)", "fg": "#fff", "deko": "🌈"},
    {"id": "guldpalats", "typ": "bakgrund", "ikon": "💰", "namn": "Guldpalatset", "pris": 2000, "steg": 5, "bg": "linear-gradient(160deg,#fff8e1,#ffd54f,#ff8f00)", "fg": "#5d4037", "deko": "💰"},
    # ---- fler effekter ----
    {"id": "bubblor", "typ": "effekt", "ikon": "🫧", "namn": "Bubblor", "pris": 80, "steg": 0, "partikel": "🫧"},
    {"id": "lov", "typ": "effekt", "ikon": "🍂", "namn": "Höstlöv", "pris": 90, "steg": 0, "partikel": "🍂"},
    {"id": "noter", "typ": "effekt", "ikon": "🎵", "namn": "Musik", "pris": 110, "steg": 0, "partikel": "🎵"},
    {"id": "stjarnor", "typ": "effekt", "ikon": "⭐", "namn": "Stjärnregn", "pris": 140, "steg": 1, "partikel": "⭐"},
    {"id": "korsbar", "typ": "effekt", "ikon": "🌸", "namn": "Körsbärsblom", "pris": 150, "steg": 1, "partikel": "🌸"},
    {"id": "godisregn", "typ": "effekt", "ikon": "🍬", "namn": "Godisregn", "pris": 160, "steg": 1, "partikel": "🍬"},
    {"id": "pizzaregn", "typ": "effekt", "ikon": "🍕", "namn": "Pizzaregn", "pris": 180, "steg": 1, "partikel": "🍕"},
    {"id": "bin", "typ": "effekt", "ikon": "🐝", "namn": "Bisvärm", "pris": 200, "steg": 1, "partikel": "🐝"},
    {"id": "blixtar", "typ": "effekt", "ikon": "⚡", "namn": "Blixtar", "pris": 250, "steg": 2, "partikel": "⚡"},
    {"id": "eldflammor", "typ": "effekt", "ikon": "🔥", "namn": "Eldflammor", "pris": 300, "steg": 2, "partikel": "🔥"},
    {"id": "mynt", "typ": "effekt", "ikon": "🪙", "namn": "Myntregn", "pris": 400, "steg": 2, "partikel": "🪙"},
    {"id": "diamanter", "typ": "effekt", "ikon": "💎", "namn": "Diamantregn", "pris": 800, "steg": 3, "partikel": "💎"},
    {"id": "supernova", "typ": "effekt", "ikon": "🌟", "namn": "Supernova", "pris": 1500, "steg": 4, "partikel": "🌟"},
    {"id": "puls", "typ": "effekt", "ikon": "💓", "namn": "Pulserande", "pris": 150, "steg": 1, "glod": "puls"},
    {"id": "isglod", "typ": "effekt", "ikon": "🧊", "namn": "Isglöd", "pris": 220, "steg": 2, "glod": "is"},
    {"id": "eldglod", "typ": "effekt", "ikon": "🔥", "namn": "Eldglöd", "pris": 260, "steg": 2, "glod": "eld"},
    {"id": "skugga", "typ": "effekt", "ikon": "🥷", "namn": "Ninjaskugga", "pris": 350, "steg": 2, "glod": "skugga"},
    {"id": "snurr", "typ": "effekt", "ikon": "🌀", "namn": "Snurr", "pris": 400, "steg": 3, "glod": "snurr"},
    {"id": "guldglod", "typ": "effekt", "ikon": "✨", "namn": "Guldglöd", "pris": 700, "steg": 3, "glod": "guld"},
    # ---- kompisar (följer med husdjuret) ----
    {"id": "k_kyckling", "typ": "kompis", "ikon": "🐥", "namn": "Kycklingen", "pris": 80, "steg": 0},
    {"id": "k_mus", "typ": "kompis", "ikon": "🐭", "namn": "Musen", "pris": 90, "steg": 0},
    {"id": "k_groda", "typ": "kompis", "ikon": "🐸", "namn": "Grodan", "pris": 110, "steg": 0},
    {"id": "k_nyckelpiga", "typ": "kompis", "ikon": "🐞", "namn": "Nyckelpigan", "pris": 120, "steg": 0},
    {"id": "k_snigel", "typ": "kompis", "ikon": "🐌", "namn": "Snigeln", "pris": 120, "steg": 0},
    {"id": "k_fjaril", "typ": "kompis", "ikon": "🦋", "namn": "Fjärilen", "pris": 150, "steg": 1},
    {"id": "k_papegoja", "typ": "kompis", "ikon": "🦜", "namn": "Papegojan", "pris": 200, "steg": 1},
    {"id": "k_blackfisk", "typ": "kompis", "ikon": "🐙", "namn": "Bläckfisken", "pris": 250, "steg": 2},
    {"id": "k_robot", "typ": "kompis", "ikon": "🤖", "namn": "Roboten", "pris": 400, "steg": 2},
    {"id": "k_alien", "typ": "kompis", "ikon": "👽", "namn": "Rymdvarelsen", "pris": 500, "steg": 3},
    {"id": "k_spoke", "typ": "kompis", "ikon": "👻", "namn": "Spöket", "pris": 300, "steg": 2},
    {"id": "k_drake", "typ": "kompis", "ikon": "🐲", "namn": "Draken", "pris": 1000, "steg": 4},
    {"id": "k_enhorning", "typ": "kompis", "ikon": "🦄", "namn": "Enhörningen", "pris": 1800, "steg": 5},
    # ---- högtider (går bara att köpa 2 veckor före och under högtiden, men behålls för alltid) ----
    {"id": "hj_hatt", "hogtid": "alla_hjartans", "typ": "hatt", "ikon": "💖", "namn": "Hjärta", "pris": 40, "steg": 0},
    {"id": "hj_bg", "hogtid": "alla_hjartans", "typ": "bakgrund", "ikon": "💌", "namn": "Kärleksbrev", "pris": 70, "steg": 0,
     "bg": "linear-gradient(160deg,#f8bbd0,#ec407a)", "fg": "#fff", "deko": "💌"},
    {"id": "hj_eff", "hogtid": "alla_hjartans", "typ": "effekt", "ikon": "💕", "namn": "Svävande hjärtan", "pris": 100, "steg": 0, "partikel": "💕"},
    {"id": "pask_hatt", "hogtid": "pask", "typ": "hatt", "ikon": "🐣", "namn": "Påskkyckling", "pris": 40, "steg": 0},
    {"id": "pask_bg", "hogtid": "pask", "typ": "bakgrund", "ikon": "🌷", "namn": "Påskäng", "pris": 70, "steg": 0,
     "bg": "linear-gradient(160deg,#fff59d,#aed581)", "fg": "#33691e", "deko": "🌷"},
    {"id": "pask_eff", "hogtid": "pask", "typ": "effekt", "ikon": "🥚", "namn": "Påskägg", "pris": 100, "steg": 0, "partikel": "🥚"},
    {"id": "mid_hatt", "hogtid": "midsommar", "typ": "hatt", "ikon": "🌸", "namn": "Blomsterkrans", "pris": 40, "steg": 0},
    {"id": "mid_bg", "hogtid": "midsommar", "typ": "bakgrund", "ikon": "🌼", "namn": "Midsommaräng", "pris": 70, "steg": 0,
     "bg": "linear-gradient(160deg,#b3e5fc,#c5e1a5 60%,#8bc34a)", "fg": "#1b5e20", "deko": "🌼"},
    {"id": "mid_eff", "hogtid": "midsommar", "typ": "effekt", "ikon": "🦋", "namn": "Fjärilar", "pris": 100, "steg": 0, "partikel": "🦋"},
    {"id": "sol_hatt", "hogtid": "sommarlov", "typ": "hatt", "ikon": "👒", "namn": "Solhatt", "pris": 40, "steg": 0},
    {"id": "sol_hatt2", "hogtid": "sommarlov", "typ": "hatt", "ikon": "😎", "namn": "Sommarbrillor", "pris": 50, "steg": 0},
    {"id": "sol_bg", "hogtid": "sommarlov", "typ": "bakgrund", "ikon": "🏖️", "namn": "Stranden", "pris": 70, "steg": 0,
     "bg": "linear-gradient(180deg,#81d4fa,#4fc3f7 55%,#ffe082 56%,#ffca28)", "fg": "#0d47a1", "deko": "🏖️"},
    {"id": "sol_eff", "hogtid": "sommarlov", "typ": "effekt", "ikon": "🍦", "namn": "Glassregn", "pris": 100, "steg": 0, "partikel": "🍦"},
    {"id": "hal_hatt", "hogtid": "halloween", "typ": "hatt", "ikon": "🎃", "namn": "Pumpahuvud", "pris": 40, "steg": 0},
    {"id": "hal_bg", "hogtid": "halloween", "typ": "bakgrund", "ikon": "🕸️", "namn": "Spökhuset", "pris": 70, "steg": 0,
     "bg": "linear-gradient(160deg,#4a148c,#ff6f00)", "fg": "#fff", "deko": "🦇"},
    {"id": "hal_eff", "hogtid": "halloween", "typ": "effekt", "ikon": "👻", "namn": "Spöken", "pris": 100, "steg": 0, "partikel": "👻"},
    {"id": "luc_hatt", "hogtid": "lucia", "typ": "hatt", "ikon": "🕯️", "namn": "Luciakrona", "pris": 40, "steg": 0},
    {"id": "luc_bg", "hogtid": "lucia", "typ": "bakgrund", "ikon": "🌙", "namn": "Luciamorgon", "pris": 70, "steg": 0,
     "bg": "linear-gradient(160deg,#283593,#ffb74d)", "fg": "#fff", "deko": "⭐"},
    {"id": "luc_eff", "hogtid": "lucia", "typ": "effekt", "ikon": "✨", "namn": "Ljussken", "pris": 100, "steg": 0, "glod": "ljus"},
    {"id": "jul_hatt", "hogtid": "jul", "typ": "hatt", "ikon": "🎅", "namn": "Tomte", "pris": 40, "steg": 0},
    {"id": "jul_hatt2", "hogtid": "jul", "typ": "hatt", "ikon": "🦌", "namn": "Renhorn", "pris": 60, "steg": 0},
    {"id": "jul_bg", "hogtid": "jul", "typ": "bakgrund", "ikon": "🎄", "namn": "Julnatt", "pris": 70, "steg": 0,
     "bg": "linear-gradient(160deg,#1b5e20,#b71c1c)", "fg": "#fff", "deko": "🎄"},
    {"id": "jul_eff", "hogtid": "jul", "typ": "effekt", "ikon": "❄️", "namn": "Snöfall", "pris": 100, "steg": 0, "partikel": "❄️"},
    {"id": "ny_hatt", "hogtid": "nyar", "typ": "hatt", "ikon": "🎉", "namn": "Partyhatt", "pris": 40, "steg": 0},
    {"id": "ny_bg", "hogtid": "nyar", "typ": "bakgrund", "ikon": "🎆", "namn": "Fyrverkeri", "pris": 70, "steg": 0,
     "bg": "radial-gradient(circle at 50% 30%,#3949ab,#0d0d2b 70%)", "fg": "#fff", "deko": "🎆"},
    {"id": "ny_eff", "hogtid": "nyar", "typ": "effekt", "ikon": "🎊", "namn": "Konfetti", "pris": 100, "steg": 0, "partikel": "🎊"},
]
SKOLAVSLUTNING: dict[int, str] = {}  # t.ex. {2027: "2027-06-11"} om skolan slutar en annan dag än fredag v.24
# Saker som BARA finns i paket (säljs inte styckvis)
# Gåvor som bara går att få: födelsedagen och julkalendern
# Saker som bara finns genom pennuppdrag (en per nytt steg).
PENNA_SAKER = [
    {"id": "pe_penna", "typ": "hatt", "ikon": "🖋️", "namn": "Reservoarpennan", "steg_penna": 2},
    {"id": "pe_stank", "typ": "effekt", "ikon": "✒️", "namn": "Bläckstänk", "partikel": "✒️", "steg_penna": 3},
    {"id": "pe_uggla", "typ": "kompis", "ikon": "🦉", "namn": "Skrivugglan", "steg_penna": 4},
    {"id": "pe_pergament", "typ": "bakgrund", "ikon": "📜", "namn": "Pergamentet", "bg": "linear-gradient(160deg,#fff3d6,#e8c88f 60%,#c79a55)", "fg": "#4e342e", "deko": "🪶", "steg_penna": 5},
    {"id": "pe_mossa", "typ": "hatt", "ikon": "🎓", "namn": "Författarmössan", "steg_penna": 6},
]
GAVO_SAKER = [
    {"id": "g_partyhatt", "typ": "hatt", "ikon": "🥳", "namn": "Födelsedagshatten"},
    {"id": "g_tomteluva", "typ": "hatt", "ikon": "🎅", "namn": "Tomteluvan"},
    {"id": "g_luciakrona", "typ": "hatt", "ikon": "🕯️", "namn": "Luciakronan"},
    {"id": "g_snogubbe", "typ": "kompis", "ikon": "⛄", "namn": "Snögubben"},
    {"id": "g_pepparkaka", "typ": "kompis", "ikon": "🍪", "namn": "Pepparkaksgubben"},
    {"id": "g_julgran", "typ": "bakgrund", "ikon": "🎄", "namn": "Julgranen", "bg": "radial-gradient(circle at 50% 20%,#fff59d,#2e7d32 45%,#1b5e20)", "fg": "#fff", "deko": "🎁"},
    {"id": "g_snofall", "typ": "effekt", "ikon": "❄️", "namn": "Snöfall", "partikel": "❄️"},
]

PAKET_SAKER = [
    {"id": "x_julstjarna", "typ": "hatt", "ikon": "🌟", "namn": "Julstjärna"},
    {"id": "x_juleff", "typ": "effekt", "ikon": "🎁", "namn": "Klappregn", "partikel": "🎁"},
    {"id": "x_hexhatt", "typ": "hatt", "ikon": "🦇", "namn": "Fladdermus"},
    {"id": "x_haleff", "typ": "effekt", "ikon": "🕷️", "namn": "Spindlar", "partikel": "🕷️"},
    {"id": "x_paskhatt", "typ": "hatt", "ikon": "🐰", "namn": "Påskharen"},
    {"id": "x_paskbg", "typ": "bakgrund", "ikon": "🧺", "namn": "Äggjakten", "bg": "linear-gradient(160deg,#e1f5fe,#f8bbd0,#fff59d)", "fg": "#6a1b9a", "deko": "🧺"},
    {"id": "x_midhatt", "typ": "hatt", "ikon": "🍓", "namn": "Jordgubbshatt"},
    {"id": "x_mideff", "typ": "effekt", "ikon": "🐸", "namn": "Små grodorna", "partikel": "🐸"},
    {"id": "x_solhatt", "typ": "hatt", "ikon": "🏄", "namn": "Surfare"},
    {"id": "x_soleff", "typ": "effekt", "ikon": "🌞", "namn": "Solstrålar", "glod": "sol"},
    {"id": "x_luchatt", "typ": "hatt", "ikon": "🌟", "namn": "Stjärngosse"},
    {"id": "x_luceff", "typ": "effekt", "ikon": "🍪", "namn": "Pepparkaksregn", "partikel": "🍪"},
    {"id": "x_nyhatt", "typ": "hatt", "ikon": "🥳", "namn": "Festhatt"},
    {"id": "x_nyeff", "typ": "effekt", "ikon": "🎇", "namn": "Tomtebloss", "partikel": "🎇"},
    {"id": "x_hjhatt", "typ": "hatt", "ikon": "💘", "namn": "Amors pil"},
    {"id": "x_hjeff", "typ": "effekt", "ikon": "😍", "namn": "Kärleksglöd", "glod": "karlek"},
    {"id": "x_rymdeff", "typ": "effekt", "ikon": "🌠", "namn": "Stjärnstoft", "partikel": "🌠"},
    {"id": "x_rymdhatt", "typ": "hatt", "ikon": "👨‍🚀", "namn": "Rymdhjälm"},
    {"id": "x_guldhatt", "typ": "hatt", "ikon": "🔱", "namn": "Solkronan"},
    {"id": "x_guldbg", "typ": "bakgrund", "ikon": "🏛️", "namn": "Legendernas hall", "bg": "radial-gradient(circle at 50% 30%,#fff59d,#ffb300 50%,#6d4c41)", "fg": "#3e2723", "deko": "🏆"},
    {"id": "x_guldeff", "typ": "effekt", "ikon": "💫", "namn": "Legendglöd", "glod": "legend"},
]
# Husdjur som bara finns i paket
PAKET_DJUR = ["⛄", "🎃", "🐣", "🍓", "🍭", "🕯️", "🚀", "❤️", "👽", "🐲"]
# Paketen. hogtid = finns bara runt högtiden, annars alltid (steg = hur stort djuret måste vara)
PAKET = [
    {"id": "p_start", "namn": "Startpaketet", "ikon": "🎒", "pris": 120, "steg": 0, "saker": ["keps", "k_kyckling", "bubblor"]},
    {"id": "p_jul", "namn": "Julpaketet", "ikon": "🎄", "hogtid": "jul", "pris": 600, "steg": 0, "djur": "⛄", "saker": ["x_julstjarna", "x_juleff", "jul_bg"]},
    {"id": "p_halloween", "namn": "Skräckpaketet", "ikon": "🎃", "hogtid": "halloween", "pris": 600, "steg": 0, "djur": "🎃", "saker": ["x_hexhatt", "x_haleff", "hal_bg"]},
    {"id": "p_pask", "namn": "Påskpaketet", "ikon": "🐣", "hogtid": "pask", "pris": 600, "steg": 0, "djur": "🐣", "saker": ["x_paskhatt", "x_paskbg", "pask_eff"]},
    {"id": "p_midsommar", "namn": "Midsommarpaketet", "ikon": "🍓", "hogtid": "midsommar", "pris": 600, "steg": 0, "djur": "🍓", "saker": ["x_midhatt", "x_mideff", "mid_bg"]},
    {"id": "p_sommarlov", "namn": "Sommarlovspaketet", "ikon": "🍭", "hogtid": "sommarlov", "pris": 600, "steg": 0, "djur": "🍭", "saker": ["x_solhatt", "x_soleff", "sol_bg"]},
    {"id": "p_lucia", "namn": "Luciapaketet", "ikon": "🕯️", "hogtid": "lucia", "pris": 500, "steg": 0, "djur": "🕯️", "saker": ["x_luchatt", "x_luceff", "luc_bg"]},
    {"id": "p_nyar", "namn": "Nyårspaketet", "ikon": "🚀", "hogtid": "nyar", "pris": 600, "steg": 0, "djur": "🚀", "saker": ["x_nyhatt", "x_nyeff", "ny_bg"]},
    {"id": "p_hjartan", "namn": "Kärlekspaketet", "ikon": "❤️", "hogtid": "alla_hjartans", "pris": 500, "steg": 0, "djur": "❤️", "saker": ["x_hjhatt", "x_hjeff", "hj_bg"]},
    {"id": "p_rymd", "namn": "Rymdpaketet", "ikon": "👽", "pris": 1500, "steg": 2, "djur": "👽", "saker": ["x_rymdhatt", "x_rymdeff", "rymd", "k_robot"]},
    {"id": "p_legend", "namn": "Legendpaketet", "ikon": "🐲", "pris": 5000, "steg": 4, "djur": "🐲", "saker": ["x_guldhatt", "x_guldbg", "x_guldeff", "k_drake"]},
]
HOGTID_FORE = 14  # säsongssakerna finns att köpa så många dagar före högtiden


def _pask(ar: int) -> date:
    """Påskdagen (gregoriansk beräkning)."""
    a, b, c = ar % 19, ar // 100, ar % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    man = (h + l - 7 * m + 114) // 31
    dag = ((h + l - 7 * m + 114) % 31) + 1
    return date(ar, man, dag)


def hogtider(ar: int) -> list[dict]:
    """Högtiderna ett år: dagen (som räknas bakåt 2 veckor) och sista dagen sakerna går att köpa."""
    pask = _pask(ar)
    midsommar = next(date(ar, 6, d) for d in range(19, 26) if date(ar, 6, d).weekday() == 4)
    # Skolavslutningen: fredagen i vecka 24 om inget annat är angivet (justera i SKOLAVSLUTNING)
    sommarlov = date.fromisoformat(SKOLAVSLUTNING[ar]) if ar in SKOLAVSLUTNING else date.fromisocalendar(ar, 24, 5)
    lista = [
        ("alla_hjartans", "Alla hjärtans dag", "💖", date(ar, 2, 14), date(ar, 2, 14)),
        ("pask", "Påsk", "🐣", pask - timedelta(days=1), pask + timedelta(days=1)),
        ("sommarlov", "Sommarlov", "☀️", sommarlov, sommarlov + timedelta(days=7)),
        ("midsommar", "Midsommar", "🌼", midsommar, midsommar + timedelta(days=1)),
        ("halloween", "Halloween", "🎃", date(ar, 10, 31), date(ar, 10, 31)),
        ("lucia", "Lucia", "🕯️", date(ar, 12, 13), date(ar, 12, 13)),
        ("jul", "Jul", "🎄", date(ar, 12, 24), date(ar, 12, 26)),
        ("nyar", "Nyår", "🎆", date(ar, 12, 31), date(ar + 1, 1, 1)),
    ]
    return [{"id": i, "namn": n, "ikon": ik, "dag": d.isoformat(), "start": (d - timedelta(days=HOGTID_FORE)).isoformat(),
             "slut": s.isoformat()} for i, n, ik, d, s in lista]


def aktiva_hogtider(dag: date | None = None) -> list[dict]:
    dag = dag or dt_util.now().date()
    iso = dag.isoformat()
    return [h for ar in (dag.year - 1, dag.year) for h in hogtider(ar) if h["start"] <= iso <= h["slut"]]


def nasta_hogtid(dag: date | None = None) -> dict | None:
    dag = dag or dt_util.now().date()
    iso = dag.isoformat()
    kommande = sorted((h for ar in (dag.year, dag.year + 1) for h in hogtider(ar) if h["start"] > iso), key=lambda h: h["start"])
    return kommande[0] if kommande else None


def butik_lista() -> list[dict]:
    """Butikens saker med om de går att köpa just nu."""
    aktiva = {h["id"]: h for h in aktiva_hogtider()}
    return [{**x, "kan_kopas": not x.get("hogtid") or x["hogtid"] in aktiva,
             "slutar": aktiva[x["hogtid"]]["slut"] if x.get("hogtid") in aktiva else None} for x in DJURBUTIK] + [
        {**x, "pris": 0, "steg": 0, "bara_paket": True, "kan_kopas": False} for x in PAKET_SAKER] + [
        {**x, "kan_kopas": True} for x in RUM_SAKER] + [
        {**x, "pris": 0, "steg": 0, "bara_paket": True, "kalla": "pass", "kan_kopas": False} for x in PASS_SAKER] + [
        {**b["sak"], "pris": 0, "steg": 0, "bara_paket": True, "kalla": "boss", "kan_kopas": False} for b in BOSSAR] + [
        {**x, "pris": 0, "steg": 0, "bara_paket": True, "kalla": "gava", "kan_kopas": False} for x in GAVO_SAKER] + [
        {**x, "pris": 0, "steg": 0, "bara_paket": True, "kalla": "penna", "kan_kopas": False} for x in PENNA_SAKER] + [
        {**x, "bara_paket": True, "kalla": "amnesrum", "kan_kopas": False} for x in _amnesrum_saker()]


def _amnesrum_saker() -> list[dict]:
    from . import amnesrum  # sent: amnesrum importerar meriter
    return amnesrum.ALLA_SAKER


def ge_sak(data: dict, sak_id: str) -> bool:
    """Lägg en gåva bland husdjurets saker (om barnet har ett husdjur och inte redan har saken)."""
    d = _m(data).get("djur")
    if not d or sak_id in d.setdefault("agt", []):
        return False
    d["agt"].append(sak_id)
    return True


def _sak(sak_id: str) -> dict | None:
    alla = DJURBUTIK + PAKET_SAKER + RUM_SAKER + PASS_SAKER + GAVO_SAKER + PENNA_SAKER + [b["sak"] for b in BOSSAR] + _amnesrum_saker()
    return next((x for x in alla if x["id"] == sak_id), None)


def paket_lista(data: dict) -> list[dict]:
    """Paketen som syns nu: alltid-paket + högtidspaket under sin säsong."""
    aktiva = {h["id"]: h for h in aktiva_hogtider()}
    d = _m(data).get("djur") or {}
    agt, djur_agda = set(d.get("agt", [])), set(d.get("agda_djur", []))
    ut = []
    for p in PAKET:
        if p.get("hogtid") and p["hogtid"] not in aktiva:
            continue
        # vad det hade kostat styckvis (paketsakerna värderas eftersom de inte säljs separat)
        varde = sum((_sak(x) or {}).get("pris") or (900 if p["steg"] >= 4 else 250) for x in p["saker"])
        varde += (3000 if p["steg"] >= 4 else 800) if p.get("djur") else 0
        ut.append({**p, "varde": max(varde, p["pris"] + 100),
                   "slutar": aktiva[p["hogtid"]]["slut"] if p.get("hogtid") else None,
                   "kopt": (not p.get("djur") or p["djur"] in djur_agda) and all(x in agt for x in p["saker"])})
    return ut


def kop_paket(data: dict, paket_id: str) -> None:
    m = _m(data)
    d = m.get("djur")
    p = next((x for x in paket_lista(data) if x["id"] == paket_id), None)
    if not d or not p:
        raise ValueError("Paketet finns inte just nu.")
    if p["kopt"]:
        raise ValueError("Du har redan allt i paketet.")
    if _djur_steg(data) < p["steg"]:
        raise ValueError(f"{d['namn']} måste bli {DJUR_STEG[p['steg']][1]} först.")
    if m.get("saldo", 0) < p["pris"]:
        raise ValueError(f"Du behöver {p['pris']} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -p["pris"], f"📦 Köpte {p['namn']} {p['ikon']}", None, "📦")
    agt = d.setdefault("agt", [])
    pa = d.setdefault("pa", {})
    for x in p["saker"]:
        if x not in agt:
            agt.append(x)
        sak = _sak(x)
        if sak:
            pa[sak["typ"]] = x  # ta på allt direkt
    if p.get("djur"):
        agda = d.setdefault("agda_djur", [])
        if p["djur"] not in agda:
            agda.append(p["djur"])
        h = next((x for x in d.get("husdjur", []) if x["art"] == p["djur"]), None) or _nytt_djur(data, p["djur"], d.get("namn") or "Kompis")
        _byt_till(data, h)
DJUR_STEG = [(0, "Ägg"), (30, "Bebis"), (150, "Liten"), (400, "Stor"), (800, "Jätte"), (1500, "Legend")]


def aktiv(data: dict, dag: str | None = None) -> None:
    """Barnet har gjort läxarbete en dag: räkna sviten och ge svitbonus."""
    m = _m(data)
    idag = dt_util.now().date().isoformat()
    dag = (dag or idag)[:10]
    if dag == idag and dag not in m["ovningsdagar"]:
        _anvand_skydd(data, dag)
    if dag not in m["ovningsdagar"]:
        m["ovningsdagar"].append(dag)
        m["ovningsdagar"].sort()
        del m["ovningsdagar"][:-400]
    h = _aktivt(data)
    if h and dag > _matad(m, h):  # husdjuret som är med när barnet pluggar blir mätt
        h["matad"] = dag
    n = _streak(m["ovningsdagar"], date.fromisoformat(dag))
    r = m["raknare"]
    r["basta_streak"] = max(r.get("basta_streak", 0), _streak(m["ovningsdagar"]), n)
    if n >= 2:
        ge(data, min(P_STREAK_MAX, n), f"🔥 {n} dagar i rad!", f"streak:{dag}", "🔥")
    if n >= 7 and n % 7 == 0 and m.get("skydd", 0) < SKYDD_MAX:
        if ge(data, 0, f"🛡️ Du fick ett svitskydd för {n} dagar i rad!", f"skydd:{dag}", "🛡️"):
            m["skydd"] = m.get("skydd", 0) + 1
    kolla_utmaning(data)


def _skydd_lucka(m: dict, idag: str) -> tuple[list[str], int]:
    """Missade dagar mellan senaste aktiva dag och idag, och sviten som slutade då."""
    d = date.fromisoformat(idag) - timedelta(days=1)
    lucka = []
    s = set(m["ovningsdagar"])
    while d.isoformat() not in s and len(lucka) <= SKYDD_MAX:
        lucka.append(d.isoformat())
        d -= timedelta(days=1)
    if not lucka or len(lucka) > m.get("skydd", 0):
        return [], 0
    return lucka, _streak(m["ovningsdagar"], d)


def _anvand_skydd(data: dict, idag: str) -> None:
    """Svitskyddet räddar sviten när barnet kommer tillbaka efter en eller två missade dagar."""
    m = _m(data)
    lucka, forra = _skydd_lucka(m, idag)
    if not lucka or forra < 2:
        return
    m["ovningsdagar"].extend(lucka)
    m["ovningsdagar"].sort()
    m.setdefault("skyddade", []).extend(lucka)
    del m["skyddade"][:-60]
    m["skydd"] -= len(lucka)
    ge(data, 0, f"🛡️ Svitskyddet räddade din svit på {forra} dagar!", f"skyddat:{idag}", "🛡️")


# ---------- jobba ikapp: rädda sviten dagen efter en missad dag ----------
IKAPP_P = 30  # stjärnor från läxor och övningar som behövs dagen efter för att rädda sviten
IKAPP_EJ = ("🔥", "🛡️", "🩹", "🐾", "💬", "🛍️")  # bonusar och småsaker räknas inte (plus EJ_SKADA)


def ikapp(data: dict) -> dict | None:
    """Missade barnet igår (men inte dagen innan)? Då kan sviten räddas genom att jobba ikapp idag."""
    m = _m(data)
    idag = dt_util.now().date()
    igar, forrgar = idag - timedelta(days=1), idag - timedelta(days=2)
    s = set(m["ovningsdagar"])
    if igar.isoformat() in s or forrgar.isoformat() not in s or m.get("skydd", 0) >= 1:
        return None  # ingen lucka, för gammal lucka, eller svitskyddet räddar den ändå
    svit = _streak(m["ovningsdagar"], forrgar)
    if svit < 2:
        return None
    i = m.get("ikapp") or {}
    p = i.get("p", 0) if i.get("dag") == idag.isoformat() else 0
    return {"svit": svit, "missad": igar.isoformat(), "p": min(p, IKAPP_P), "mal": IKAPP_P}


def _ikapp_rakna(data: dict, poang: int) -> None:
    st = ikapp(data)
    if not st or poang <= 0:
        return
    m = _m(data)
    idag = dt_util.now().date().isoformat()
    i = m.get("ikapp")
    if not i or i.get("dag") != idag:
        i = m["ikapp"] = {"dag": idag, "p": 0}
    i["p"] += poang
    if i["p"] < IKAPP_P:
        return
    m["ovningsdagar"].append(st["missad"])
    m["ovningsdagar"].sort()
    m.setdefault("ikapp_raddade", []).append(st["missad"])
    del m["ikapp_raddade"][:-60]
    n = _streak(m["ovningsdagar"])
    r = m["raknare"]
    r["basta_streak"] = max(r.get("basta_streak", 0), n)
    ge(data, 0, f"🩹 Du jobbade ikapp! Sviten är räddad: 🔥 {n} dagar i rad", f"ikapp:{idag}", "🩹")
    if idag in m["ovningsdagar"] and n >= 2:  # svitbonusen för idag, nu med hela sviten
        ge(data, min(P_STREAK_MAX, n), f"🔥 {n} dagar i rad!", f"streak:{idag}", "🔥")


# ---------- dagens utmaning ----------


def utmaning(data: dict, dag: str | None = None) -> list[dict]:
    """Dagens utmaning: upp till 3 mål som passar barnets läxor just idag."""
    dag = dag or dt_util.now().date().isoformat()
    glosor = [g for a in data.get("amnen", []) for g in a.get("glosor", [])]
    spelbara = [g for g in glosor if sum(1 for p in g.get("par", []) if len(p) > 1 and str(p[1]).strip()) >= 4]
    mal = []
    for u in data.get("uppdrag", []):
        if u.get("typ") == "hogl":
            d = next((x for x in u.get("dagar", []) if x["datum"] == dag), None)
            if d and not any(x["id"] == "hogl" for x in mal):
                mal.append({"id": "hogl", "ikon": "🗣️", "text": "Läs högt", "klar": d.get("status") in ("ok", "vantar")})
    oppna = [f for f in data.get("forhor", []) if not f.get("klart") or f["klart"][:10] == dag]
    if oppna:
        mal.append({"id": "forhor", "ikon": "📋", "text": "Gör förhöret", "klar": any((f.get("klart") or "")[:10] == dag for f in oppna)})
    prov = [u for u in data.get("uppdrag", []) if u.get("typ") == "prov" and (u.get("datum") or "") > dag and (not u.get("klart") or dag in u.get("studiedagar", []))]
    if prov:
        mal.append({"id": "prov", "ikon": "📝", "text": "Plugga inför provet", "klar": any(dag in u.get("studiedagar", []) for u in prov)})
    if glosor:
        mal.append({"id": "glosor", "ikon": "✏️", "text": "Öva på glosor", "klar": any(dag in g.get("ovat_dagar", []) for g in glosor)})
    if spelbara:
        mal.append({"id": "rekord", "ikon": "⚡", "text": f"Spela Glosrekord ({REKORD_MIN}+ rätt)", "klar": any(dag in g.get("rekord_dagar", []) for g in spelbara)})
    mal = mal[:3]
    return mal if len(mal) >= 2 else []


def kolla_utmaning(data: dict) -> None:
    dag = dt_util.now().date().isoformat()
    mal = utmaning(data, dag)
    if mal and all(x["klar"] for x in mal):
        if ge(data, P_UTMANING, "🎯 Dagens utmaning klar!", f"utmaning:{dag}", "🎯"):
            _rakna(data, "utmaningar")


# ---------- glosrekord ----------


def rekord(data: dict, g: dict, poang: int) -> bool:
    """Ett avslutat Glosrekord-spel. Returnerar True vid nytt personligt rekord."""
    dag = dt_util.now().date().isoformat()
    poang = max(0, min(80, int(poang)))
    gammalt = g.get("rekord", {}).get("poang", 0)
    nytt = poang > gammalt
    if nytt:
        g["rekord"] = {"poang": poang, "dag": dag}
    if poang >= REKORD_MIN:
        rd = g.setdefault("rekord_dagar", [])
        if dag not in rd:
            rd.append(dag)
            del rd[:-60]
        if nytt and gammalt:
            ge(data, P_REKORD, f"⚡ Nytt rekord i {g['namn']}: {poang}!", f"rekord:{g['id']}:{dag}", "⚡")
        aktiv(data, dag)
    r = _m(data)["raknare"]
    r["rekord_max"] = max(r.get("rekord_max", 0), poang)
    _djur_rakna(data, "rekord_max", varde=poang)
    kolla_medaljer(data)
    return nytt


# ---------- husdjuret ----------


def djur(data: dict) -> dict | None:
    m = _m(data)
    d = m.get("djur")
    if not d:
        return None
    intj = _djur_tillvaxt(data)
    steg = max(i for i, (grans, _n) in enumerate(DJUR_STEG) if intj >= grans)
    nasta = DJUR_STEG[steg + 1][0] if steg + 1 < len(DJUR_STEG) else None
    h = _aktivt(data)
    if h:
        humor, sedan = _humor(data, h)
    else:  # äldre data utan husdjurslista
        dagar = sorted(m["ovningsdagar"])
        sedan = (dt_util.now().date() - date.fromisoformat(dagar[-1])).days if dagar else 99
        humor = "glad" if sedan == 0 else "nojd" if sedan == 1 else "hungrig" if sedan == 2 else "ledsen"
    rb = rum_bonus(data)
    hungriga = [x["namn"] for x in husdjur_lista(data) if not x["aktiv"] and x["humor"] in ("hungrig", "ledsen")]
    return {**d, "rum_bonus": rb, "hungriga": hungriga, "slappta": slappta(data), "mat_pris": MAT_PRIS, "rum": _vaning(d)["rum"], "vaningar": vaningar(data), "steg": steg, "steg_namn": DJUR_STEG[steg][1], "nasta": nasta, "intjanat": intj,
            "humor": humor, "sedan": sedan, "form": djur_form(data, steg), "bastis": _kompis_bastis(d), "mina": husdjur_lista(data),
            "element": djur_element(d.get("art"))}


def kolla_medaljer(data: dict) -> None:
    m = _m(data)
    r = dict(m["raknare"])
    r["streak"] = max(r.get("basta_streak", 0), _streak(m["ovningsdagar"]))
    for mid, ikon, namn, _besk, rak, grans in MEDALJER:
        if mid not in m["medaljer"] and r.get(rak, 0) >= grans:
            m["medaljer"][mid] = dt_util.now().date().isoformat()
            ge(data, P_MEDALJ, f"Ny medalj: {namn}", f"medalj:{mid}", ikon)


def niva(intjanat: int) -> dict:
    i = intjanat // NIVA_STEG
    namn = NIVAER[i] if i < len(NIVAER) else f"Legend {i - len(NIVAER) + 2}"
    return {"niva": i + 1, "namn": namn, "kvar": NIVA_STEG - intjanat % NIVA_STEG, "procent": intjanat % NIVA_STEG}


def sammanfattning(data: dict) -> dict:
    m = _m(data)
    mandag = (dt_util.now().date() - timedelta(days=dt_util.now().weekday())).isoformat()
    veckan = sum(x["p"] for x in m["logg"] if x["p"] > 0 and x["tid"][:10] >= mandag)
    idag_iso = dt_util.now().date().isoformat()
    idag_p = sum(x["p"] for x in m["logg"] if x["p"] > 0 and x["tid"][:10] == idag_iso and x.get("ikon") not in ("🔥", "🛡️"))
    return {
        "intjanat": m.get("intjanat", 0),
        "saldo": m.get("saldo", 0),
        "veckan": veckan,
        "niva": niva(m.get("intjanat", 0)),
        "medaljer": m["medaljer"],
        "streak": _streak(m["ovningsdagar"]),
        "streak_idag": dt_util.now().date().isoformat() in m["ovningsdagar"],
        "streak_max": P_STREAK_MAX,
        "idag_p": idag_p,  # ⭐ idag (utan svitbonus): visar barnet att stjärnor inte alltid betyder svitdag
        "skydd": m.get("skydd", 0),
        "skydd_max": SKYDD_MAX,
        "skydd_raddar": (_skydd_lucka(m, dt_util.now().date().isoformat())[1]
                         if dt_util.now().date().isoformat() not in m["ovningsdagar"] else 0),
        "ikapp": ikapp(data),
        "utmaning": utmaning(data),
        "utmaning_p": P_UTMANING,
        "djur": djur(data),
    }


# ---------- händelser ----------


def _senaste_ankomst(veckodag: int, idag: date) -> date:
    return idag - timedelta(days=(idag.weekday() - veckodag) % 7)


def lagt_in(data: dict, amne_id: str, typ: str, glosor: dict | None = None, minsta: bool = False) -> None:
    """Barnet har lagt in glosor/sidor i ett ämne. Matchar mot läxschemat.
    minsta=True: läraren, veckobrevet eller en förälder hade redan lagt in dem, så barnet får minsta belöningen
    (som när man lägger in sent: +P_SENT och en bronskista), aldrig bonusen för i tid."""
    idag = dt_util.now().date()
    har_registrerat(data)
    traff = False
    for s in data.get("schema", []):
        if s.get("amne") != amne_id or s.get("typ") != typ:
            continue
        ankomst = _senaste_ankomst(int(s["kommer"]), idag)
        sen = (idag - ankomst).days
        nyckel = f"lagt_in:{s['id']}:{ankomst.isoformat()}"
        if minsta and sen <= 3:
            traff = True
            ge(data, P_SENT, f"Lade in {s['namn']} (fanns redan)", nyckel, "📥")
            kista_ge(data, "brons", f"{s['namn']} inlagd", f"kista:{nyckel}")
            if sen <= 1:  # läxan finns ju i tid: räknas för veckans koll
                _m(data)["nycklar"].append(f"itid:{s['id']}:{ankomst.isoformat()}")
        elif sen <= 1:
            traff = True
            if ge(data, P_I_TID, f"Lade in {s['namn']} i tid", nyckel, "⏰"):
                _rakna(data, "i_tid")
                _m(data)["nycklar"].append(f"itid:{s['id']}:{ankomst.isoformat()}")
            kista_ge(data, "silver", f"{s['namn']} inlagd i tid", f"kista:{nyckel}")
        elif sen <= 3:
            traff = True
            ge(data, P_SENT, f"Lade in {s['namn']}", nyckel, "📥")
            kista_ge(data, "brons", f"{s['namn']} inlagd", f"kista:{nyckel}")
        aktiv(data)
        # Förhörsdag från schemat fylls i automatiskt på nya glosor.
        if glosor is not None and not glosor.get("forhor") and s.get("forhor") is not None:
            d = ankomst + timedelta(days=(int(s["forhor"]) - ankomst.weekday()) % 7 or 7)
            if d >= idag:
                glosor["forhor"] = d.isoformat()
    if not traff and glosor is not None:  # egen lista som inte finns i läxschemat
        kista_ge(data, "brons", f"{glosor['namn']} inlagd", f"kista:glosor:{glosor['id']}")
    _veckokoll_kolla(data)
    kolla_medaljer(data)


REPETERA_DAGAR = 10  # så länge sedan listan övades för att den ska räknas som repetition
P_REPETERA = 10


def ovat(data: dict, g: dict, ratt: int, av: int, dag: str | None = None, hela: bool = True) -> None:
    """hela = False när barnet bara övade på några ord (svåra ord). Då räknas sviten men inga övningsmeriter,
    annars lönar det sig att göra fel med flit och sedan öva på ett enda ord."""
    """Övning på glosor. dag = när det gjordes (förälder kan registrera övning på papper i efterhand)."""
    m = _m(data)
    idag = date.fromisoformat(dag) if dag else dt_util.now().date()
    dag = idag.isoformat()
    ovade = g.setdefault("ovat_dagar", [])
    fore = [x for x in ovade if x < dag]
    if hela and fore and (idag - date.fromisoformat(fore[-1])).days >= REPETERA_DAGAR:
        # gamla glosor glöms: att repetera en lista man inte har övat på länge ger extra
        ge(data, P_REPETERA, f"🔁 Repeterade {g['namn']}", f"rep:{g['id']}:{dag}", "🔁")
    if dag not in ovade:
        ovade.append(dag)
        ovade.sort()
        del ovade[:-60]
    aktiv(data, dag)
    if not hela:
        kolla_medaljer(data)
        return
    _rakna(data, "ovningar")
    r = m["raknare"]
    for n in range(1, 4):  # max 3 övningar per glosläxa och dag ger meriter
        if ge(data, P_OVNING, f"Övade på {g['namn']}", f"ova:{g['id']}:{dag}:{n}", "✏️"):
            if av and ratt == av:
                ge(data, P_OVNING_ALLA_RATT, "Alla rätt på övningen", f"ova_alla:{g['id']}:{dag}:{n}", "✅")
            break
    if g.get("forhor"):
        try:
            dagar = (date.fromisoformat(g["forhor"]) - idag).days
        except ValueError:
            dagar = -1
        if dagar >= 1:
            tidiga = g.setdefault("tidiga_dagar", [])
            if dag not in tidiga:
                tidiga.append(dag)
            r["tidig_max"] = max(r.get("tidig_max", 0), len(tidiga))
        if dagar >= 2:
            ge(data, P_TIDIGT, f"Övade i god tid före förhöret ({g['namn']})", f"tidig:{g['id']}:{dag}", "🐦")
    kolla_medaljer(data)


def _annat_den_dagen(data: dict, dag: str, utom_gid: str) -> bool:
    """Gjorde barnet något annat i Skolan den dagen (så att sviten ska stå kvar)?"""
    for a in data.get("amnen", []):
        for g in a.get("glosor", []):
            if g["id"] != utom_gid and dag in g.get("ovat_dagar", []):
                return True
    if any((f.get("klart") or "")[:10] == dag for f in data.get("forhor", [])):
        return True
    for u in data.get("uppdrag", []):
        if (u.get("klart") or "")[:10] == dag or dag in u.get("studiedagar", []):
            return True
        if any(d.get("datum") == dag and d.get("status") == "ok" for d in u.get("dagar", [])):
            return True
    return False


def angra_ovning(data: dict, g: dict, dag: str) -> int:
    """Förälder bockar ur en övningsdag: ta bort dagen och dra tillbaka meriterna den gav."""
    m = _m(data)
    if dag not in g.get("ovat_dagar", []):
        raise ValueError("Den dagen är inte registrerad.")
    g["ovat_dagar"].remove(dag)
    if dag in g.get("tidiga_dagar", []):
        g["tidiga_dagar"].remove(dag)
    belopp = {f"tidig:{g['id']}:{dag}": P_TIDIGT}
    for n in range(1, 4):
        belopp[f"ova:{g['id']}:{dag}:{n}"] = P_OVNING
        belopp[f"ova_alla:{g['id']}:{dag}:{n}"] = P_OVNING_ALLA_RATT
    if not _annat_den_dagen(data, dag, g["id"]) and dag in m["ovningsdagar"]:
        belopp[f"streak:{dag}"] = min(P_STREAK_MAX, _streak(m["ovningsdagar"], date.fromisoformat(dag)))
        m["ovningsdagar"].remove(dag)
    summa = 0
    for nyckel, p in belopp.items():
        if nyckel in m["nycklar"]:
            m["nycklar"].remove(nyckel)
            summa += p
    r = m["raknare"]
    r["ovningar"] = max(0, r.get("ovningar", 0) - 1)
    _djur_rakna(data, "ovningar", -1)
    if summa:
        m["logg"].append({"tid": dt_util.now().isoformat(timespec="minutes"), "p": -summa,
                          "orsak": f"Borttagen övning på {g['namn']} ({dag})", "ikon": "↩️"})
        m["intjanat"] = max(0, m.get("intjanat", 0) - summa)
        h = _aktivt(data)
        if h:
            h["tillvaxt"] = max(0, h.get("tillvaxt", 0) - summa)
        m["saldo"] = m.get("saldo", 0) - summa
    return summa


def forhor_klart(data: dict, f: dict) -> None:
    aktiv(data, f.get("klart"))
    ratt = sum(1 for x in f["svar"] if x["ratt"])
    n = len(f["fragor"])
    if ratt:
        ge(data, ratt * P_FORHOR_RATT, f"Förhör {f['namn']}: {ratt} av {n} rätt", f"forhor:{f['id']}", "📋")
    if n and ratt == n:
        ge(data, P_FORHOR_ALLA, "Alla rätt på förhöret!", f"forhor_alla:{f['id']}", "🎯")
        _rakna(data, "full_pott")
    if not f.get("manuell") and (f.get("klart") or "")[:10] == (f.get("skapad") or "")[:10]:
        if ge(data, P_FORHOR_DIREKT, "Gjorde förhöret direkt", f"forhor_direkt:{f['id']}", "⚡"):
            _rakna(data, "forhor_direkt")
    kolla_medaljer(data)


def vantande(data: dict) -> list[dict]:
    """Läxor enligt schemat som kom idag eller igår och inte är inlagda än (ger full merit)."""
    idag = dt_util.now().date()
    nycklar = set(_m(data)["nycklar"])
    ut = []
    for s in data.get("schema", []):
        ankomst = _senaste_ankomst(int(s["kommer"]), idag)
        if ankomst.isoformat() < s.get("fran", SCHEMA_START):
            continue
        if (idag - ankomst).days <= 1 and f"lagt_in:{s['id']}:{ankomst.isoformat()}" not in nycklar:
            ut.append({**s, "idag": ankomst == idag})
    return ut


def forslag(data: dict) -> list[str]:
    """Saker barnet kan göra nu för att få meriter, viktigast först."""
    idag = dt_util.now().date()
    dag = idag.isoformat()
    m = _m(data)
    ut: list[str] = []
    for s in vantande(data):
        ut.append(f"Lägg in {s['namn']} i Skolan: +{P_I_TID} ⭐")
    for u in data.get("uppdrag", []):
        if u.get("klart"):
            continue
        if u["typ"] == "hogl":
            d = next((x for x in u.get("dagar", []) if x["datum"] == dag), None)
            if d and d.get("status") not in ("ok", "vantar"):
                ut.append(f"Läs högt ur {u['namn']} för mamma eller pappa idag: +{P_HOGL_DAG} ⭐")
        elif u["typ"] == "skriv" and not u.get("vantar") and u["datum"] >= dag:
            ut.append(f"Gör {u['namn']} senast {VECKODAGAR[date.fromisoformat(u['datum']).weekday()]}: +{P_SKRIV_I_TID} ⭐")
    for u in sorted(data.get("uppdrag", []), key=lambda x: x["datum"]):
        if u.get("klart") or u["datum"] < dag or not u.get("sidor") or u["typ"] in ("hogl", "skriv"):
            continue
        p = P_LAS_I_TID if u["typ"] == "las" else P_PROV_KLART
        if u.get("allt_last"):
            ut.append(f"Gör kontrollfrågorna för {u['namn']}: +{p} ⭐")
        else:
            ut.append(f"Läs vidare i {u['namn']} ({u.get('lasta', 0)}/{len(u['sidor'])} sidor), klart senast {u['datum'][5:]}: +{p} ⭐")
    for f in data.get("forhor", []):
        if f.get("status") != "klart":
            ut.append(f"Gör förhöret {f['namn']}: upp till +{len(f['fragor']) * P_FORHOR_RATT + P_FORHOR_ALLA} ⭐")
    kommande = []
    for a in data.get("amnen", []):
        for g in a.get("glosor", []):
            try:
                dagar = (date.fromisoformat(g["forhor"]) - idag).days if g.get("forhor") else None
            except ValueError:
                dagar = None
            if dagar is not None and 0 <= dagar <= 7:
                kommande.append((dagar, g))
    for dagar, g in sorted(kommande, key=lambda x: x[0]):
        ovat_idag = f"ova:{g['id']}:{dag}:1" in m["nycklar"]
        if dagar == 0:
            continue
        if dagar == 1:
            ut.append(f"Förhör imorgon i {g['namn']}! Öva en sista gång: +{P_OVNING} ⭐")
        elif not ovat_idag:
            ut.append(f"Öva på {g['namn']} nu: +{P_OVNING + P_TIDIGT} ⭐ (bonus för att du är i god tid)")
    streak = _streak(m["ovningsdagar"])
    ik = ikapp(data)
    if ik:
        ut.insert(0, f"🩹 Jobba ikapp! Du missade igår, men din 🔥 {ik['svit']}-dagars svit kan räddas: tjäna {ik['mal']} ⭐ med läxor och övningar idag ({ik['p']}/{ik['mal']}).")
    elif dag not in m["ovningsdagar"]:
        if streak:
            ut.insert(0, f"Rädda din 🔥 {streak}-dagars svit: gör något i Skolan idag! +{min(P_STREAK_MAX, streak + 1)} ⭐")
        else:
            ut.append("Starta en 🔥 svit: gör något i Skolan varje dag, bonusen växer för varje dag!")
    r = dict(m["raknare"])
    r["streak"] = streak
    for mid, ikon, namn, _b, rak, grans in MEDALJER:
        if mid not in m["medaljer"] and 0 < grans - r.get(rak, 0) <= 3 and rak in ("ovningar", "streak", "i_tid"):
            kvar = grans - r.get(rak, 0)
            vad = {"ovningar": "övning", "streak": "dag i rad", "i_tid": "läxa i tid"}[rak]
            ut.append(f"{kvar} {vad}{'ar' if kvar > 1 and rak != 'streak' else ''} kvar till medaljen {ikon} {namn} (+{P_MEDALJ} ⭐)")
            break
    if not ut:
        ut.append(f"Öva på några glosor: +{P_OVNING} ⭐ per övning")
    return ut



def uppdrag_klart(data: dict, u: dict) -> None:
    idag = (u.get("klart") or dt_util.now().isoformat())[:10]  # dagen det blev klart (kan vara registrerat i efterhand)
    if u["typ"] != "hogl":
        aktiv(data, idag)
    i_tid = idag <= u["datum"] if u["typ"] in ("las", "skriv") else idag < u["datum"]
    if u["typ"] == "las":
        if ge(data, P_LAS_I_TID if i_tid else P_LAS_SENT, f"Läste {u['namn']}{' i tid' if i_tid else ''}", f"las:{u['id']}", "📖"):
            _rakna(data, "las_klara")
    elif u["typ"] == "skriv":
        ge(data, P_SKRIV_I_TID if i_tid else P_SKRIV_SENT, f"Gjorde {u['namn']}{' i tid' if i_tid else ''}", f"skriv:{u['id']}", "✍️")
    elif i_tid:
        if ge(data, P_PROV_KLART, f"Pluggat klart inför provet {u['namn']}", f"prov:{u['id']}", "📝"):
            _rakna(data, "prov_klara")
    kolla_medaljer(data)


def prov_studiedag(data: dict, u: dict, dag: str | None = None) -> None:
    idag = date.fromisoformat(dag) if dag else dt_util.now().date()
    try:
        dagar = (date.fromisoformat(u["datum"]) - idag).days
    except ValueError:
        return
    if dagar >= 1:
        dagar_lista = u.setdefault("studiedagar", [])
        if idag.isoformat() not in dagar_lista:
            dagar_lista.append(idag.isoformat())
            aktiv(data, idag.isoformat())
            if len(dagar_lista) <= 5:
                ge(data, P_PROV_DAG, f"Pluggade inför provet {u['namn']}", f"provdag:{u['id']}:{idag.isoformat()}", "📚")
                kolla_medaljer(data)


# Provresultat som en förälder lägger in. Belöningen beror på andelen rätt (eller betyget).
PROV_BETYG = {"A": 1.0, "B": 0.9, "C": 0.8, "D": 0.7, "E": 0.6, "F": 0.0}
PROV_BELONING = [(0.9, 50, "Toppresultat"), (0.75, 30, "Mycket bra resultat"), (0.6, 15, "Bra resultat")]


def prov_andel(res: dict) -> float | None:
    if res.get("max"):
        return max(0.0, min(1.0, res["poang"] / res["max"]))
    return PROV_BETYG.get(res.get("betyg"))


def prov_beloning(andel: float | None) -> tuple[int, str]:
    for grans, p, text in PROV_BELONING:
        if andel is not None and andel >= grans - 1e-9:
            return p, text
    return 0, ""


def prov_resultat(data: dict, u: dict, res: dict | None) -> int:
    """Sätt (eller ta bort, res=None) provresultatet. Ändras resultatet justeras meriterna. Returnerar nya meriter."""
    gammal = u.get("resultat") or {}
    fore = int(gammal.get("p", 0))
    if res is None:
        u.pop("resultat", None)
        if fore:
            ge(data, -fore, f"Provresultatet för {u['namn']} togs bort", None, "➖")
        return -fore
    andel = prov_andel(res)
    p, text = prov_beloning(andel)
    res["p"] = p
    res["andel"] = round(andel, 3) if andel is not None else None
    res["topp"] = gammal.get("topp", False)
    u["resultat"] = res
    diff = p - fore
    if diff > 0:
        ge(data, diff, f"{text} på provet {u['namn']}!" if not fore else f"Bättre provresultat på {u['namn']}", None, "📝")
    elif diff < 0:
        ge(data, diff, f"Ändrat provresultat på {u['namn']}", None, "➖")
    if andel is not None and andel >= 0.9 - 1e-9 and not res["topp"]:
        res["topp"] = True
        _rakna(data, "prov_topp")
        kolla_medaljer(data)
    return diff


# Barnet fotar en bok (sidorna blir e-bok). Lön efter att en förälder har kollat fotona.
FOTO_SIDOR_PER_STJARNA = 2  # 1 ⭐ per 2 nya sidor
FOTO_MAX_PER_BOK = 50
FOTO_MIN_SIDOR = 10  # så många nya sidor behövs för att be om lön


def foto_obetalda(b: dict) -> list[str]:
    betalda = set(b.get("foto_betalda", []))
    return [f for f in b.get("barn_sidor", []) if f in b.get("sidor", []) and f not in betalda]


def foto_pris(b: dict, n: int | None = None) -> int:
    n = len(foto_obetalda(b)) if n is None else n
    return max(0, min(n // FOTO_SIDOR_PER_STJARNA, FOTO_MAX_PER_BOK - int(b.get("foto_lon", 0))))


def foto_lon(data: dict, b: dict) -> int:
    nya = foto_obetalda(b)
    p = foto_pris(b, len(nya))
    b.setdefault("foto_betalda", []).extend(nya)
    b["foto_lon"] = int(b.get("foto_lon", 0)) + p
    if p:
        ge(data, p, f"Fotade {len(nya)} sidor i {b['namn']}", None, "📸")
        _rakna(data, "foto_sidor", len(nya))
        kolla_medaljer(data)
    return p


P_TIPS = 1  # ett tips i en övning (nästa bokstav) kostar så här många meriter


P_FORSOK = 1  # varje försök efter de 2 gratis på samma ord i en övning
FORSOK_GRATIS = 2


def kop_tips(data: dict, typ: str = "tips") -> None:
    """Köp ett tips (💡) eller ett extra försök (🔁) i en övning."""
    m = _m(data)
    pris, ikon = (P_FORSOK, "🔁") if typ == "forsok" else (P_TIPS, "💡")
    if m.get("saldo", 0) < pris:
        raise ValueError(f"Inte rätt. Du behöver {pris} ⭐ för att kolla fler fel svar. Tryck Visa svaret." if typ == "forsok"
                         else f"Du behöver {pris} ⭐ för ett tips.")
    nu = dt_util.now().isoformat(timespec="minutes")
    sista = m["logg"][-1] if m["logg"] else None
    text = (lambda n: f"🔁 {n} extra försök i övningar") if typ == "forsok" else (lambda n: f"💡 {n} tips i övningar")
    if sista and sista.get("ikon") == ikon and sista["tid"][:13] == nu[:13]:  # samla samma timme på en rad
        sista["p"] -= pris
        sista["n"] = sista.get("n", 1) + 1
        sista["orsak"] = text(sista["n"])
        m["saldo"] = m.get("saldo", 0) - pris
    else:
        ge(data, -pris, "🔁 Extra försök i en övning" if typ == "forsok" else "💡 Tips i en övning", None, ikon)


def registrerat(data: dict, u: dict, minsta: bool = False) -> None:
    """Barnet lade in ett prov eller en läxa. minsta=True: läraren, veckobrevet eller en förälder hade redan lagt in den,
    så barnet får den minsta belöningen (en bronskista) i stället för bonus för god tid."""
    idag = dt_util.now().date()
    try:
        dagar = (date.fromisoformat(u["datum"]) - idag).days
    except ValueError:
        return
    if minsta:
        har_registrerat(data)
        if dagar >= 0:
            kista_ge(data, "brons", f"{'Provet' if u['typ'] == 'prov' else 'Läxan'} {u['namn']} inlagd (fanns redan)", f"kista:{u['id']}")
        return
    if u["typ"] == "prov" and dagar >= 3:
        ge(data, P_REG_PROV, f"Registrerade provet {u['namn']} i god tid", f"regprov:{u['id']}", "🗓️")
    har_registrerat(data)
    if dagar >= 0:
        typ = "guld" if u["typ"] == "prov" and dagar >= 7 else "silver" if dagar >= 3 else "brons"
        kista_ge(data, typ, f"{'Provet' if u['typ'] == 'prov' else 'Läxan'} {u['namn']} {'inlagt' if u['typ'] == 'prov' else 'inlagd'}", f"kista:{u['id']}")



# ---------- rättvis topplista ----------
# Veckopoäng = medel av
#  A) andel av veckans egna läxor som klarats i tid (förhör räknas med sitt resultat)
#  B) insats: meriter hittills i veckan jämfört med snittet av de 4 senaste veckorna vid samma tidpunkt
#     (lika = 50, dubbelt = 100). Snittet gör att det inte lönar sig att slappa en vecka för att "förbättra" nästa.
#     Den som håller 100 % läxor i tid vecka efter vecka får full insats (100), så 100 % är aldrig en nackdel.
# + bonus: 5 poäng per perfekt vecka i rad (100 % i tid), max 20. Därför kan poängen bli över 100.

PERFEKT_BONUS = 5
PERFEKT_MAX = 20


def _andel_vecka(data: dict, mandag: date, tom: date) -> tuple[int | None, int, float]:
    """Andel (0–100) av läxorna som skulle vara klara mellan mandag och tom, antal, antal klarade."""
    nycklar = set(_m(data)["nycklar"])
    m_iso, t_iso = mandag.isoformat(), tom.isoformat()
    sondag = mandag + timedelta(days=6)
    poster: list[float] = []
    for s in data.get("schema", []):
        ankomst = mandag + timedelta(days=int(s["kommer"]))
        if ankomst > tom or ankomst.isoformat() < s.get("fran", SCHEMA_START):
            continue
        klar = f"itid:{s['id']}:{ankomst.isoformat()}" in nycklar
        if klar or (tom - ankomst).days > 1:  # räknas först när tiden har gått ut
            poster.append(1.0 if klar else 0.0)
    for u in data.get("uppdrag", []):
        if u.get("typ") == "hogl":  # högläsning: varje dag räknas för sig
            for d in u.get("dagar", []):
                if m_iso <= d["datum"] <= t_iso:
                    if d.get("status") == "ok":
                        poster.append(1.0)
                    elif d["datum"] < t_iso:
                        poster.append(0.0)
            continue
        klart = (u.get("klart") or "")[:10]
        if klart and m_iso <= klart <= sondag.isoformat() and klart <= t_iso:
            poster.append(1.0 if klart <= u["datum"] else 0.5)
        elif (not klart or klart > t_iso) and m_iso <= u["datum"] < t_iso:
            poster.append(0.0)
    # Förhör som föräldrar skickar är övning, inte egna läxor. De ger meriter men räknas inte här.
    for a in data.get("amnen", []):
        for g in a.get("glosor", []):
            d = g.get("forhor") or ""
            if m_iso <= d <= t_iso:
                poster.append(1.0 if any(x < d for x in g.get("tidiga_dagar", [])) else 0.0)
    if not poster:
        return None, 0, 0.0
    return round(100 * sum(poster) / len(poster)), len(poster), round(sum(poster), 1)


def veckoresultat(data: dict) -> dict:
    nu = dt_util.now()
    idag = nu.date()
    mandag = idag - timedelta(days=idag.weekday())
    m = _m(data)

    andel, antal, klara = _andel_vecka(data, mandag, idag)

    # Perfekta veckor i rad före den här (veckor utan läxor bryter inte svit).
    perfekta = 0
    for k in range(1, 13):
        mv = mandag - timedelta(days=7 * k)
        a, n, _ = _andel_vecka(data, mv, mv + timedelta(days=6))
        if a is None:
            continue
        if a == 100:
            perfekta += 1
        else:
            break

    def _summa(fran, till) -> int:
        f, t = fran.isoformat(timespec="minutes"), till.isoformat(timespec="minutes")
        return sum(x["p"] for x in m["logg"] if x["p"] > 0 and f <= x["tid"] <= t)

    start = nu.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=idag.weekday())
    denna = _summa(start, nu)
    tidigare = [_summa(start - timedelta(days=7 * k), nu - timedelta(days=7 * k)) for k in range(1, 5)]
    snitt = round(sum(tidigare) / 4)
    if denna == 0 and snitt == 0:
        insats = None
    else:
        insats = round(min(100, 50 * denna / max(snitt, 10)))
    if andel == 100 and perfekta >= 1:
        insats = 100  # håller man 100 % är det full insats

    delar = [x for x in (andel, insats) if x is not None]
    bonus = min(PERFEKT_MAX, PERFEKT_BONUS * perfekta) if andel == 100 else 0
    return {
        "poang": (round(sum(delar) / len(delar)) if delar else 0) + bonus,
        "andel": andel,
        "antal": antal,
        "klara": klara,
        "forbattring": insats,
        "denna": denna,
        "forra": snitt,
        "perfekta": perfekta if andel == 100 else 0,
        "bonus": bonus,
    }



def jamfor(data: dict) -> dict:
    """Siffror som syskonen kan jämföra på topplistan: den här veckan och totalt."""
    m = _m(data)
    idag = dt_util.now().date()
    mandag = (idag - timedelta(days=idag.weekday())).isoformat()
    fh = [f for f in data.get("forhor", []) if f.get("status") == "klart" and (f.get("klart") or "")[:10] >= mandag]
    n = sum(len(f.get("fragor", [])) for f in fh)
    ratt = sum(1 for f in fh for x in f.get("svar", []) if x.get("ratt"))
    r = m.get("raknare", {})
    return {
        "dagar": sum(1 for d in m["ovningsdagar"] if d >= mandag),
        "dagar_av": idag.weekday() + 1,
        "forhor": len(fh),
        "forhor_ratt": round(100 * ratt / n) if n else None,
        "glosor": sum(1 for a in data.get("amnen", []) for g in a.get("glosor", []) for d in g.get("ovat_dagar", []) if d >= mandag),
        "medaljer": len(m.get("medaljer", {})),
        "basta_streak": max(r.get("basta_streak", 0), _streak(m["ovningsdagar"])),
        "ovningar": r.get("ovningar", 0),
        "rekord": r.get("rekord_max", 0),
    }


def topp_nyckel(v: dict) -> tuple:
    """Ordningen på topplistan. Vid lika veckopoäng avgör läxor klara i tid och sedan veckans stjärnor."""
    return (v["poang"], v["klara"], v["denna"])


def schema_status(data: dict) -> list[dict]:
    """Veckans läxor enligt schemat och om de är gjorda (för föräldrarnas registrering)."""
    idag = dt_util.now().date()
    mandag = idag - timedelta(days=idag.weekday())
    nycklar = set(_m(data)["nycklar"])
    ut = []
    for s in data.get("schema", []):
        ankomst = mandag + timedelta(days=int(s["kommer"]))
        a = ankomst.isoformat()
        if a < s.get("fran", SCHEMA_START):
            continue
        if f"itid:{s['id']}:{a}" in nycklar:
            status = "i_tid"
        elif f"lagt_in:{s['id']}:{a}" in nycklar:
            status = "sent"
        elif ankomst > idag:
            status = "kommande"
        else:
            status = "ej"
        ut.append({"id": s["id"], "namn": s["namn"], "ankomst": a, "status": status})
    return ut


def manuell_schema(data: dict, schema_id: str, ankomst: str, i_tid: bool) -> None:
    s = next((x for x in data.get("schema", []) if x["id"] == schema_id), None)
    if not s:
        raise ValueError("Okänd läxa.")
    nyckel = f"lagt_in:{s['id']}:{ankomst}"
    if i_tid:
        if ge(data, P_I_TID, f"{s['namn']} gjord i tid (registrerad av förälder)", nyckel, "⏰"):
            _rakna(data, "i_tid")
        _m(data)["nycklar"].append(f"itid:{s['id']}:{ankomst}")
    else:
        ge(data, P_SENT, f"{s['namn']} gjord (registrerad av förälder)", nyckel, "📥")
    _veckokoll_kolla(data)
    kolla_medaljer(data)


def hogl_ok(data: dict, u: dict, datum: str) -> None:
    """En dags högläsning är godkänd av en förälder."""
    aktiv(data, datum)
    ge(data, P_HOGL_DAG, f"Läste högt: {u['namn']} ({VECKODAGAR[date.fromisoformat(datum).weekday()]})", f"hogl:{u['id']}:{datum}", "🗣️")
    if u.get("dagar") and all(d.get("status") == "ok" for d in u["dagar"]):
        u["klart"] = max(d["datum"] for d in u["dagar"]) + "T18:00"
        if ge(data, P_HOGL_ALLA, f"Läst högt alla dagar: {u['namn']}!", f"hogl_alla:{u['id']}", "🌟"):
            _rakna(data, "las_klara")
    kolla_medaljer(data)


def _djur_tillvaxt(data: dict) -> int:
    h = _aktivt(data)
    return h.get("tillvaxt", 0) if h else _m(data).get("intjanat", 0)


def _djur_steg(data: dict) -> int:
    intj = _djur_tillvaxt(data)
    return max(i for i, (grans, _n) in enumerate(DJUR_STEG) if intj >= grans)


def djur_valj(data: dict, art: str, namn: str, hid: str | None = None) -> None:
    """Välj första djuret (gratis), döp om, byt till ett eget djur (gratis) eller skaffa ett nytt (kostar)."""
    m = _m(data)
    d = m.get("djur")
    namn = (namn or "").strip()[:20]
    if not d:
        if art not in DJUR:
            raise ValueError("Okänt djur.")
        m["djur"] = {"art": art, "namn": namn or "Kompis", "agt": [], "pa": {}, "husdjur": []}
        h = _nytt_djur(data, art, namn or "Kompis")
        m["djur"]["aktiv"] = h["id"]
        return
    egna = d.setdefault("husdjur", [])
    h = next((x for x in egna if x["id"] == hid), None) if hid else None
    if hid and not h:
        raise ValueError("Det husdjuret har du inte.")
    if not h and art == d.get("art"):
        h = _aktivt(data)
    if h:
        if namn and h["id"] == d.get("aktiv"):
            h["namn"] = d["namn"] = namn
        elif h["id"] != d.get("aktiv"):
            if namn:
                h["namn"] = namn
            _byt_till(data, h)
        return
    # ett nytt husdjur
    if any(x["art"] == art for x in egna):
        raise ValueError("Det djuret har du redan. Byt till det i stället.")
    if art in PAKET_DJUR:
        if art not in d.get("agda_djur", []):
            raise ValueError("Det djuret finns bara i ett paket.")
    elif art not in DJUR:
        raise ValueError("Okänt djur.")
    else:
        if m.get("saldo", 0) < P_NYTT_DJUR:
            raise ValueError(f"Ett nytt husdjur kostar {P_NYTT_DJUR} ⭐ (du har {m.get('saldo', 0)}).")
        ge(data, -P_NYTT_DJUR, f"🥚 Skaffade ett nytt husdjur {art}", None, "🛍️")
    _byt_till(data, _nytt_djur(data, art, namn or "Kompis"))


# ---------- mat: varje husdjur behöver tas om hand ----------
# Husdjuret som är med när barnet pluggar blir mätt. De andra måste matas varje dag (kostar ⭐) eller få vara med
# när barnet pluggar. Hungriga husdjur slåss sämre, och ledsna vill inte följa med till arenan.
MAT_PRIS = 5
HUNGRIG_KRAFT = 0.8


def _matad(m: dict, h: dict) -> str:
    """Senaste dagen husdjuret fick mat. Husdjur från före maten räknas från senaste pluggdagen."""
    if h.get("matad"):
        return h["matad"]
    dagar = sorted(m.get("ovningsdagar") or [])
    return dagar[-1] if dagar else (h.get("skapad") or "")[:10]


def _humor(data: dict, h: dict) -> tuple[str, int]:
    m = _m(data)
    md = _matad(m, h)
    try:
        sedan = (dt_util.now().date() - date.fromisoformat(md[:10])).days
    except ValueError:
        sedan = 99
    v = next((x for x in _vaningar(m["djur"]) if x.get("hid") == h["id"]), None)
    s = sedan - 1 if v and _bonus_av(v["rum"])["mys"] and sedan >= 2 else sedan  # ett mysigt rum: hungrig en dag senare
    return ("glad" if s <= 0 else "nojd" if s == 1 else "hungrig" if s == 2 else "ledsen"), sedan


def mata(data: dict, hid: str) -> None:
    m = _m(data)
    d = m.get("djur") or {}
    h = next((x for x in d.get("husdjur", []) if x["id"] == hid), None)
    if not h:
        raise ValueError("Det husdjuret har du inte.")
    if h["id"] == d.get("aktiv"):
        raise ValueError(f"{h['namn']} blir mätt när du pluggar.")
    idag = dt_util.now().date().isoformat()
    if _matad(m, h) >= idag:
        raise ValueError(f"{h['namn']} är redan mätt idag.")
    if m.get("saldo", 0) < MAT_PRIS:
        raise ValueError(f"Mat kostar {MAT_PRIS} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -MAT_PRIS, f"🍖 Matade {h['namn']} {h['art']}", None, "🛍️")
    h["matad"] = idag


def djur_slapp(data: dict, hid: str) -> None:
    """Släpp ett husdjur (det flyttar till ett nytt hem). Det går inte att ångra."""
    m = _m(data)
    d = m.get("djur") or {}
    egna = d.get("husdjur", [])
    h = next((x for x in egna if x["id"] == hid), None)
    if not h:
        raise ValueError("Det husdjuret har du inte.")
    if len(egna) < 2:
        raise ValueError("Du kan inte släppa ditt enda husdjur.")
    if h["id"] == d.get("aktiv"):
        _byt_till(data, next(x for x in egna if x["id"] != hid))
    egna.remove(h)
    vaning = None
    for i, v in enumerate(_vaningar(d)):
        if v.get("hid") == hid:
            v["hid"], vaning = None, i
    # sparas en tid så att en förälder kan låta barnet ångra sig
    d["slappta"] = (d.get("slappta", []) + [{"h": h, "vaning": vaning, "tid": dt_util.now().isoformat(timespec="minutes")}])[-SLAPPTA_MAX:]
    ge(data, 0, f"👋 {h['namn']} {h['art']} flyttade till ett nytt hem", None, "👋")


SLAPPTA_MAX = 5


def slappta(data: dict) -> list[dict]:
    d = _m(data).get("djur") or {}
    return [{"id": x["h"]["id"], "art": x["h"]["art"], "namn": x["h"]["namn"], "tid": x["tid"],
             "steg_namn": DJUR_STEG[max(i for i, (g, _n) in enumerate(DJUR_STEG) if x["h"].get("tillvaxt", 0) >= g)][1]}
            for x in d.get("slappta", [])]


def djur_ater(data: dict, hid: str) -> str:
    """Föräldern låter barnet ångra sig: husdjuret kommer tillbaka med allt det hade."""
    d = _m(data).get("djur") or {}
    x = next((y for y in d.get("slappta", []) if y["h"]["id"] == hid), None)
    if not x:
        raise ValueError("Det husdjuret finns inte bland de släppta.")
    h = x["h"]
    if any(y["art"] == h["art"] for y in d.get("husdjur", [])):
        raise ValueError(f"Barnet har redan ett {h['art']}. Släpp det först om {h['namn']} ska komma tillbaka.")
    d["slappta"].remove(x)
    h["matad"] = dt_util.now().date().isoformat()  # kommer hem mätt
    d.setdefault("husdjur", []).append(h)
    v = _vaningar(d)
    if x["vaning"] is not None and x["vaning"] < len(v) and not v[x["vaning"]].get("hid"):
        v[x["vaning"]]["hid"] = h["id"]
    ge(data, 0, f"🏠 {h['namn']} {h['art']} kom tillbaka hem", None, "🏠")
    return h["namn"]


def husdjur_lista(data: dict) -> list[dict]:
    d = _m(data).get("djur") or {}
    ut = []
    idag = dt_util.now().date().isoformat()
    for h in d.get("husdjur", []):
        t = h.get("tillvaxt", 0)
        steg = max(i for i, (grans, _n) in enumerate(DJUR_STEG) if t >= grans)
        humor, sedan = _humor(data, h)
        ut.append({"id": h["id"], "art": h["art"], "namn": h["namn"], "steg": steg, "steg_namn": DJUR_STEG[steg][1],
                   "humor": humor, "sedan": sedan, "matad_idag": _matad(_m(data), h) >= idag,
                   "form": _form_av(h.get("raknare", {}), steg), "aktiv": h["id"] == d.get("aktiv"), "element": djur_element(h["art"])})
    return ut


def husdjur_stats(data: dict) -> list[dict]:
    """Statistik för alla barnets husdjur (för föräldrasidan). Inaktiva djur räknas fram på en kopia, som om man bytt till dem."""
    import copy

    d = _m(data).get("djur") or {}
    ut = []
    for h in d.get("husdjur", []):
        kopia = copy.deepcopy(data)
        hk = next(x for x in _m(kopia)["djur"]["husdjur"] if x["id"] == h["id"])
        _byt_till(kopia, hk)
        mk = _m(kopia)
        t = hk.get("tillvaxt", 0)
        steg = max(i for i, (grans, _n) in enumerate(DJUR_STEG) if t >= grans)
        nasta = DJUR_STEG[steg + 1][0] if steg + 1 < len(DJUR_STEG) else None
        liv, mx = djur_liv(kopia)
        r = hk.get("raknare", {})
        nivaer = mk.get("attack_niva", {})
        ut.append({
            "id": h["id"], "art": h["art"], "namn": h["namn"], "aktiv": h["id"] == d.get("aktiv"), "skapad": h.get("skapad"),
            "steg": steg, "steg_namn": DJUR_STEG[steg][1], "tillvaxt": t, "nasta": nasta, "form": _form_av(r, steg),
            "element": djur_element(h["art"]), "niva": djur_niva(kopia)["niva"], "cp": djur_cp(kopia), "liv": liv, "liv_max": mx,
            "attacker": [{"ikon": a["ikon"], "namn": a["namn"], "niva": nivaer.get(a["id"], 1)} for a in ATTACKER if a["id"] in mk.get("attacker", [])],
            "kompisar": [f"{(_sak(x) or {}).get('ikon', '')} {(_sak(x) or {}).get('namn', x)}" for x in mk["djur"].get("agt", []) if _ar_kompis(x)],
            "raknare": {k: r.get(k, 0) for k in FORM_RAKNARE},
        })
    return ut


def djur_kop(data: dict, sak_id: str, vaning=None) -> None:
    m = _m(data)
    d = m.get("djur")
    sak = next((x for x in DJURBUTIK + RUM_SAKER if x["id"] == sak_id), None)
    if not d or not sak:
        raise ValueError("Det finns inte.")
    agt = d.setdefault("agt", [])
    if sak_id in agt and not (sak["typ"] == "rum" and _rum_ledig(d, sak_id) <= 0):
        raise ValueError("Du har redan den.")
    if sak.get("hogtid") and sak["hogtid"] not in {h["id"] for h in aktiva_hogtider()}:
        raise ValueError("Den finns bara att köpa runt högtiden.")
    if _djur_steg(data) < sak["steg"]:
        raise ValueError(f"{d['namn']} måste bli {DJUR_STEG[sak['steg']][1]} först.")
    if m.get("saldo", 0) < sak["pris"]:
        raise ValueError(f"Du behöver {sak['pris']} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -sak["pris"], f"🛍️ Köpte {sak['namn']} {sak['ikon']} till {d['namn']}", None, "🛍️")
    if sak["typ"] == "rum":
        ant = d.setdefault("rum_antal", {})
        ant[sak_id] = _rum_agda(d, sak_id) + 1
        if sak_id not in agt:
            agt.append(sak_id)
        _vaning(d, vaning)["rum"][sak["plats"]] = sak_id  # ställ in direkt på våningen
    else:
        agt.append(sak_id)
        d.setdefault("pa", {})[sak["typ"]] = sak_id  # ta på direkt


def djur_pa(data: dict, typ: str, sak_id: str | None) -> None:
    d = _m(data).get("djur")
    if d and typ == "variant":
        if sak_id and sak_id not in d.get("varianter", []):
            raise ValueError("Den har du inte.")
        d["variant"] = sak_id or None
        return
    if not d or typ not in ("hatt", "bakgrund", "effekt", "kompis"):
        raise ValueError("Det går inte.")
    pa = d.setdefault("pa", {})
    if not sak_id:
        pa.pop(typ, None)
        return
    if sak_id not in d.get("agt", []):
        raise ValueError("Du har inte köpt den.")
    pa[typ] = sak_id


# ---------- läxpasset (en bana med 30 nivåer varje månad) ----------
PASS_NIVAER = 30


def _pass_kostnad(n: int) -> int:
    """XP som krävs från nivå n-1 till nivå n."""
    return 40 + n


def _pass_xp(m: dict, poang: int) -> None:
    manad = dt_util.now().strftime("%Y-%m")
    p = m.setdefault("pass", {})
    if p.get("manad") != manad:
        p.clear()
        p.update({"manad": manad, "xp": 0, "hamtat": []})
    p["xp"] = p.get("xp", 0) + poang


# Saker som bara finns i läxpasset (roterar mellan månaderna)
PASS_SAKER = [
    {"id": "ps_trollstav", "typ": "hatt", "ikon": "🪄", "namn": "Trollstav"},
    {"id": "ps_nalle", "typ": "kompis", "ikon": "🧸", "namn": "Nallen"},
    {"id": "ps_neon", "typ": "bakgrund", "ikon": "🌃", "namn": "Neonstaden", "bg": "linear-gradient(160deg,#12002f,#ff00c8 60%,#00e5ff)", "fg": "#fff", "deko": "🕹️"},
    {"id": "ps_noter", "typ": "effekt", "ikon": "🎶", "namn": "Musikmoln", "partikel": "🎶"},
    {"id": "ps_ufo", "typ": "hatt", "ikon": "🛸", "namn": "UFO"},
    {"id": "ps_klover", "typ": "effekt", "ikon": "🍀", "namn": "Turklöver", "partikel": "🍀"},
    {"id": "ps_drom", "typ": "bakgrund", "ikon": "🌙", "namn": "Drömlandet", "bg": "linear-gradient(170deg,#1a237e,#7b1fa2 50%,#f8bbd0)", "fg": "#fff", "deko": "🌙"},
    {"id": "ps_gitarr", "typ": "hatt", "ikon": "🎸", "namn": "Rockgitarr"},
    {"id": "ps_valp", "typ": "kompis", "ikon": "🐕", "namn": "Valpen"},
    {"id": "ps_mane", "typ": "effekt", "ikon": "💫", "namn": "Stjärnsnurr", "partikel": "💫"},
    {"id": "ps_fjader", "typ": "hatt", "ikon": "🦚", "namn": "Påfågelfjäder"},
    {"id": "ps_hav", "typ": "bakgrund", "ikon": "🐋", "namn": "Djuphavet", "bg": "linear-gradient(180deg,#01579b,#002f6c 60%,#000)", "fg": "#fff", "deko": "🐋"},
    {"id": "ps_katt", "typ": "kompis", "ikon": "🐈", "namn": "Katten"},
    {"id": "ps_regn", "typ": "effekt", "ikon": "🌧️", "namn": "Mysregn", "partikel": "💧"},
    {"id": "ps_mossa", "typ": "hatt", "ikon": "🧢", "namn": "Passkeps"},
]
# Glänsande variant av husdjuret: belöningen på nivå 30 (en ny varje månad)
VARIANTER = [
    {"id": "v_guld", "namn": "Guldskimmer", "filter": "sepia(1) saturate(4) hue-rotate(5deg) brightness(1.1)"},
    {"id": "v_is", "namn": "Isskimmer", "filter": "hue-rotate(170deg) saturate(1.4) brightness(1.1)"},
    {"id": "v_lila", "namn": "Lilaskimmer", "filter": "hue-rotate(250deg) saturate(1.6)"},
    {"id": "v_rosa", "namn": "Rosaskimmer", "filter": "hue-rotate(300deg) saturate(1.5) brightness(1.05)"},
    {"id": "v_skugga", "namn": "Skuggskimmer", "filter": "grayscale(1) brightness(.55) contrast(1.3)"},
    {"id": "v_gron", "namn": "Djungelskimmer", "filter": "hue-rotate(90deg) saturate(1.5)"},
    {"id": "v_eld", "namn": "Eldskimmer", "filter": "hue-rotate(-30deg) saturate(2.2) brightness(1.05)"},
    {"id": "v_silver", "namn": "Silverskimmer", "filter": "grayscale(1) brightness(1.25) contrast(1.1)"},
    {"id": "v_hav", "namn": "Havsskimmer", "filter": "hue-rotate(140deg) saturate(1.8)"},
    {"id": "v_sol", "namn": "Solskimmer", "filter": "hue-rotate(30deg) saturate(2) brightness(1.15)"},
    {"id": "v_natt", "namn": "Nattskimmer", "filter": "invert(.85) hue-rotate(180deg)"},
    {"id": "v_regnbage", "namn": "Regnbågsskimmer", "filter": "hue-rotate(0deg) saturate(2)", "anim": True},
]


def _manad_index() -> int:
    nu = dt_util.now()
    return nu.year * 12 + nu.month


def pass_beloningar() -> list[dict]:
    """Belöningarna i månadens pass. Saker på nivå 5, 10, 15, 20, 25; variant på 30; stjärnor annars."""
    i = _manad_index()
    saker = [PASS_SAKER[(i * 5 + k) % len(PASS_SAKER)] for k in range(5)]
    variant = VARIANTER[i % len(VARIANTER)]
    ut = []
    for n in range(1, PASS_NIVAER + 1):
        if n % 5 == 0 and n < 30:
            x = saker[n // 5 - 1]
            ut.append({"niva": n, "typ": "sak", "sak": x["id"], "ikon": x["ikon"], "namn": x["namn"]})
        elif n == 30:
            ut.append({"niva": n, "typ": "variant", "sak": variant["id"], "ikon": "🌟", "namn": f"{variant['namn']} (glänsande husdjur)"})
        else:
            ut.append({"niva": n, "typ": "stjarnor", "antal": 15 + n * 2, "ikon": "⭐", "namn": f"{15 + n * 2} stjärnor"})
    return ut


def pass_status(data: dict) -> dict:
    m = _m(data)
    p = m.get("pass") or {}
    manad = dt_util.now().strftime("%Y-%m")
    xp = p.get("xp", 0) if p.get("manad") == manad else 0
    hamtat = p.get("hamtat", []) if p.get("manad") == manad else []
    niva, kvar_xp = 0, xp
    while niva < PASS_NIVAER and kvar_xp >= _pass_kostnad(niva + 1):
        kvar_xp -= _pass_kostnad(niva + 1)
        niva += 1
    nasta = _pass_kostnad(niva + 1) if niva < PASS_NIVAER else 0
    idag = dt_util.now().date()
    nasta_man = (idag.replace(day=28) + timedelta(days=4)).replace(day=1)
    return {"manad": manad, "xp": xp, "niva": niva, "xp_i_niva": kvar_xp, "xp_till_nasta": nasta,
            "hamtat": hamtat, "beloningar": pass_beloningar(), "dagar_kvar": (nasta_man - idag).days}


def hamta_pass(data: dict, niva: int) -> str:
    """Hämta belöningen på en nivå man har nått."""
    m = _m(data)
    st = pass_status(data)
    if niva < 1 or niva > st["niva"]:
        raise ValueError("Du har inte nått den nivån än.")
    if niva in st["hamtat"]:
        raise ValueError("Redan hämtad.")
    b = st["beloningar"][niva - 1]
    m["pass"].setdefault("hamtat", []).append(niva)
    d = m.get("djur")
    if b["typ"] == "stjarnor":
        ge(data, b["antal"], f"🎟️ Läxpasset nivå {niva}", None, "🎟️")
        return f"+{b['antal']} ⭐"
    if not d:
        ge(data, 100, f"🎟️ Läxpasset nivå {niva}", None, "🎟️")
        return "+100 ⭐ (välj ett husdjur för att få sakerna)"
    if b["typ"] == "variant":
        v = d.setdefault("varianter", [])
        if b["sak"] not in v:
            v.append(b["sak"])
        d["variant"] = b["sak"]
        _rakna(data, "pass_klara")
        kolla_medaljer(data)
        return f"🌟 {b['namn']}!"
    agt = d.setdefault("agt", [])
    if b["sak"] in agt:
        ge(data, 100, f"🎟️ Läxpasset nivå {niva} (hade redan {b['namn']})", None, "🎟️")
        return "+100 ⭐"
    agt.append(b["sak"])
    return f"{b['ikon']} {b['namn']}!"


# ---------- äventyrskartan: nivåer med monster, en världsboss var tionde nivå ----------
VARLDAR = [
    {"id": "skog", "namn": "Glosskogen", "ikon": "🌲", "farg": "#2e7d32", "monster": ["🐛", "🐌", "🦔", "🐝", "🕷️", "🦇", "🐍", "🦂", "🪲"]},
    {"id": "hav", "namn": "Bläckhavet", "ikon": "🌊", "farg": "#0277bd", "monster": ["🦀", "🐡", "🦐", "🪼", "🐚", "🦞", "🐊", "🦭", "🐋"]},
    {"id": "berg", "namn": "Trollberget", "ikon": "⛰️", "farg": "#6d4c41", "monster": ["🐺", "🦅", "🐗", "🦬", "🐐", "🦫", "🦡", "🦨", "🧌"]},
    {"id": "trask", "namn": "Sömnträsket", "ikon": "🌙", "farg": "#4527a0", "monster": ["🦟", "🪰", "🐀", "🦎", "🕸️", "🌫️", "🧛", "🦥", "🐊"]},
    {"id": "fabrik", "namn": "Robotfabriken", "ikon": "🏭", "farg": "#546e7a", "monster": ["⚙️", "🔩", "🔋", "📟", "🖨️", "💾", "🕹️", "📡", "🛸"]},
    {"id": "vulkan", "namn": "Drakvulkanen", "ikon": "🌋", "farg": "#bf360c", "monster": ["☄️", "🌶️", "🦂", "🐍", "🧨", "💣", "🌪️", "🦖", "🔥"]},
    {"id": "slott", "namn": "Spökslottet", "ikon": "🏚️", "farg": "#37474f", "monster": ["🕯️", "💀", "🧙", "🎃", "🪦", "👁️", "🦉", "🕸️", "🧟"]},
    {"id": "tid", "namn": "Tidshavet", "ikon": "⏳", "farg": "#00695c", "monster": ["⏰", "⌛", "🕰️", "⏱️", "📅", "🐠", "🪸", "🌀", "🐙"]},
]
BOSSAR = [  # världsbossar, en per värld (samma ordning som VARLDAR)
    {"id": "glosmonster", "svag": "natur", "svar": 0.85, "namn": "Glosmonstret", "ikon": "👾", "sak": {"id": "b_pixel", "typ": "hatt", "ikon": "👾", "namn": "Pixelmonster"}},
    {"id": "blackfisken", "svag": "blixt", "svar": 0.9, "namn": "Bläckbläckfisken", "ikon": "🦑", "sak": {"id": "b_black", "typ": "effekt", "ikon": "🖋️", "namn": "Bläckstänk", "partikel": "🖋️"}},
    {"id": "troll", "svag": "eld", "svar": 0.95, "namn": "Läxtrollet", "ikon": "👹", "sak": {"id": "b_troll", "typ": "hatt", "ikon": "👹", "namn": "Trollmask"}},
    {"id": "zombie", "svag": "natur", "svar": 1.0, "namn": "Sömnzombien", "ikon": "🧟", "sak": {"id": "b_zombie", "typ": "kompis", "ikon": "🧟", "namn": "Snälla zombien"}},
    {"id": "robot", "svag": "vatten", "svar": 1.0, "namn": "Robotkungen", "ikon": "🤖", "sak": {"id": "b_kugge", "typ": "effekt", "ikon": "⚙️", "namn": "Kugghjul", "partikel": "⚙️"}},
    {"id": "drake", "svag": "is", "svar": 1.05, "namn": "Glömskedraken", "ikon": "🐉", "sak": {"id": "b_drakfjall", "typ": "bakgrund", "ikon": "🏔️", "namn": "Drakberget", "bg": "linear-gradient(170deg,#263238,#b71c1c 70%,#ff6f00)", "fg": "#fff", "deko": "🐉"}},
    {"id": "spoke", "svag": "eld", "svar": 1.1, "namn": "Slarvspöket", "ikon": "👻", "sak": {"id": "b_spoke", "typ": "kompis", "ikon": "👻", "namn": "Lilla spöket"}},
    {"id": "haj", "svag": "blixt", "svar": 1.15, "namn": "Tidshajen", "ikon": "🦈", "sak": {"id": "b_haj", "typ": "hatt", "ikon": "🦈", "namn": "Hajfena"}},
]
NIVA_PER_VARLD = 10
BOSS_MAL_MIN, BOSS_MAL_MAX = 150, 700
BOSS_MAL_BAS = 100  # svit, dagens utmaning m.m. en vanlig vecka
BOSS_LAXA = {"glosor": 90, "bok": 45}  # ungefär vad en läxa i schemat ger en vecka man gör den ordentligt
BOSS_LAXA_ANNAN = 50
BOSS_ATTACK_TILLAGG = 1.15  # attackerna ger extra skada, så monstren har lite mer liv
EJ_SKADA = ("🎟️", "👾", "🗺️", "🏳️", "💌", "🧩", "🎁", "🃏", "🤝", "🎂")  # gåvor och bonusar gör ingen skada  # belöningar gör ingen skada och ger ingen pass-XP
P_NIVA_STJARNA = 5  # meriter per stjärna när en nivå klaras
P_VARLDSBOSS = 50
ENERGI_MAX = 15


def _vecko_poang(data: dict) -> dict[str, int]:
    """Intjänade meriter (utan belöningar) per vecka, t.ex. {"2026-W46": 320}."""
    ut: dict[str, int] = {}
    for x in _m(data)["logg"]:
        if x["p"] > 0 and x.get("ikon") not in EJ_SKADA:
            ar, v, _ = date.fromisoformat(x["tid"][:10]).isocalendar()
            k = f"{ar}-W{v:02d}"
            ut[k] = ut.get(k, 0) + x["p"]
    return ut


def boss_mal(data: dict, dag: date | None = None) -> int | None:
    """Hur mycket ett barn brukar plugga en hel vecka (snitt av de senaste fyra hela veckorna). None utan historik."""
    dag = dag or dt_util.now().date()
    logg = _m(data)["logg"]
    if not logg:
        return None
    forsta = date.fromisoformat(logg[0]["tid"][:10])
    forsta_mandag = forsta - timedelta(days=forsta.weekday())
    if forsta.weekday() != 0:
        forsta_mandag += timedelta(days=7)  # första veckan var inte hel
    per = _vecko_poang(data)
    veckor = []
    mandag = dag - timedelta(days=dag.weekday())
    for i in range(1, 5):
        m = mandag - timedelta(days=7 * i)
        if m < forsta_mandag:
            break
        ar, v, _ = m.isocalendar()
        veckor.append(per.get(f"{ar}-W{v:02d}", 0))
    if not veckor:
        return None
    return int(sum(veckor) / len(veckor))


def boss_arbete(data: dict, dag: date | None = None) -> tuple[int, int, int]:
    """Veckans väntade läxmängd i meriter: (poäng, antal läxor, antal prov).
    Klara uppdrag räknas också, så att bossen inte blir svagare av att man gör dem."""
    dag = dag or dt_util.now().date()
    mandag = dag - timedelta(days=dag.weekday())
    sondag = mandag + timedelta(days=6)
    p, laxor, prov = BOSS_MAL_BAS, 0, 0
    for x in data.get("schema", []):
        if (mandag + timedelta(days=int(x.get("kommer", 0)))).isoformat() < x.get("fran", SCHEMA_START):
            continue
        p += BOSS_LAXA.get(x.get("typ"), BOSS_LAXA_ANNAN)
        laxor += 1
    for u in data.get("uppdrag", []):
        try:
            datum = date.fromisoformat((u.get("datum") or "")[:10])
        except ValueError:
            continue
        if u.get("typ") == "prov":
            # pluggdagar (upp till 5 dagar före provet) som hamnar i den här veckan
            dagar = sum(1 for i in range(1, 6) if mandag <= datum - timedelta(days=i) <= sondag)
            if dagar or mandag <= datum <= sondag:
                p += P_REG_PROV + P_PROV_DAG * dagar + (P_PROV_KLART if mandag <= datum <= sondag + timedelta(days=1) else 0)
                prov += 1
        elif mandag <= datum <= sondag:
            p += P_LAS_I_TID if u.get("typ") == "las" else P_SKRIV_I_TID
            laxor += 1
    return p, laxor, prov


def boss_mal_vecka(data: dict, dag: date | None = None) -> int:
    """Vad bossen räknar med från ett barn: hälften vana, hälften veckans läxmängd."""
    arbete = boss_arbete(data, dag)[0]
    vana = boss_mal(data, dag)
    mal = (vana + arbete) / 2 if vana is not None else arbete
    return int(min(BOSS_MAL_MAX, max(BOSS_MAL_MIN, mal)))




def niva_dagar(n: int) -> float:
    """Hur många dagars vanligt plugg en nivå motsvarar. Börjar kort och blir längre."""
    d = min(2.5, 0.6 + 0.04 * n)
    return min(5.0, d * 2.5) if n % NIVA_PER_VARLD == 0 else d


def niva_info(n: int) -> dict:
    """Monster, värld och svaghet för nivå n (1, 2, 3 …). Världarna går runt igen efter den sista."""
    vi = (n - 1) // NIVA_PER_VARLD
    v = VARLDAR[vi % len(VARLDAR)]
    varv = vi // len(VARLDAR)
    plats = (n - 1) % NIVA_PER_VARLD
    typer = [t for t in TYPER if t != "kraft"]
    if plats == NIVA_PER_VARLD - 1:
        b = BOSSAR[vi % len(BOSSAR)]
        mon = {"namn": b["namn"], "ikon": b["ikon"], "svag": b["svag"], "boss": True, "svar": b["svar"], "sak": b["sak"]}
    else:
        ik = v["monster"][plats % len(v["monster"])]
        mon = {"namn": f"Nivå {n}", "ikon": ik, "svag": typer[(n * 7 + vi) % len(typer)], "boss": False, "svar": 1.0}
    return {**mon, "niva": n, "slag": VARLD_SLAG.get(v["id"], "kraft"),
            "varld": {**{k: v[k] for k in ("id", "namn", "ikon", "farg")}, "nr": vi + 1, "varv": varv}}


def niva_liv(data: dict, n: int) -> int:
    dag = boss_mal_vecka(data) / 7
    info = niva_info(n)
    return max(15, int(round(dag * niva_dagar(n) * info["svar"] * BOSS_ATTACK_TILLAGG)))


def _karta(data: dict) -> dict:
    m = _m(data)
    k = m.get("karta")
    if not k:
        k = m["karta"] = {"niva": 1, "skada": 0, "start": dt_util.now().isoformat(timespec="minutes"),
                          "hp": niva_liv(data, 1), "stjarnor": {}, "energi": 3, "energi_rest": 0, "super": ""}
    return k


def _klara_niva(data: dict, k: dict) -> None:
    n = k["niva"]
    info = niva_info(n)
    try:
        tid = (dt_util.now() - datetime.fromisoformat(k["start"])).total_seconds() / 86400
    except (ValueError, TypeError):
        tid = 99
    mal = niva_dagar(n)
    st = 3 if tid <= mal else 2 if tid <= mal * 1.6 else 1
    k["stjarnor"][str(n)] = max(st, k["stjarnor"].get(str(n), 0))
    ge(data, st * P_NIVA_STJARNA, f"🗺️ Nivå {n} klar! {'⭐' * st}", f"niva:{n}", "🗺️")
    belon = [{"typ": "niva", "niva": n, "stjarnor": st, "p": st * P_NIVA_STJARNA}]  # visas i belöningsscenen
    if info["boss"]:
        extra = HANDELSE_BOSS_EXTRA if vecko_handelse()["id"] == "boss" else 0
        ge(data, P_VARLDSBOSS + extra, f"👾 Du besegrade {info['namn']}!" + (" (Bossveckan +25 ⭐)" if extra else ""), f"varldsboss:{n}", "👾")
        belon.append({"typ": "boss", "namn": info["namn"], "ikon": info.get("ikon", "👾"), "p": P_VARLDSBOSS + extra})
        d = _m(data).get("djur")
        if d and info["sak"]["id"] not in d.setdefault("agt", []):
            d["agt"].append(info["sak"]["id"])
            belon.append({"typ": "sak", "namn": info["sak"]["namn"], "ikon": info["sak"]["ikon"]})
        _rakna(data, "bossar")
        kid = f"{info['varld']['id']}:9"  # bossens eget kort
        belon.append({"typ": "kort", "ny": kid not in _m(data).get("kort", {}), **{x: _kort_info(kid)[x] for x in ("ikon", "namn", "sallsynt")}})
        _kort_ge(data, kid)
    elif random.random() < KORT_MONSTER_CHANS:  # ett besegrat monster tappar ibland sitt kort
        kid = f"{info['varld']['id']}:{(n - 1) % NIVA_PER_VARLD}"
        belon.append({"typ": "kort", "ny": kid not in _m(data).get("kort", {}), **{x: _kort_info(kid)[x] for x in ("ikon", "namn", "sallsynt")}})
        _kort_ge(data, kid)
    _rakna(data, "nivaer")
    nv = niva_info(n + 1)
    if nv["varld"]["id"] != info["varld"]["id"]:
        belon.append({"typ": "varld", "namn": nv["varld"]["namn"], "ikon": nv["varld"].get("ikon", "🗺️")})
    k["nya_belon"] = (k.get("nya_belon", []) + belon)[-12:]
    k.setdefault("klara", []).append({"niva": n, "stjarnor": st, "tid": dt_util.now().isoformat(timespec="minutes")})
    del k["klara"][:-20]
    k["niva"] = n + 1
    k["start"] = dt_util.now().isoformat(timespec="minutes")
    k["hp"] = niva_liv(data, n + 1)


def _karta_skada(data: dict, skada: int) -> None:
    """Lägg skada på nivån. Det som blir över går vidare till nästa nivå."""
    k = _karta(data)
    k["skada"] += int(skada)
    for _ in range(5):
        if k["skada"] < k["hp"]:
            break
        over = k["skada"] - k["hp"]
        _klara_niva(data, k)
        k["skada"] = min(over, k["hp"] - 1)
    kolla_medaljer(data)


def _karta_energi(data: dict, poang: int) -> None:
    k = _karta(data)
    rest = k.get("energi_rest", 0) + int(poang)
    p = _p_energi()
    k["energi"] = min(ENERGI_MAX, k.get("energi", 0) + rest // p)
    k["energi_rest"] = rest % p


def karta_status(data: dict) -> dict:
    k = _karta(data)
    n = k["niva"]
    info = niva_info(n)
    m = _m(data)
    agda = m.get("attacker", [])
    lista = []
    vecka_nu = "{}-W{:02d}".format(*dt_util.now().date().isocalendar()[:2])
    idag_nu = dt_util.now().date().isoformat()
    for at in ATTACKER:
        skada, svag = _attack_varde(data, at, info)
        niva = attack_niva(data, at["id"]) if at["id"] in agda else 1
        slut = (at["id"] == "a_super" and k.get("super") == vecka_nu) or (at.get("per_dag") and k.get("per_dag", {}).get(at["id"]) == idag_nu)
        lista.append({**at, "har": at["id"] in agda, "nu": skada, "svag": svag, "slut": bool(slut), "lvl": niva, "lvl_max": ATTACK_NIVA_MAX,
                      "pass": passform((m.get("djur") or {}).get("art"), at["typ"]),
                      "lvl_pris": attack_uppgradera_pris(at, niva) if at["id"] in agda else None,
                      "skada_lvl": attack_skada(at, niva),
                      "skada_nasta": attack_skada(at, niva + 1) if niva < ATTACK_NIVA_MAX else None})
    vecka = "{}-W{:02d}".format(*dt_util.now().date().isocalendar()[:2])
    fran = max(1, n - 12)
    karta = [{**{x: niva_info(i)[x] for x in ("niva", "ikon", "namn", "boss", "varld")}, "stjarnor": k["stjarnor"].get(str(i), 0)}
             for i in range(fran, n + 6)]
    _, laxor, prov = boss_arbete(data)
    return {"niva": n, "hp": k["hp"], "skada": min(k["skada"], k["hp"]), "monster": info, "dagar": niva_dagar(n),
            "mon_attacker": [{x: a[x] for x in ("id", "ikon", "namn", "typ")} for a in monster_attacker(n, _djur_steg(data))],
            "liv": djur_liv(data)[0], "liv_max": djur_liv(data)[1], "p_liv": P_LIV,
            "drycker": [{**x, "antal": k.get("drycker", {}).get(x["id"], 0)} for x in DRYCKER], "dryck_max": DRYCK_MAX,
            "energi": k.get("energi", 0), "energi_max": ENERGI_MAX, "p_energi": _p_energi(),
            "energi_pris": ENERGI_PRIS, "energi_kop_kvar": ENERGI_KOP_DAG + _energi_extra(k) - _energi_kopt(k), "attacker": lista, "typer": TYPER,
            "super_anvand": k.get("super") == vecka, "senaste": k.get("senaste"), "karta": karta,
            "stjarnor_tot": sum(k["stjarnor"].values()), "klara": k.get("klara", [])[-3:], "laxor": laxor, "prov": prov,
            "forsvar": skold_status(data), "def_halv": DEF_HALV, "slag": info.get("slag", "kraft"),
            "uppsattning": uppsattning(data), "uppsattning_max": UPPSATTNING_MAX, "boss_las": k.get("boss_las") == n,
            "ladd": ({**_laddning(k, n), "max": LADD_MAX} if info.get("boss") else None)}


def karta_kort(data: dict) -> dict:
    """Det syskon och vänner får se."""
    k = _karta(data)
    d = _m(data).get("djur") or {}
    return {"niva": k["niva"], "stjarnor": sum(k["stjarnor"].values()), "art": d.get("art"), "djur": d.get("namn"),
            "steg": _djur_steg(data), "repriser": [repris(r) for r in k.get("repriser", [])[-3:]],
            "djur_niva": djur_niva(data)["niva"], "cp": djur_cp(data), "def": djur_def(data), "traning": traning(data),
            "skold": (skold(data) or {}).get("ikon", ""), "arena_poang": k.get("arena_poang", 0),
            "arena_hist": k.get("arena_hist", [])[-3:]}


def repris(r: dict) -> dict | None:
    """Gör om en sparad attack (egen, syskons eller väns) till det stridsscenen behöver.
    Monstret räknas fram från nivån här, så att en vän inte kan skicka in egen text eller kod."""
    try:
        at = next(x for x in ATTACKER if x["id"] == r.get("id"))
        niva = max(1, min(100000, int(r.get("niva") or 1)))
        hp = max(1, min(10**6, int(r.get("hp") or 1)))
        kvar = max(0, min(hp, int(r.get("kvar") or 0)))
        skada = max(0, min(10**6, int(r.get("skada") or 0)))
        liv_max = max(1, min(1000, int(r.get("liv_max") or 0))) if r.get("liv_max") else None
        liv_fore = max(0, min(liv_max, int(r.get("liv_fore") or 0))) if liv_max else None
        mot = max(0, min(1000, int(r.get("mot") or 0)))
        tillbaka = max(0, min(10**6, int(r.get("tillbaka") or 0)))
    except (StopIteration, TypeError, ValueError):
        return None
    mon = niva_info(niva)
    return {"id": at["id"], "ikon": at["ikon"], "namn": at["namn"], "typ": at["typ"], "niva": niva, "hp": hp, "kvar": kvar,
            "skada": skada, "svag": bool(r.get("svag")), "klar": bool(r.get("klar")), "tid": str(r.get("tid") or "")[:25],
            "mot": mot, "miss": bool(r.get("miss")), "liv_fore": liv_fore, "liv_max": liv_max,
            "skydd": r.get("skydd") if r.get("skydd") in SKYDD else "", "tillbaka": tillbaka,
            "skold": r.get("skold") if r.get("skold") in SKOLD else "",
            "mon": {"ikon": mon["ikon"], "namn": mon["namn"], "boss": mon["boss"], "varld": {"farg": mon["varld"]["farg"]}}}


# ---------- attacker mot monstren ----------
TYPER = {"eld": "🔥 Eld", "natur": "🍃 Natur", "blixt": "⚡ Blixt", "vatten": "🌊 Vatten", "is": "❄️ Is", "kraft": "💥 Kraft"}
ATTACKER = [
    {"id": "a_eld", "ikon": "🔥", "namn": "Eldspark", "typ": "eld", "pris": 60, "steg": 0, "energi": 1, "skada": 4,
     "info": "Snabb och billig."},
    {"id": "a_blad", "ikon": "🍃", "namn": "Bladvirvel", "typ": "natur", "pris": 90, "steg": 0, "energi": 1, "skada": 3,
     "info": "+3 skada om dagens utmaning är klar."},
    {"id": "a_blixt", "ikon": "⚡", "namn": "Blixt", "typ": "blixt", "pris": 120, "steg": 0, "energi": 1, "skada": 3,
     "info": "Dubbel skada om du har pluggat idag."},
    {"id": "a_vag", "ikon": "🌊", "namn": "Våg", "typ": "vatten", "pris": 150, "steg": 1, "energi": 2, "skada": 5,
     "info": "+1 skada per dag i din svit (högst +9)."},
    {"id": "a_is", "ikon": "❄️", "namn": "Isstorm", "typ": "is", "pris": 250, "steg": 1, "energi": 2, "skada": 10,
     "info": "Stark attack."},
    {"id": "a_super", "ikon": "💥", "namn": "Superattack", "typ": "kraft", "pris": 400, "steg": 2, "energi": 3, "skada": 30,
     "info": "Jättestark, men bara en gång per vecka."},
    # ---- fler attacker: bonusen hänger ihop med pluggandet ----
    {"id": "a_istapp", "ikon": "🧊", "namn": "Istapp", "typ": "is", "pris": 80, "steg": 0, "energi": 1, "skada": 3,
     "info": "+3 skada om du har övat glosor idag."},
    {"id": "a_strale", "ikon": "💧", "namn": "Vattenstråle", "typ": "vatten", "pris": 100, "steg": 0, "energi": 1, "skada": 3,
     "info": "+1 skada per förhör du har gjort den här veckan (högst +6)."},
    {"id": "a_bok", "ikon": "📚", "namn": "Bokstorm", "typ": "kraft", "pris": 180, "steg": 1, "energi": 2, "skada": 5,
     "info": "+1 skada per 10 ⭐ du har tjänat idag (högst +10)."},
    {"id": "a_blomma", "ikon": "🌸", "namn": "Blomsterstorm", "typ": "natur", "pris": 220, "steg": 1, "energi": 2, "skada": 7, "laka": 4,
     "info": "Läker 4 ❤️ på ditt husdjur varje gång."},
    {"id": "a_aska", "ikon": "🌩️", "namn": "Åskknall", "typ": "blixt", "pris": 300, "steg": 2, "energi": 2, "skada": 9,
     "info": "+2 skada per läxa du har klarat i tid den här veckan (högst +10)."},
    {"id": "a_lava", "ikon": "🌋", "namn": "Lavaregn", "typ": "eld", "pris": 350, "steg": 2, "energi": 2, "skada": 11,
     "info": "+50 % skada mot världsbossar."},
    {"id": "a_meteor", "ikon": "☄️", "namn": "Meteorregn", "typ": "eld", "pris": 450, "steg": 2, "energi": 3, "skada": 4,
     "info": "3–6 meteorer slår ner från rymden! Varje meteor gör skada."},
    {"id": "a_regnbage", "ikon": "🌈", "namn": "Regnbågsstråle", "typ": "kraft", "pris": 650, "steg": 3, "energi": 3, "skada": 16, "per_dag": True,
     "info": "Alla monster är svaga mot den (dubbel skada)! En gång per dag."},
    # ---- laddattacker: kostar ingen ⚡ men måste laddas upp med bra träffar. Bara i arenan och mot världsbossar. ----
    {"id": "l_snabb", "ikon": "🌀", "namn": "Snabbladdning", "typ": "kraft", "pris": 200, "steg": 1, "energi": 0, "skada": 18, "ladd": 60, "ganger": 2,
     "info": "Laddas snabbt och kan användas 2 gånger per strid, men är inte så stark."},
    {"id": "l_stjarna", "ikon": "🌟", "namn": "Stjärnsmäll", "typ": "kraft", "pris": 300, "steg": 1, "energi": 0, "skada": 30, "ladd": 100, "ganger": 2,
     "info": "Laddattack som kan användas 2 gånger per strid."},
    {"id": "l_fenix", "ikon": "☀️", "namn": "Solbrand", "typ": "eld", "pris": 380, "steg": 2, "energi": 0, "skada": 42, "ladd": 100, "ganger": 1,
     "info": "Jättestark eld-laddattack. En gång per strid."},
    {"id": "l_tsunami", "ikon": "🌊", "namn": "Tsunami", "typ": "vatten", "pris": 380, "steg": 2, "energi": 0, "skada": 42, "ladd": 100, "ganger": 1,
     "info": "Jättestark vatten-laddattack. En gång per strid."},
    {"id": "l_aska", "ikon": "🌩️", "namn": "Superåska", "typ": "blixt", "pris": 380, "steg": 2, "energi": 0, "skada": 42, "ladd": 100, "ganger": 1,
     "info": "Jättestark blixt-laddattack. En gång per strid."},
    {"id": "l_urskog", "ikon": "🌳", "namn": "Urskogens vrede", "typ": "natur", "pris": 380, "steg": 2, "energi": 0, "skada": 42, "ladd": 100, "ganger": 1,
     "info": "Jättestark natur-laddattack. En gång per strid."},
    {"id": "l_istid", "ikon": "🧊", "namn": "Istiden", "typ": "is", "pris": 380, "steg": 2, "energi": 0, "skada": 42, "ladd": 100, "ganger": 1,
     "info": "Jättestark is-laddattack. En gång per strid."},
]
METEOR_MIN, METEOR_MAX = 3, 6
METEOR_SNITT = (METEOR_MIN + METEOR_MAX) / 2

# Uppgradera en köpt attack: ungefär +20 % av grundskadan per nivå (minst +1), och varje nivå kostar mer än den förra.
ATTACK_NIVA_MAX = 5
ATTACK_NIVA_SKADA = 0.20
ATTACK_NIVA_PRIS, ATTACK_NIVA_OKNING = 0.6, 1.8  # nivå 2 kostar 60 % av attackens pris, sedan × 1,8 per nivå


def attack_niva(data: dict, at_id: str) -> int:
    return max(1, min(ATTACK_NIVA_MAX, int(_m(data).get("attack_niva", {}).get(at_id, 1))))


def attack_skada(at: dict, niva: int) -> int:
    """Attackens grundskada på en viss nivå."""
    return at["skada"] + max(1, round(at["skada"] * ATTACK_NIVA_SKADA)) * (max(1, min(ATTACK_NIVA_MAX, niva)) - 1)


def attack_uppgradera_pris(at: dict, niva: int) -> int | None:
    """Vad det kostar att gå från niva till niva + 1 (None när attacken är på högsta nivån)."""
    if niva >= ATTACK_NIVA_MAX:
        return None
    return int(round(at["pris"] * ATTACK_NIVA_PRIS * ATTACK_NIVA_OKNING ** (niva - 1) / 5) * 5)


P_ENERGI = 25  # 1 energi per 25 intjänade meriter

# Veckans händelse: en ny twist varje vecka (samma för alla barn).
VECKOHANDELSER = [
    {"id": "eld", "ikon": "🔥", "namn": "Eldveckan", "info": "🔥 Eldattacker gör +50 % skada.", "typ": "eld"},
    {"id": "energi", "ikon": "⚡", "namn": "Energiveckan", "info": "Du får 1 ⚡ per 18 ⭐ i stället för 25."},
    {"id": "natur", "ikon": "🍃", "namn": "Skogsveckan", "info": "🍃 Naturattacker gör +50 % skada.", "typ": "natur"},
    {"id": "boss", "ikon": "👾", "namn": "Bossveckan", "info": "Alla attacker gör +50 % skada mot världsbossar, och bossarna ger +25 ⭐ extra."},
    {"id": "blixt", "ikon": "⚡", "namn": "Åskveckan", "info": "⚡ Blixtattacker gör +50 % skada.", "typ": "blixt"},
    {"id": "lak", "ikon": "❤️", "namn": "Läkeveckan", "info": "Plugg ger dubbelt så mycket ❤️ tillbaka till husdjuret."},
    {"id": "vatten", "ikon": "🌊", "namn": "Havsveckan", "info": "🌊 Vattenattacker gör +50 % skada.", "typ": "vatten"},
    {"id": "tur", "ikon": "🍀", "namn": "Turveckan", "info": "Monstren missar dubbelt så ofta."},
    {"id": "is", "ikon": "❄️", "namn": "Isveckan", "info": "❄️ Isattacker gör +50 % skada.", "typ": "is"},
    {"id": "kompis", "ikon": "💞", "namn": "Kompisveckan", "info": "Psst… kompisarna verkar extra peppade den här veckan. 😏"},
]
HANDELSE_BOSS_EXTRA = 25


def vecko_handelse(dag: date | None = None) -> dict:
    dag = dag or dt_util.now().date()
    mandag = dag - timedelta(days=dag.weekday())
    h = VECKOHANDELSER[(mandag.toordinal() // 7) % len(VECKOHANDELSER)]
    return {**h, "slut": (mandag + timedelta(days=6)).isoformat()}


def _p_energi() -> int:
    return 18 if vecko_handelse()["id"] == "energi" else P_ENERGI
SVAG_GANGER = 2  # monstret tar dubbel skada av sin svaghet

# ---------- husdjurets liv ----------
LIV_MAX = [40, 50, 70, 90, 110, 140]  # per steg: Ägg, Bebis, Liten, Stor, Jätte, Legend
P_LIV = 3  # 1 liv tillbaka per 3 intjänade meriter
MISS_CHANS = 0.15  # monstret missar ibland


DJUR_NIVA_MAX = 50
LIV_PER_NIVA = 4  # mer liv för varje nivå husdjuret går upp
KRAFT_PER_NIVA = 0.02  # +2 % skada per nivå


def _xp_for(n: int) -> int:
    """XP som behövs för att nå nivå n (1 → 0, 2 → 40, 10 → 1800, 50 → 49000)."""
    return 20 * n * (n - 1)


def _djur_xp(data: dict, poang: int) -> None:
    """Husdjuret växer av allt barnet pluggar. Första gången räknas allt som redan tjänats in."""
    k = _karta(data)
    if "djur_xp" not in k:
        k["djur_xp"] = _djur_tillvaxt(data)
    else:
        p = int(poang)
        if p > 0 and rum_bonus(data)["set"]:  # helt inrett rum: +5 % XP (resten sparas till nästa gång)
            rest = k.get("xp_rum_rest", 0) + p * round(RUM_SET_XP * 100)
            p += rest // 100
            k["xp_rum_rest"] = rest % 100
        k["djur_xp"] += p


def djur_niva(data: dict) -> dict:
    xp = _karta(data).get("djur_xp", _djur_tillvaxt(data))
    n = 1
    while n < DJUR_NIVA_MAX and xp >= _xp_for(n + 1):
        n += 1
    nasta = _xp_for(n + 1) if n < DJUR_NIVA_MAX else None
    return {"niva": n, "xp": xp, "fran": _xp_for(n), "till": nasta}


# Kompisen som följer med husdjuret ger en hemlig boost. Den visas aldrig som siffror i butiken,
# men syns i stridskraft och liv. Dyrare kompisar ger lite mer. {"kraft": extra skada, "liv": extra max-liv}
KOMPIS_BOOST = {
    "k_kyckling": {"liv": 4}, "k_mus": {"kraft": 0.02}, "k_groda": {"liv": 5}, "k_nyckelpiga": {"kraft": 0.03},
    "k_snigel": {"liv": 7}, "k_fjaril": {"kraft": 0.04}, "k_papegoja": {"kraft": 0.03, "liv": 5},
    "k_blackfisk": {"liv": 12}, "k_spoke": {"kraft": 0.05}, "k_robot": {"kraft": 0.05, "liv": 8},
    "k_alien": {"kraft": 0.07, "liv": 6}, "k_drake": {"kraft": 0.10, "liv": 12}, "k_enhorning": {"kraft": 0.12, "liv": 20},
    "ps_nalle": {"liv": 10}, "ps_valp": {"kraft": 0.04}, "ps_katt": {"kraft": 0.03, "liv": 4},
    "b_zombie": {"liv": 15}, "b_spoke": {"kraft": 0.06},
    "g_snogubbe": {"liv": 10}, "g_pepparkaka": {"kraft": 0.04},
}


# Bästisar: husdjur som en kompis passar extra bra med. Då blir den hemliga boosten dubbelt så stor.
KOMPIS_BASTISAR = {
    "k_kyckling": "🐷🐮🐰🍞", "k_mus": "🐱🐹🌭🍕", "k_groda": "🐸🐢🍄", "k_nyckelpiga": "🍉🌵🥑",
    "k_snigel": "🐢🍄🥔🪨", "k_fjaril": "🦄🐰🍉", "k_papegoja": "🐵🍌🦉", "k_blackfisk": "🐙🐢🐧",
    "k_spoke": "👻🦉🦝", "k_robot": "🤖🦖🪨", "k_alien": "☁️🤖🦄", "k_drake": "🐉🦖🐯🦁",
    "k_enhorning": "🦄🍦🍩☁️", "ps_nalle": "🐻🐼🐨🍫", "ps_valp": "🐶🦊🧦", "ps_katt": "🐱🐭🐯🦁",
    "b_zombie": "🦷🥔👻", "b_spoke": "👻🦝🐱",
    "g_snogubbe": "🐧☁️🦉", "g_pepparkaka": "🍩🍦🍞🍪🍫",
}


def _kompis_bastis(d: dict) -> bool:
    k = (d.get("pa") or {}).get("kompis") or ""
    return bool(k and d.get("art") and d["art"] in KOMPIS_BASTISAR.get(k, ""))


def kompis_boost(data: dict) -> dict:
    d = _m(data).get("djur") or {}
    b = KOMPIS_BOOST.get((d.get("pa") or {}).get("kompis") or "", {})
    gange = (2 if _kompis_bastis(d) else 1) * (2 if vecko_handelse()["id"] == "kompis" else 1)
    return {k: v * gange for k, v in b.items()}


def djur_kraft(data: dict) -> float:
    """Skadefaktor: +2 % per nivå, lagbonus (+5 % per lagmedlem som pluggat idag) och kompisens hemliga boost."""
    return (1 + (djur_niva(data)["niva"] - 1) * KRAFT_PER_NIVA) * (1 + lag_bonus(data)) * (1 + kompis_boost(data).get("kraft", 0))


def djur_cp(data: dict) -> int:
    """Stridskraft att jämföra med: liv + bästa attack + försvar, gånger kraften."""
    agda = _m(data).get("attacker", [])
    basta = max([attack_skada(x, attack_niva(data, x["id"])) for x in ATTACKER if x["id"] in agda and not x.get("ladd")] or [KNUFF["skada"]])
    return round((djur_liv(data)[1] + basta * 6 + djur_def(data) * 3) * djur_kraft(data))


def djur_liv(data: dict) -> tuple[int, int]:
    """(liv kvar, max liv). Nya och gamla husdjur börjar med fullt liv."""
    k = _karta(data)
    mx = LIV_MAX[min(_djur_steg(data), len(LIV_MAX) - 1)] + (djur_niva(data)["niva"] - 1) * LIV_PER_NIVA + kompis_boost(data).get("liv", 0)
    liv = k.get("liv")
    return (mx if liv is None else max(0, min(mx, int(liv)))), mx


def _djur_laka(data: dict, poang: int) -> None:
    """Plugg ger tillbaka liv."""
    k = _karta(data)
    liv, mx = djur_liv(data)
    rest = k.get("liv_rest", 0) + int(poang) * (2 if vecko_handelse()["id"] == "lak" else 1)
    k["liv"] = min(mx, liv + rest // P_LIV)
    k["liv_rest"] = rest % P_LIV


DRYCKER = [
    {"id": "d_liten", "ikon": "🧃", "namn": "Liten livdryck", "pris": 30, "steg": 0, "liv": 20, "info": "+20 liv."},
    {"id": "d_stor", "ikon": "🧪", "namn": "Stor livdryck", "pris": 70, "steg": 1, "liv": 50, "info": "+50 liv."},
    {"id": "d_full", "ikon": "💖", "namn": "Fulldryck", "pris": 120, "steg": 2, "liv": 9999, "info": "Fyller hela livet."},
    {"id": "d_fenix", "ikon": "🪶", "namn": "Fenixfjäder", "pris": 60, "steg": 0, "liv": 0,
     "info": "Väcker ett utmattat husdjur med halva livet."},
]
DRYCK_MAX = 5  # högst så många av varje sort i ryggsäcken


def dryck_kop(data: dict, dryck_id: str) -> None:
    m = _m(data)
    d = m.get("djur")
    x = next((y for y in DRYCKER if y["id"] == dryck_id), None)
    if not d or not x:
        raise ValueError("Det finns inte.")
    if _djur_steg(data) < x["steg"]:
        raise ValueError(f"{d['namn']} måste bli {DJUR_STEG[x['steg']][1]} först.")
    lager = _karta(data).setdefault("drycker", {})
    if lager.get(dryck_id, 0) >= DRYCK_MAX:
        raise ValueError(f"Ryggsäcken rymmer bara {DRYCK_MAX} {x['namn'].lower()}.")
    if m.get("saldo", 0) < x["pris"]:
        raise ValueError(f"Du behöver {x['pris']} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -x["pris"], f"{x['ikon']} Köpte {x['namn']}", None, "🛍️")
    lager[dryck_id] = lager.get(dryck_id, 0) + 1


ENERGI_PRIS = 20  # ⭐ per köpt ⚡ (pluggar man får man 1 ⚡ per 25 ⭐ och behåller stjärnorna)
ENERGI_KOP_DAG = 5  # högst så många ⚡ köpta per dag, så att plugget är det viktiga


def _energi_extra(k: dict) -> int:
    """Extra energiköp idag, upplåsta genom skrivande."""
    x = k.get("energi_extra") or {}
    return x.get("n", 0) if x.get("dag") == dt_util.now().date().isoformat() else 0


def energi_bonus(data: dict, n: int, extra_kop: int) -> dict:
    """Skrivande ger energi direkt och låser upp fler energiköp idag."""
    k = _karta(data)
    fore = k.get("energi", 0)
    k["energi"] = min(ENERGI_MAX, fore + n)
    k["energi_extra"] = {"dag": dt_util.now().date().isoformat(), "n": _energi_extra(k) + extra_kop}
    return {"energi": k["energi"] - fore, "extra_kop": extra_kop}


def _energi_kopt(k: dict) -> int:
    idag = dt_util.now().date().isoformat()
    x = k.get("energi_kopt") or {}
    return x.get("n", 0) if x.get("dag") == idag else 0


def energi_kop(data: dict, n: int) -> None:
    m, k = _m(data), _karta(data)
    if not m.get("djur"):
        raise ValueError("Du behöver ett husdjur först.")
    n = max(1, min(ENERGI_KOP_DAG, int(n or 1)))
    if k.get("energi", 0) + n > ENERGI_MAX:
        raise ValueError(f"Du får bara ha {ENERGI_MAX} ⚡ (du har {k.get('energi', 0)}).")
    kopt, tak = _energi_kopt(k), ENERGI_KOP_DAG + _energi_extra(k)
    if kopt + n > tak:
        raise ValueError(f"Du har köpt {kopt} ⚡ idag och kan inte köpa fler just nu. 🖊️ Gör ett pennuppdrag så får du +3 ⚡ direkt och kan köpa 5 till! "
                         "(En skrivövning i Skrivverkstaden ger +1 ⚡ och 2 köp till.)")
    pris = n * ENERGI_PRIS
    if m.get("saldo", 0) < pris:
        raise ValueError(f"Du behöver {pris} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -pris, f"⚡ Köpte {n} energi", None, "🛍️")
    k["energi"] = k.get("energi", 0) + n
    k["energi_kopt"] = {"dag": dt_util.now().date().isoformat(), "n": kopt + n}


def dryck(data: dict, dryck_id: str) -> dict:
    """Husdjuret dricker en dryck ur ryggsäcken."""
    m = _m(data)
    x = next((y for y in DRYCKER if y["id"] == dryck_id), None)
    k = _karta(data)
    lager = k.setdefault("drycker", {})
    if not m.get("djur") or not x or lager.get(dryck_id, 0) <= 0:
        raise ValueError("Du har ingen sådan dryck.")
    liv, mx = djur_liv(data)
    if dryck_id == "d_fenix":
        if liv > 0:
            raise ValueError("Fenixfjädern fungerar bara när husdjuret är utmattat 😵.")
        nytt = mx // 2
    else:
        if liv >= mx:
            raise ValueError(f"{m['djur']['namn']} har redan fullt liv ❤️.")
        nytt = min(mx, liv + x["liv"])
    lager[dryck_id] -= 1
    k["liv"] = nytt
    return {"fore": liv, "liv": nytt, "max": mx}


# ---------- sköldar: försvar 🛡️ ----------
# DEF minskar skadan husdjuret tar: skada × 50 / (50 + DEF). DEF 50 halverar skadan.
# Sköldarna hör till barnet (som attackerna) och följer med när barnet byter djur. En sköld på åt gången.
DEF_HALV = 50
SKOLDAR = [
    {"id": "s_kartong", "ikon": "📦", "namn": "Kartongsköld", "def": 2, "pris": 20, "steg": 0, "info": "Bättre än inget!"},
    {"id": "s_tra", "ikon": "🪵", "namn": "Träsköld", "def": 3, "pris": 40, "steg": 0, "info": "Enkel och stadig."},
    {"id": "s_panna", "ikon": "🍳", "namn": "Stekpanna", "def": 5, "pris": 60, "steg": 0, "block": 0.10, "info": "10 % chans att blockera helt. PLONK!"},
    {"id": "s_lov", "ikon": "🌿", "namn": "Lövsköld", "def": 6, "pris": 90, "steg": 0, "laka": 1, "info": "+1 ❤️ varje gång du attackerar."},
    {"id": "s_sten", "ikon": "🪨", "namn": "Stensköld", "def": 8, "pris": 100, "steg": 0, "info": "Tung och tålig."},
    {"id": "s_eld", "ikon": "🔥", "namn": "Eldsköld", "def": 10, "pris": 150, "steg": 0, "mot": "eld", "info": "Halv skada från 🔥 eld."},
    {"id": "s_vatten", "ikon": "🌊", "namn": "Vattensköld", "def": 10, "pris": 150, "steg": 0, "mot": "vatten", "info": "Halv skada från 🌊 vatten."},
    {"id": "s_is", "ikon": "❄️", "namn": "Issköld", "def": 10, "pris": 150, "steg": 0, "mot": "is", "info": "Halv skada från ❄️ is."},
    {"id": "s_blixt", "ikon": "⚡", "namn": "Blixtsköld", "def": 10, "pris": 150, "steg": 0, "mot": "blixt", "info": "Halv skada från ⚡ blixt."},
    {"id": "s_natur", "ikon": "🍃", "namn": "Natursköld", "def": 10, "pris": 150, "steg": 0, "mot": "natur", "info": "Halv skada från 🍃 natur."},
    {"id": "s_tagg", "ikon": "🦔", "namn": "Taggsköld", "def": 12, "pris": 200, "steg": 1, "tagg": 0.2, "info": "20 % av skadan studsar tillbaka."},
    {"id": "s_magnet", "ikon": "🧲", "namn": "Magnetsköld", "def": 14, "pris": 220, "steg": 1, "magnet": 1, "info": "+1 stridsenergi i arenan när du blir träffad."},
    {"id": "s_bubbla", "ikon": "🫧", "namn": "Bubbelsköld", "def": 15, "pris": 250, "steg": 2, "bubbla": True, "info": "Första träffen blockeras (en gång per nivå och arenastrid)."},
    {"id": "s_padda", "ikon": "🐢", "namn": "Sköldpaddsskal", "def": 18, "pris": 260, "steg": 3, "info": "Hårt skal."},
    {"id": "s_spegel", "ikon": "🪞", "namn": "Spegelsköld", "def": 10, "pris": 300, "steg": 3, "spegel": 0.15, "info": "15 % chans att skicka tillbaka hela attacken."},
    {"id": "s_regnbage", "ikon": "🌈", "namn": "Regnbågssköld", "def": 20, "pris": 500, "steg": 3, "alla": 0.8, "info": "−20 % skada från alla typer."},
    {"id": "s_riddare", "ikon": "🛡️", "namn": "Riddarsköld", "def": 25, "pris": 400, "steg": 3, "info": "En riktig riddarsköld."},
    {"id": "s_stjarna", "ikon": "✨", "namn": "Stjärnsköld", "def": 30, "pris": 650, "steg": 4, "block": 0.25, "info": "25 % chans att blockera helt."},
    {"id": "s_drake", "ikon": "🐉", "namn": "Drakfjällssköld", "def": 35, "pris": 700, "steg": 4, "info": "Gjord av drakfjäll."},
    {"id": "s_legend", "ikon": "👑", "namn": "Legendsköld", "def": 50, "pris": 1200, "steg": 5, "bubbla": True, "block": 0.10, "info": "Bubbla + 10 % blockchans. Halverar all skada."},
]
SKOLD = {x["id"]: x for x in SKOLDAR}
SKYDD = ("bubbla", "block", "spegel", "tagg", "typ", "def")
# Vilken typ monstren slår med i varje värld (så att typsköldarna gör nytta mot bossarna också)
VARLD_SLAG = {"skog": "natur", "hav": "vatten", "berg": "kraft", "trask": "is", "fabrik": "blixt", "vulkan": "eld", "slott": "is", "tid": "vatten"}


def skold(data: dict) -> dict | None:
    s = SKOLD.get(_m(data).get("skold") or "")
    return s if s and s["id"] in _m(data).get("skoldar", []) else None


def djur_def(data: dict) -> int:
    s = skold(data)
    return s["def"] if s else 0


def skada_andel(dfn: int) -> float:
    """Hur stor del av skadan som går igenom (1.0 = all)."""
    return DEF_HALV / (DEF_HALV + max(0, dfn))


def skold_kop(data: dict, sid: str) -> None:
    m = _m(data)
    d = m.get("djur")
    s = SKOLD.get(sid)
    if not d or not s:
        raise ValueError("Det finns inte.")
    agda = m.setdefault("skoldar", [])
    if sid in agda:
        raise ValueError("Den skölden har du redan.")
    if _djur_steg(data) < s["steg"]:
        raise ValueError(f"{d['namn']} måste bli {DJUR_STEG[s['steg']][1]} först.")
    if m.get("saldo", 0) < s["pris"]:
        raise ValueError(f"Du behöver {s['pris']} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -s["pris"], f"🛡️ {d['namn']} fick {s['namn']} {s['ikon']}", None, "🛍️")
    agda.append(sid)
    m["skold"] = sid  # nyköpt sköld tas på direkt


def skold_pa(data: dict, sid: str | None) -> None:
    m = _m(data)
    if not sid:
        m["skold"] = ""
        return
    if sid not in m.get("skoldar", []) or sid not in SKOLD:
        raise ValueError("Den skölden har du inte.")
    m["skold"] = sid


def _skydda(s: dict | None, typ: str, skada: int, bubbla_kvar: bool) -> dict:
    """Vad skölden gör med en träff: {"skada": som går igenom, "skydd": vad som hände, "tillbaka": skada åt anfallaren}."""
    if not s or skada <= 0:
        return {"skada": skada, "skydd": "", "tillbaka": 0}
    if bubbla_kvar and s.get("bubbla"):
        return {"skada": 0, "skydd": "bubbla", "tillbaka": 0}
    if random.random() < s.get("block", 0):
        return {"skada": 0, "skydd": "block", "tillbaka": 0}
    if random.random() < s.get("spegel", 0):
        return {"skada": 0, "skydd": "spegel", "tillbaka": skada}
    ut = skada * skada_andel(s["def"]) * s.get("alla", 1)
    typskydd = s.get("mot") == typ
    if typskydd:
        ut *= 0.5
    ut = max(1, round(ut))
    tillbaka = round(ut * s.get("tagg", 0))
    return {"skada": ut, "skydd": "tagg" if tillbaka else "typ" if typskydd else "def", "tillbaka": tillbaka}


def skold_status(data: dict) -> dict:
    m = _m(data)
    agda, pa = m.get("skoldar", []), skold(data)
    dfn = djur_def(data)
    return {"def": dfn, "minskar": round((1 - skada_andel(dfn)) * 100), "pa": pa["id"] if pa else "",
            "skoldar": [{**x, "har": x["id"] in agda} for x in SKOLDAR]}


# Monster med egna attacker: först när kartan har blivit svårare OCH husdjuret är starkt nog.
MON_ATTACK_NIVA = 11  # från värld 2
MON_ATTACK_STEG = 2  # husdjuret har blivit "Liten"
MON_ATTACK_CHANS, BOSS_ATTACK_CHANS = 0.35, 0.6


def monster_attacker(n: int, steg: int) -> list[dict]:
    """Attackerna ett monster på nivå n kan använda. Fler och starkare ju längre fram och ju starkare husdjuret är."""
    if n < MON_ATTACK_NIVA or steg < MON_ATTACK_STEG:
        return []
    tak = 120 + (n - MON_ATTACK_NIVA) * 12  # dyrare attacker blir möjliga längre fram
    return [x for x in ATTACKER if not x.get("per_dag") and not x.get("ladd") and x["id"] != "a_super" and x["steg"] <= steg - 1 and x["pris"] <= tak]


def _monster_val(n: int, mon: dict, steg: int) -> dict | None:
    """Väljer om monstret använder en attack, och vilken. Världens egen typ är vanligast."""
    pool = monster_attacker(n, steg)
    if not pool or random.random() > (BOSS_ATTACK_CHANS if mon.get("boss") else MON_ATTACK_CHANS):
        return None
    vikt = [3 if x["typ"] == mon.get("slag") else 1 for x in pool]
    return random.choices(pool, weights=vikt)[0]


def _motattack(n: int, mon: dict) -> int:
    """Hur hårt monstret slår tillbaka. Starkare längre fram och på bossnivåer."""
    bas = (3 + min(15, n // 6)) * (1.8 if mon.get("boss") else 1)
    return max(1, round(bas * random.uniform(0.7, 1.3)))


# Varje husdjur har ett element. Attacker av samma typ passar bra, en typ passar dåligt. Det ger strategi i valet av djur och attacker.
DJUR_ELEMENT = {
    "🐶": "kraft", "🐱": "blixt", "🦊": "eld", "🐼": "natur", "🐉": "eld", "🐢": "vatten", "🦄": "kraft", "🐧": "is", "🐰": "natur", "🦖": "eld",
    "🐻": "natur", "🐨": "vatten", "🐷": "kraft", "🐸": "vatten", "🐯": "eld", "🦁": "eld", "🐭": "blixt", "🐮": "kraft", "🐵": "blixt",
    "🐹": "blixt", "🦉": "blixt", "🦝": "natur", "🌭": "eld", "🍉": "vatten", "🍞": "eld", "🌵": "natur", "🍕": "eld", "🍦": "is",
    "🧦": "kraft", "🪨": "kraft", "🍌": "natur", "🐙": "vatten", "🍩": "kraft", "🥑": "natur", "🍄": "natur", "☁️": "blixt", "🦷": "is",
    "🥔": "kraft", "👻": "is", "🤖": "blixt", "🍫": "eld", "🐍": "natur", "🐕": "blixt",
    "⛄": "is", "🎃": "natur", "🐣": "natur", "🍓": "vatten", "🍭": "kraft", "🕯️": "eld", "🚀": "kraft", "❤️": "kraft", "👽": "blixt", "🐲": "eld",
}
ELEMENT_DALIG = {"eld": "is", "is": "eld", "vatten": "eld", "natur": "blixt", "blixt": "vatten", "kraft": "natur"}
PASSFORM_BRA, PASSFORM_DALIG = 1.25, 0.75
# Snake (🐍, Emils gosorm) äter mardrömmar: extra stark mot monstren i mardrömsvärldarna.
MARDROMS_VARLDAR = ("trask", "slott")
SNAKE_MARDROM = 1.5


def mardrommar_i_natt(dag: str) -> int:
    """Hur många mardrömmar Snake åt i natt (1–4, samma hela dagen)."""
    return 1 + sum(ord(c) for c in dag) % 4


def djur_element(art: str | None) -> dict:
    el = DJUR_ELEMENT.get(art or "", "kraft")
    return {"typ": el, "namn": TYPER[el], "bra": el, "dalig": ELEMENT_DALIG[el]}


def passform(art: str | None, at_typ: str) -> float:
    """1,25 om attacken är av djurets egen typ, 0,75 om den passar dåligt, annars 1."""
    el = djur_element(art)
    return PASSFORM_BRA if at_typ == el["bra"] else PASSFORM_DALIG if at_typ == el["dalig"] else 1.0


# I arenan: varje element är svagt mot en attacktyp. Träffar man motståndarens svaghet blir det en superträff.
ELEMENT_SVAG_MOT = {"eld": "vatten", "vatten": "blixt", "blixt": "natur", "natur": "eld", "is": "kraft", "kraft": "is"}
ARENA_SUPER = 1.5

# Stridsuppsättning: i arenan och mot världsbossar får husdjuret bara ta med 4 attacker.
UPPSATTNING_MAX = 4

# Laddattack: fylls av bra träffar. Svår att få ihop och högst 2 gånger per strid.
LADD_MAX = 100
LADD_BOSS, LADD_ARENA = 1.5, 1.2  # laddattackens kraft mot världsbossar, och i arenan (i stället för ARENA_GANGER)
LADD_SUPER, LADD_TRAFF, LADD_TRAFFAD = 35, 15, 12  # superträff/svag punkt, vanlig träff, när man själv blir träffad


def _laddning(k: dict, n: int) -> dict:
    """Laddmätaren mot världsbossen på nivå n (nollställs för varje ny boss)."""
    lad = k.get("ladd")
    if not isinstance(lad, dict) or lad.get("niva") != n:
        lad = k["ladd"] = {"niva": n, "p": 0, "anv": {}}
    return lad


def uppsattning(data: dict) -> list[str]:
    """Attackerna husdjuret tar med i arenan och mot bossar. Har man inte valt tas de 4 starkaste."""
    m = _m(data)
    agda = m.get("attacker", [])
    u = [x for x in m.get("uppsattning", []) if x in agda][:UPPSATTNING_MAX]
    if u:
        return u
    starkast = sorted((x for x in ATTACKER if x["id"] in agda and not x.get("ladd")), key=lambda x: -attack_skada(x, attack_niva(data, x["id"])))
    return [x["id"] for x in starkast[:UPPSATTNING_MAX]]


def uppsattning_vaxla(data: dict, at_id: str) -> list[str]:
    m = _m(data)
    if at_id not in m.get("attacker", []):
        raise ValueError("Den attacken har ditt husdjur inte.")
    k = _karta(data)
    if k.get("boss_las") == k["niva"]:
        raise ValueError("Bosstriden har börjat. Uppsättningen är låst tills bossen är besegrad.")
    u = uppsattning(data)
    if at_id in u:
        if len(u) == 1:
            raise ValueError("Minst en attack måste vara med.")
        u.remove(at_id)
    else:
        if len(u) >= UPPSATTNING_MAX:
            raise ValueError(f"Bara {UPPSATTNING_MAX} attacker får plats. Ta bort en först.")
        u.append(at_id)
    m["uppsattning"] = u
    return u


def _attack_varde(data: dict, at: dict, mon: dict) -> tuple[int, bool]:
    """Hur mycket skada attacken gör just nu, och om monstret är svagt mot den."""
    m = _m(data)
    idag = dt_util.now().date().isoformat()
    skada = attack_skada(at, attack_niva(data, at["id"])) if at["id"] in m.get("attacker", []) else at["skada"]
    if at["id"] == "a_blad" and f"utmaning:{idag}" in m["nycklar"]:
        skada += 3
    elif at["id"] == "a_blixt" and idag in m["ovningsdagar"]:
        skada *= 2
    elif at["id"] == "a_vag":
        skada += min(9, _streak(m["ovningsdagar"]))
    elif at["id"] == "a_istapp" and any(idag in g.get("ovat_dagar", []) for a in data.get("amnen", []) for g in a.get("glosor", [])):
        skada += 3
    elif at["id"] in ("a_strale", "a_aska"):
        d0 = dt_util.now().date()
        mandag = d0 - timedelta(days=d0.weekday())
        if at["id"] == "a_strale":
            skada += min(6, sum(1 for f in data.get("forhor", []) if f.get("status") == "klart" and (f.get("klart") or "")[:10] >= mandag.isoformat()))
        else:
            skada += min(10, 2 * int(_andel_vecka(data, mandag, d0)[2]))
    elif at["id"] == "a_bok":
        skada += min(10, _dag_poang(data, idag) // 10)
    elif at["id"] == "a_lava" and mon.get("boss"):
        skada *= 1.5
    elif at["id"] == "a_meteor":
        skada *= METEOR_SNITT  # visas som ett snitt; i striden avgör antalet meteorer
    h = vecko_handelse()
    if h.get("typ") == at["typ"] or (h["id"] == "boss" and mon.get("boss")):
        skada *= 1.5
    skada *= passform((m.get("djur") or {}).get("art"), at["typ"])
    if (m.get("djur") or {}).get("art") == "🐍" and (mon.get("varld") or {}).get("id") in MARDROMS_VARLDAR:
        skada *= SNAKE_MARDROM  # Snake äter mardrömmar
    if at.get("ladd"):
        skada *= LADD_BOSS  # laddattacker slår extra hårt mot bossen
    svag = mon.get("svag") == at["typ"] or bool(at.get("per_dag") and mon.get("svag"))  # regnbågen: alla monster är svaga
    return round(skada * djur_kraft(data)) * (SVAG_GANGER if svag else 1), svag


def attack_kop(data: dict, at_id: str) -> None:
    m = _m(data)
    d = m.get("djur")
    at = next((x for x in ATTACKER if x["id"] == at_id), None)
    if not d or not at:
        raise ValueError("Det finns inte.")
    agda = m.setdefault("attacker", [])
    if at_id in agda:
        raise ValueError("Den attacken kan du redan.")
    if _djur_steg(data) < at["steg"]:
        raise ValueError(f"{d['namn']} måste bli {DJUR_STEG[at['steg']][1]} först.")
    if m.get("saldo", 0) < at["pris"]:
        raise ValueError(f"Du behöver {at['pris']} ⭐ (du har {m.get('saldo', 0)}).")
    u = uppsattning(data)
    ge(data, -at["pris"], f"⚔️ {d['namn']} lärde sig {at['namn']} {at['ikon']}", None, "🛍️")
    agda.append(at_id)
    k = _karta(data)
    if len(u) < UPPSATTNING_MAX and k.get("boss_las") != k["niva"]:  # finns det plats tas den nya attacken med direkt
        m["uppsattning"] = u + [at_id]


# ---------- samlarkort: ett album per värld (9 monster + bossen) ----------
KORT_NAMN = {
    "skog": ["Larven Lexi", "Snigeln Sega", "Igelkotten Tagg", "Biet Surr", "Spindeln Spinn", "Fladdermusen Natt", "Ormen Väs", "Skorpionen Stick", "Skalbaggen Bom"],
    "hav": ["Krabban Klo", "Blåsfisken Puff", "Räkan Rosa", "Maneten Bränn", "Snäckan Sus", "Hummern Knip", "Krokodilen Grin", "Sälen Plask", "Valen Jätte"],
    "berg": ["Vargen Yl", "Örnen Skarp", "Vildsvinet Bök", "Bisonen Dunder", "Geten Klätter", "Bävern Gnag", "Grävlingen Grop", "Skunken Pyst", "Trollet Grus"],
    "trask": ["Myggan Bzz", "Flugan Surr", "Råttan Smyg", "Ödlan Kvick", "Nätet Klibb", "Dimman Grå", "Vampyren Gäsp", "Sengångaren Slö", "Träskkrokodilen"],
    "fabrik": ["Kugghjulet Gnissel", "Skruven Snurr", "Batteriet Watt", "Personsökaren Pip", "Skrivaren Trassel", "Disketten Minne", "Joysticken Spak", "Antennen Signal", "Ufot Zorp"],
    "vulkan": ["Kometen Svisch", "Chilin Het", "Lavaskorpionen", "Eldormen", "Smällaren Pang", "Bomben Tick", "Tornadon Virvel", "T-rexen Stamp", "Lågan Fräs"],
    "slott": ["Ljuset Fladder", "Skallen Skrammel", "Trollkarlen Hokus", "Pumpan Flin", "Graven Tyst", "Ögat Stirr", "Ugglan Uhu", "Spindelväven", "Zombien Stönk"],
    "tid": ["Väckarklockan Ring", "Timglaset Rinn", "Pendeln Ticktack", "Tidtagaren Snabb", "Kalendern Datum", "Tidsfisken", "Korallen Evig", "Virveln Snurr", "Tidsbläckfisken"],
}
KORT_GRANSER = (20, 60, 120)  # ⭐ samma dag som ger ett nytt kort
KORT_SALLSYNT = [("vanlig", 70, range(0, 6)), ("ovanlig", 26, range(6, 9)), ("legendarisk", 4, range(9, 10))]
P_KORT_DUBBLETT = 3
P_ALBUM = 100


def _kort_info(kid: str) -> dict:
    vid, i = kid.split(":")
    vi = next(n for n, v in enumerate(VARLDAR) if v["id"] == vid)
    i = int(i)
    v = VARLDAR[vi]
    if i == 9:
        b = BOSSAR[vi]
        return {"id": kid, "ikon": b["ikon"], "namn": b["namn"], "sallsynt": "legendarisk", "varld": vid}
    return {"id": kid, "ikon": v["monster"][i], "namn": KORT_NAMN[vid][i], "sallsynt": "vanlig" if i < 6 else "ovanlig", "varld": vid}


def _kort_ge(data: dict, kid: str) -> None:
    m = _m(data)
    kort = m.setdefault("kort", {})
    ny = kid not in kort
    kort[kid] = kort.get(kid, 0) + 1
    m["kort_nya"] = (m.get("kort_nya", []) + [{"id": kid, "ny": ny}])[-5:]
    if not ny:
        ge(data, P_KORT_DUBBLETT, f"🃏 Dubblett: {_kort_info(kid)['namn']}", None, "🃏")
        return
    vid = kid.split(":")[0]
    if all(f"{vid}:{i}" in kort for i in range(10)):
        namn = next(v["namn"] for v in VARLDAR if v["id"] == vid)
        ge(data, P_ALBUM, f"📖 Albumet {namn} är komplett!", f"album:{vid}", "🃏")


def _kort_dela(data: dict) -> None:
    """Nytt kort när barnet passerar 20, 60 och 120 ⭐ samma dag."""
    m = _m(data)
    idag = dt_util.now().date().isoformat()
    dagens = _dag_poang(data, idag)
    k = m.get("karta") or {}
    hogsta = min(len(VARLDAR) - 1, (k.get("niva", 1) - 1) // NIVA_PER_VARLD + 1)  # världarna man har nått + nästa
    for n, grans in enumerate(KORT_GRANSER):
        nyckel = f"kort:{idag}:{n}"
        if dagens >= grans and nyckel not in m["nycklar"]:
            m["nycklar"].append(nyckel)
            sallsynt = random.choices(KORT_SALLSYNT, weights=[x[1] for x in KORT_SALLSYNT])[0]
            vid = VARLDAR[random.randint(0, hogsta)]["id"]
            _kort_ge(data, f"{vid}:{random.choice(list(sallsynt[2]))}")


def kort_status(data: dict) -> dict:
    m = _m(data)
    kort = m.get("kort", {})
    album = []
    for v in VARLDAR:
        album.append({"id": v["id"], "namn": v["namn"], "ikon": v["ikon"], "farg": v["farg"],
                      "kort": [{**_kort_info(f"{v['id']}:{i}"), "antal": kort.get(f"{v['id']}:{i}", 0)} for i in range(10)]})
    return {"album": album, "antal": sum(1 for x in kort.values() if x), "totalt": len(VARLDAR) * 10,
            "nya": [{**_kort_info(x["id"]), "ny": x["ny"]} for x in m.get("kort_nya", [])], "granser": KORT_GRANSER,
            "p_album": P_ALBUM}


def kort_sett(data: dict) -> None:
    _m(data)["kort_nya"] = []


# ---------- syskonuppdrag: ett gemensamt mål varje vecka ----------
SYSKON_BELONING = 30
SYSKON_UPPDRAG = [  # (id, ikon, text, mål per barn, "summa" = tillsammans, "alla" = varje barn)
    ("forhor", "📋", "Gör {mal} förhör tillsammans", 2, "summa"),
    ("dagar", "📅", "Plugga alla minst {mal} dagar den här veckan", 4, "alla"),
    ("glosor", "📝", "Öva glosor {mal} gånger tillsammans", 5, "summa"),
    ("stjarnor", "⭐", "Tjäna {mal} ⭐ tillsammans", 150, "summa"),
    ("laxor", "✅", "Gör {mal} läxor i tid tillsammans", 2, "summa"),
]


def _syskon_varde(data: dict, uid: str, mandag: date) -> int:
    m = _m(data)
    mi = mandag.isoformat()
    if uid == "forhor":
        return sum(1 for f in data.get("forhor", []) if f.get("status") == "klart" and (f.get("klart") or "")[:10] >= mi)
    if uid == "dagar":
        return sum(1 for d in m.get("ovningsdagar", []) if d >= mi)
    if uid == "glosor":
        return sum(1 for a in data.get("amnen", []) for g in a.get("glosor", []) for d in g.get("ovat_dagar", []) if d >= mi)
    if uid == "stjarnor":
        return sum(x["p"] for x in m["logg"] if x["p"] > 0 and x.get("ikon") not in EJ_SKADA and x["tid"][:10] >= mi)
    if uid == "laxor":
        return int(_andel_vecka(data, mandag, dt_util.now().date())[2])
    return 0


def syskon_uppdrag(alla: list[tuple[str, str, dict]]) -> dict | None:
    """Veckans gemensamma uppdrag för syskonen. alla = [(id, namn, data)]."""
    if len(alla) < 2:
        return None
    idag = dt_util.now().date()
    mandag = idag - timedelta(days=idag.weekday())
    uid, ikon, text, per, satt = SYSKON_UPPDRAG[(mandag.toordinal() // 7 + 3) % len(SYSKON_UPPDRAG)]
    mal = per * len(alla) if satt == "summa" else per
    bidrag = [{"id": i, "namn": n, "varde": _syskon_varde(d, uid, mandag)} for i, n, d in alla]
    nu = sum(b["varde"] for b in bidrag) if satt == "summa" else min(b["varde"] for b in bidrag)
    vecka = "{}-W{:02d}".format(*idag.isocalendar()[:2])
    return {"id": uid, "ikon": ikon, "text": text.format(mal=mal), "mal": mal, "nu": min(nu, mal), "satt": satt, "per": per,
            "bidrag": bidrag, "klar": nu >= mal, "beloning": SYSKON_BELONING, "vecka": vecka}


def syskon_belona(data: dict, st: dict) -> bool:
    if not st or not st["klar"]:
        return False
    return ge(data, SYSKON_BELONING, f"🤝 Ni klarade veckans syskonuppdrag!", f"syskon:{st['vecka']}", "🤝")


# ---------- lär husdjuret ----------
P_LAR = {2: 5, 3: 8}
LAR_MAX_DAG = 5  # så många förklaringar per dag ger ⭐


def lar_djuret(data: dict, g: dict, term: str, betyg: int) -> int:
    """Barnet förklarade ett ord eller begrepp bra för husdjuret. Returnerar ⭐."""
    idag = dt_util.now().date().isoformat()
    aktiv(data, idag)
    _rakna(data, "lart_ut")
    for n in range(1, LAR_MAX_DAG + 1):
        if ge(data, P_LAR.get(betyg, 5), f"🎓 Lärde husdjuret {str(term)[:40]}", f"lar:{idag}:{n}", "🎓"):
            return P_LAR.get(betyg, 5)
    return 0


# ---------- hjälpläraren: plugga med husdjuret ----------
P_HJALP = 8  # ⭐ per pass
HJALP_RATT = 5  # så många rätt i förhöret = ett pass
HJALP_MAX_DAG = 2  # pass per dag som ger ⭐


def hjalp_status(data: dict) -> dict:
    h = _m(data).get("hjalp") or {}
    if h.get("dag") != dt_util.now().date().isoformat():
        h = {}
    return {"ratt": h.get("ratt", 0), "pass": h.get("pass", 0), "per_pass": HJALP_RATT, "max": HJALP_MAX_DAG, "p": P_HJALP}


def hjalp_ratt(data: dict, u: dict | None = None) -> dict:
    """Ett rätt svar i husdjurets förhör. Var 5:e rätt = ett pass: ⭐, svitdag och pluggdag för provet."""
    m = _m(data)
    idag = dt_util.now().date().isoformat()
    h = m.get("hjalp") or {}
    if h.get("dag") != idag:
        h = {"dag": idag, "ratt": 0, "pass": 0}
    h["ratt"] += 1
    p, studiedag = 0, False
    if h["ratt"] % HJALP_RATT == 0 and h["pass"] < HJALP_MAX_DAG:
        h["pass"] += 1
        aktiv(data, idag)
        _rakna(data, "hjalp_pass")
        if ge(data, P_HJALP, "📚 Pluggade med husdjuret", f"hjalp:{idag}:{h['pass']}", "📚"):
            p = P_HJALP
        if u and u.get("typ") == "prov":
            fore = len(u.get("studiedagar", []))
            prov_studiedag(data, u)
            studiedag = len(u.get("studiedagar", [])) > fore
    m["hjalp"] = h
    return {**hjalp_status(data), "pass_klart": h["ratt"] % HJALP_RATT == 0, "p_ny": p, "studiedag": studiedag}


# ---------- handstil ----------
P_HANDSTIL_SPAR = 2  # ⭐ per spårövning med minst 60 poäng
HANDSTIL_SPAR_MAX = 8  # spårövningar per dag som ger ⭐
P_HANDSTIL_AI = 5  # ⭐ för AI-bedömd handstil (skriv själv eller foto), en gång per dag
HANDSTIL_TYPER = {"spara": "Spåra", "skriv": "Skriv själv", "foto": "Foto"}


def handstil_klar(data: dict, typ: str, poang: int, text: str, extra: dict | None = None) -> int:
    """Spara en handstilsövning och ge ⭐. Returnerar ⭐."""
    typ = typ if typ in HANDSTIL_TYPER else "spara"
    poang = max(0, min(100, int(poang)))
    idag = dt_util.now().date().isoformat()
    lista = data.setdefault("handstil", [])
    lista.append({"tid": dt_util.now().isoformat(timespec="minutes"), "typ": typ, "poang": poang, "text": str(text or "")[:60], **(extra or {})})
    del lista[:-300]
    p = 0
    if typ == "spara":
        if poang >= 60:
            for n in range(1, HANDSTIL_SPAR_MAX + 1):
                if ge(data, P_HANDSTIL_SPAR, f"✍️ Spårade {str(text)[:20]} ({poang} p)", f"handstil:{idag}:{n}", "✍️"):
                    p = P_HANDSTIL_SPAR
                    break
    elif ge(data, P_HANDSTIL_AI, f"✍️ Handstil bedömd ({poang} p)", f"handstil_ai:{idag}", "✍️"):
        p = P_HANDSTIL_AI
    if p or poang >= 60:
        from . import plugg  # (plugg importerar meriter – därför här)
        plugg.rum_aktiv(data, idag)
        _rakna(data, "handstil")
    return p


def handstil_status(data: dict) -> dict:
    lista = data.get("handstil", [])
    idag = dt_util.now().date().isoformat()
    ai = [x for x in lista if x["typ"] != "spara"]
    return {"senaste": lista[-30:], "idag": sum(1 for x in lista if x["tid"][:10] == idag),
            "ova": (ai[-1].get("ova") if ai else []) or []}


# ---------- glosstrid: rätt svar på glosor blir attacker mot kartans monster ----------
GS_SKADA = 1  # grundskada per rätt svar (× husdjurets kraft, × 2 vid kombo)
GS_KOMBO = 5  # så många rätt i rad ger dubbel skada
GS_MAX_DAG = 30  # så många träffar per dag gör skada (sedan är det vanlig övning)


def glosstrid_svar(data: dict, ratt: bool) -> dict:
    """Ett svar i glosstriden. Rätt = skada på monstret, fel = monstret slår tillbaka lite."""
    k = _karta(data)
    idag = dt_util.now().date().isoformat()
    gs = k.get("glosstrid") or {}
    if gs.get("dag") != idag:
        gs = {"dag": idag, "traffar": 0, "kombo": 0}
    n = k["niva"]
    mon = niva_info(n)
    ut = {"ratt": ratt, "skada": 0, "mot": 0, "trott": False, "niva_klar": False}
    if ratt:
        gs["kombo"] = gs.get("kombo", 0) + 1
        if gs["traffar"] < GS_MAX_DAG:
            gs["traffar"] += 1
            skada = round(GS_SKADA * djur_kraft(data) * (2 if gs["kombo"] >= GS_KOMBO else 1))
            _karta_skada(data, skada)
            ut.update({"skada": skada, "niva_klar": k["niva"] > n})
        else:
            ut["trott"] = True
    else:
        gs["kombo"] = 0
        liv, _mx = djur_liv(data)
        mot = min(max(0, liv - 1), random.randint(1, 2 + (1 if mon.get("boss") else 0)))  # husdjuret slås aldrig ut av glosor
        k["liv"] = liv - mot
        ut["mot"] = mot
    k["glosstrid"] = gs
    ut.update({"kombo": gs["kombo"], "traffar": gs["traffar"], "max": GS_MAX_DAG, "hp": k["hp"], "kvar": max(0, k["hp"] - k["skada"]),
               "liv": djur_liv(data)[0], "liv_max": djur_liv(data)[1], "niva": k["niva"],
               "mon": {x: niva_info(k["niva"])[x] for x in ("ikon", "namn", "boss")}})
    return ut


def attack_uppgradera(data: dict, at_id: str) -> int:
    """Gör en köpt attack starkare. Returnerar den nya nivån."""
    m = _m(data)
    d = m.get("djur")
    at = next((x for x in ATTACKER if x["id"] == at_id), None)
    if not d or not at or at_id not in m.get("attacker", []):
        raise ValueError("Du behöver kunna attacken först.")
    niva = attack_niva(data, at_id)
    pris = attack_uppgradera_pris(at, niva)
    if pris is None:
        raise ValueError(f"{at['namn']} är redan på högsta nivån.")
    if m.get("saldo", 0) < pris:
        raise ValueError(f"Du behöver {pris} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -pris, f"⬆️ {d['namn']} tränade upp {at['namn']} {at['ikon']} till nivå {niva + 1}", None, "🛍️")
    m.setdefault("attack_niva", {})[at_id] = niva + 1
    return niva + 1


HJALP_ANDEL = 0.5  # husdjur på de andra våningarna hjälper till på kartan med en egen träff (andel av attackens skada)


def hjalpare(data: dict) -> list[dict]:
    """Husdjuren som bor på en egen våning (inte det aktiva, inte ledsna) och hjälper till i striderna. En per extra våning."""
    d = _m(data).get("djur") or {}
    if not d:
        return []
    ut = []
    for v in _vaningar(d):
        hid = v.get("hid")
        h = next((x for x in d.get("husdjur", []) if x["id"] == hid), None) if hid and hid != d.get("aktiv") else None
        if h and _humor(data, h)[0] != "ledsen":
            ut.append({"hid": h["id"], "namn": h.get("namn") or "Kompis", "art": h.get("art"), "steg": h.get("steg", 1)})
    return ut[: max(0, lag_max(data) - 1)]


ANFALL_KRAFT = {"perfekt": 1.5, "bra": 1.2}  # barnet tryckte i rätt ögonblick när attacken laddades (appens kraftmätare)


def attack(data: dict, at_id: str, kraft: str = "") -> dict:
    """Husdjuret anfaller nivåns monster. Kostar energi, ger extra skada.
    kraft: "perfekt" eller "bra" om barnet stoppade kraftmätaren rätt (perfekt = +50 %, bra = +20 %)."""
    m = _m(data)
    if not m.get("djur"):
        raise ValueError("Du behöver ett husdjur först.")
    at = next((x for x in ATTACKER if x["id"] == at_id), None)
    if not at or at_id not in m.get("attacker", []):
        raise ValueError("Den attacken kan ditt husdjur inte än.")
    k = _karta(data)
    vecka = "{}-W{:02d}".format(*dt_util.now().date().isocalendar()[:2])
    if at_id == "a_super" and k.get("super") == vecka:
        raise ValueError("Superattacken går bara att använda en gång per vecka.")
    idag = dt_util.now().date().isoformat()
    if at.get("per_dag") and k.get("per_dag", {}).get(at_id) == idag:
        raise ValueError(f"{at['namn']} går bara att använda en gång per dag.")
    if k.get("energi", 0) < at["energi"]:
        raise ValueError(f"Du behöver {at['energi']} ⚡ energi. Plugga mer så laddas den!")
    liv_fore, liv_max = djur_liv(data)
    if liv_fore <= 0:
        raise ValueError(f"{m['djur']['namn']} är utmattad 😵 Plugga så får hen tillbaka liv!")
    n = k["niva"]
    mon = niva_info(n)
    lad = _laddning(k, n) if mon.get("boss") else None
    if at.get("ladd") and not mon.get("boss"):
        raise ValueError("Laddattacker fungerar bara mot världsbossar och i arenan.")
    if mon.get("boss"):
        if at_id not in uppsattning(data):
            raise ValueError("Mot världsbossen får du bara använda attackerna i din stridsuppsättning (4 platser).")
        if at.get("ladd"):
            if lad["anv"].get(at_id, 0) >= at["ganger"]:
                raise ValueError(f"{at['namn']} går bara att använda {at['ganger']} gång{'er' if at['ganger'] > 1 else ''} per bosstrid.")
            if lad["p"] < at["ladd"]:
                raise ValueError(f"Laddmätaren är på {lad['p']} av {at['ladd']}. Träffa bossens svaga punkt så laddas den snabbare!")
            lad["p"] -= at["ladd"]
            lad["anv"][at_id] = lad["anv"].get(at_id, 0) + 1
        k["boss_las"] = n  # uppsättningen är låst tills bossen är besegrad
    skada, svag = _attack_varde(data, at, mon)
    meteorer = 0
    if at_id == "a_meteor":  # slumpa hur många meteorer som slår ner
        meteorer = random.randint(METEOR_MIN, METEOR_MAX)
        skada = max(1, round(skada / METEOR_SNITT * meteorer))
    kraft = kraft if kraft in ANFALL_KRAFT else ""
    if kraft:
        skada = max(skada + 1, round(skada * ANFALL_KRAFT[kraft]))
    hjalp = [{**x, "skada": max(1, round(skada * HJALP_ANDEL))} for x in hjalpare(data)]
    hp_fore, kvar_fore = k["hp"], max(0, k["hp"] - k["skada"])
    k["energi"] -= at["energi"]
    if at_id == "a_super":
        k["super"] = vecka
    if at.get("per_dag"):
        k.setdefault("per_dag", {})[at_id] = idag
    k["senaste"] = {"id": at_id, "skada": skada, "svag": svag, "niva": n, "tid": dt_util.now().isoformat(timespec="seconds"), "meteorer": meteorer, "kraft": kraft}
    k.pop("nya_belon", None)  # bara belöningar från just den här attacken
    _rakna(data, "attacker")
    _intresse(data, f"attack:{'boss' if mon.get('boss') else 'karta'}")
    _intresse(data, f"kraft:{kraft or 'ingen'}")
    _karta_skada(data, skada)
    for x in hjalp:  # kompisarna från de andra våningarna slår också (om monstret lever)
        if k["niva"] > n:
            x["skada"] = 0
            continue
        _karta_skada(data, x["skada"])
    k["senaste"]["hjalp"] = [x for x in hjalp if x["skada"]]
    klar = k["niva"] > n
    # Monstret slår tillbaka om det överlevde
    miss = not klar and random.random() < MISS_CHANS * (2 if vecko_handelse()["id"] == "tur" else 1)
    sk = skold(data)
    laka = sk.get("laka", 0) if sk else 0
    laka += at.get("laka", 0)  # blomsterstormen läker också
    if laka:  # lövskölden läker lite när husdjuret attackerar
        liv_fore = min(liv_max, liv_fore + laka)
    skydd = {"skada": 0, "skydd": "", "tillbaka": 0}
    mot_at, mot_lak, mot_met = None, 0, 0
    if not klar:
        mot_at = _monster_val(n, mon, _djur_steg(data))
    if not klar and not miss:
        slag, typ = _motattack(n, mon), mon.get("slag", "kraft")
        if mot_at:  # monstret använder en riktig attack: starkare attacker slår hårdare
            typ = mot_at["typ"]
            slag = max(1, round(slag * max(0.9, min(2.0, mot_at["skada"] / 5))))
            if mot_at["id"] == "a_meteor":
                mot_met = random.randint(METEOR_MIN, METEOR_MAX)
                slag = max(1, round(slag * mot_met / METEOR_SNITT))
            if mot_at.get("laka"):  # blomsterstorm: monstret läker sig
                mot_lak = min(k["skada"], mot_at["laka"] * 2)
                k["skada"] -= mot_lak
        skydd = _skydda(sk, typ, slag, k.get("bubbla") != n)
        if skydd["skydd"] == "bubbla":
            k["bubbla"] = n
    mot = skydd["skada"]
    k["liv"] = max(0, liv_fore - mot)
    if lad is not None and not at.get("ladd"):  # bra träffar laddar laddattacken
        lad["p"] = min(LADD_MAX, lad["p"] + (LADD_SUPER if svag else LADD_TRAFF) + (LADD_TRAFFAD if mot > 0 else 0))
    if skydd["tillbaka"]:  # taggar eller spegel skadar monstret
        _karta_skada(data, skydd["tillbaka"])
    klar2 = k["niva"] > n
    k["senaste"]["belon"] = k.pop("nya_belon", [])
    k["senaste"].update({"klar": klar or klar2, "mot": mot, "miss": miss, "liv_fore": liv_fore, "liv": k["liv"], "liv_max": liv_max,
                         "skydd": skydd["skydd"], "tillbaka": skydd["tillbaka"], "skold": sk["id"] if sk else "", "laka": laka,
                         "mot_at": {x: mot_at[x] for x in ("id", "ikon", "namn", "typ")} if mot_at else None, "mot_lak": mot_lak, "mot_meteorer": mot_met})
    # Ducka (2026-12-13): barnet kan ducka för motattacken. Skadan är redan dragen; lyckas duckningen ges den tillbaka (ducka()).
    k.pop("ducka", None)
    if mot > 0:
        lage = data.get("ducka_lage") if data.get("ducka_lage") in DUCKA_LAGEN else "tid"
        d = {"n": n, "mot": mot, "tid": dt_util.now().isoformat(timespec="seconds"), "lage": lage}
        info = {"lage": lage}
        if lage == "fraga":
            q = ducka_fraga(data)
            if q:
                d["svar"] = q["svar"]
                info.update({"fraga": q["fraga"], "val": q["val"], "sek": DUCKA_FRAGA_SEK})
            else:
                d["lage"] = info["lage"] = "tid"  # inget att fråga om: tryck i rätt ögonblick i stället
        k["ducka"] = d
        k["senaste"]["ducka"] = info
    k["repriser"] = (k.get("repriser", []) + [{"id": at_id, "niva": n, "hp": hp_fore, "kvar": kvar_fore, "skada": skada,
                                               "svag": svag, "klar": klar or klar2, "tid": k["senaste"]["tid"], "mot": mot,
                                               "miss": miss, "liv_fore": liv_fore, "liv_max": liv_max,
                                               "skydd": skydd["skydd"], "tillbaka": skydd["tillbaka"], "skold": sk["id"] if sk else ""}])[-5:]
    return k["senaste"]


INTRESSE_DAGAR = 90  # så länge mätvärdena sparas


def _intresse(data: dict, nyckel: str, n: int = 1, ms: int = 0) -> None:
    """Mätvärden för intresse (per barn och dag): vad barnen gör, tittar klart på och hoppar över i striderna.
    Används för att se vad som är roligt så att spelet kan utvecklas åt rätt håll. Ingen påverkan på spelet."""
    import re as _re
    nyckel = _re.sub(r"[^a-z0-9_:]", "", str(nyckel).lower())[:40]
    if not nyckel:
        return
    dag = dt_util.now().date().isoformat()
    alla = data.setdefault("intresse", {})
    d = alla.setdefault(dag, {})
    if nyckel not in d and len(d) >= 150:
        return
    x = d.setdefault(nyckel, [0, 0])  # [antal, millisekunder]
    x[0] += int(n)
    x[1] += max(0, min(600000, int(ms or 0)))
    for gammal in sorted(alla)[:-INTRESSE_DAGAR]:
        del alla[gammal]


def intresse(data: dict, handelser: list) -> dict:
    """Appen skickar en bunt händelser: [{"k": "film_sedd:boss", "ms": 5200}, ...] (högst 40 per anrop)."""
    for h in list(handelser)[:40] if isinstance(handelser, list) else []:
        if isinstance(h, dict):
            _intresse(data, h.get("k") or "", 1, int(h.get("ms") or 0))
    return {"ok": True}


def intresse_rapport(data: dict, dagar: int = 30) -> dict:
    """Summerat över de senaste dagarna, för föräldrar och utveckling."""
    alla = data.get("intresse", {})
    sum_: dict = {}
    for dag in sorted(alla)[-dagar:]:
        for k, (n, ms) in alla[dag].items():
            s = sum_.setdefault(k, [0, 0]); s[0] += n; s[1] += ms
    return {"dagar": len(sorted(alla)[-dagar:]), "summa": sum_}


DUCKA_LAGEN = ("tid", "fraga")  # tid = tryck i rätt ögonblick (standard), fraga = svara rätt på en snabb fråga
DUCKA_FONSTER = 25  # sekunder efter attacken som duckningen gäller (filmen visar motattacken efter ca 3 s)
DUCKA_FRAGA_SEK = 5  # så lång tid barnet har på sig att svara
DUCKA_BRA_ANDEL = 0.2  # nästan rätt tajmat: bara lite mindre skada (David: det ska vara svårt att ducka)


def ducka_fraga(data: dict) -> dict | None:
    """En snabb fråga från det barnet övar på: en glosa från en nyare lista eller ett gångertal från barnets steg."""
    par = []
    idag = dt_util.now().date()
    for a in data.get("amnen", []):
        for g in a.get("glosor", []):
            pp = [x for x in g.get("par", []) if isinstance(x, (list, tuple)) and len(x) >= 2 and str(x[0]).strip() and str(x[1]).strip()]
            if len(pp) < 4:
                continue
            try:
                gammal = (idag - date.fromisoformat(str(g.get("skapad") or "")[:10])).days > 60
            except ValueError:
                gammal = False
            if not gammal:
                par.append(pp)
    if par and random.random() < 0.6:
        lista = random.choice(par)
        fram, svar = random.choice(lista)[:2]
        fel = list(dict.fromkeys(str(x[1]).strip() for x in lista if str(x[1]).strip() != str(svar).strip()))
        random.shuffle(fel)
        val = [str(svar).strip()] + fel[:3]
        random.shuffle(val)
        return {"fraga": f"Vad betyder ”{str(fram).strip()}”?", "svar": str(svar).strip(), "val": val}
    from . import gangertabell  # lokal import (gangertabell använder plugg som använder meriter)
    steg = int((data.get("gange") or {}).get("steg") or 1)
    tal = sorted({t for s_ in gangertabell.STEG[: max(1, min(steg, len(gangertabell.STEG)))] for t in s_["nya"]}) if steg < 5 else list(range(2, 11))
    a, b = random.choice(tal), random.randint(2, 10)
    if random.random() < 0.5:
        a, b = b, a
    ratt = a * b
    fel = {ratt + d for d in (-a, a, -b, b, 1, -1, 10, -10)} - {ratt}
    fel = [x for x in fel if x > 0]
    random.shuffle(fel)
    val = [str(ratt)] + [str(x) for x in fel[:3]]
    random.shuffle(val)
    return {"fraga": f"{a} · {b} = ?", "svar": str(ratt), "val": val}


def ducka(data: dict, resultat: str = "", svar: str | None = None) -> dict:
    """Barnet duckade för motattacken. tid: perfekt = ingen skada, bra = 20 % mindre skada. fraga: rätt svar = ingen skada.
    Gäller en gång, bara strax efter attacken."""
    k = _karta(data)
    d = k.pop("ducka", None)
    if not d:
        raise ValueError("Det finns ingen attack att ducka för.")
    try:
        gammal = (dt_util.now() - datetime.fromisoformat(d["tid"])).total_seconds() > DUCKA_FONSTER
    except (KeyError, ValueError):
        gammal = True
    if gammal or d.get("n") != k.get("niva"):
        raise ValueError("För sent att ducka.")
    mot = int(d.get("mot") or 0)
    if d.get("lage") == "fraga":
        ratt = svar is not None and str(svar).strip().casefold() == str(d.get("svar", "")).strip().casefold()
        res, tillbaka = ("ratt", mot) if ratt else ("fel", 0)
    else:
        res = resultat if resultat in ("perfekt", "bra") else "miss"
        tillbaka = mot if res == "perfekt" else int(mot * DUCKA_BRA_ANDEL + 0.5) if res == "bra" else 0
    liv, mx = djur_liv(data)
    k["liv"] = min(mx, liv + tillbaka)
    sen = k.get("senaste") or {}
    sen.update({"duckat": res, "liv": k["liv"], "mot_efter": mot - tillbaka})
    if tillbaka:
        _rakna(data, "duckningar")
    _intresse(data, f"ducka:{d.get('lage', 'tid')}:{res}")
    return {"resultat": res, "tillbaka": tillbaka, "liv": k["liv"], "liv_max": mx, "svar": d.get("svar") if d.get("lage") == "fraga" else None}


# ---------- arenan: husdjur mot husdjur ----------
KNUFF = {"id": "knuff", "ikon": "🐾", "namn": "Knuff", "typ": "kraft", "energi": 0, "skada": 3}
ARENA_AP_START, ARENA_AP_TUR, ARENA_AP_MAX = 3, 1, 6
ARENA_MISS = 0.1
ARENA_GANGER = 3  # arenan går snabbare än kartan
ARENA_VINST, ARENA_FORLUST = 10, 2  # arenapoäng 🏆
ARENA_XP_VINST, ARENA_XP_FORLUST = 15, 5
# Arenaversion för strider mellan vänner i olika hem. Höj den när regler, drag eller skada ändras
# så att en strid mot en annan version skulle bli fel. Båda hemmen måste ha samma version för att strida.
ARENA_VER = 6  # 2: sköldar och försvar, 3: försvarsträning, 4: kompisboost och uppgraderade attacker, 5: husdjurets element, 6: uppsättning och laddattacker

# Försvarsträning: när någon annan utmanar ditt husdjur styr datorn det. Tränar du det slåss det
# smartare och tar i mer (bara när det försvarar sig, inte när du själv anfaller).
TRANING = [  # (pris ⭐, namn)
    (0, "Otränad"), (50, "Nybörjare"), (120, "Kämpe"), (250, "Krigare"), (400, "Mästare"), (600, "Stormästare"),
]
TRANING_LIV, TRANING_SKADA = 0.04, 0.03  # per nivå när husdjuret försvarar sig


def traning(data: dict) -> int:
    return max(0, min(len(TRANING) - 1, int(_m(data).get("traning", 0) or 0)))


def traning_kop(data: dict) -> int:
    m = _m(data)
    d = m.get("djur")
    if not d:
        raise ValueError("Du behöver ett husdjur först.")
    t = traning(data)
    if t >= len(TRANING) - 1:
        raise ValueError(f"{d['namn']} är redan fullt tränad 🎓.")
    pris, namn = TRANING[t + 1]
    if m.get("saldo", 0) < pris:
        raise ValueError(f"Du behöver {pris} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -pris, f"🎓 {d['namn']} tränade försvar: {namn}", None, "🛍️")
    m["traning"] = t + 1
    return t + 1


def traning_status(data: dict) -> dict:
    t = traning(data)
    return {"niva": t, "namn": TRANING[t][1], "max": len(TRANING) - 1, "liv": round(t * TRANING_LIV * 100), "skada": round(t * TRANING_SKADA * 100),
            "nasta": {"niva": t + 1, "namn": TRANING[t + 1][1], "pris": TRANING[t + 1][0], "liv": round((t + 1) * TRANING_LIV * 100),
                      "skada": round((t + 1) * TRANING_SKADA * 100)} if t + 1 < len(TRANING) else None}


def _forsvarare(k: dict) -> dict:
    """Ett utmanat husdjur som datorn styr får sin träning: mer liv och mer skada."""
    t = max(0, min(len(TRANING) - 1, int(k.get("traning", 0) or 0)))
    if t:
        mx = round(k["max"] * (1 + t * TRANING_LIV))
        k.update({"max": mx, "liv": mx, "drag": {a: max(1, round(v * (1 + t * TRANING_SKADA))) for a, v in k["drag"].items()}})
    return k


def _kampe(data: dict, agare: str) -> dict:
    d = _m(data).get("djur") or {}
    agda = _m(data).get("attacker", [])
    kraft = djur_kraft(data)
    drag = {"knuff": round(KNUFF["skada"] * kraft * ARENA_GANGER)}
    med = uppsattning(data)
    for at in ATTACKER:
        if at["id"] in agda and at["id"] in med:
            drag[at["id"]] = round(_attack_varde(data, at, {})[0] / LADD_BOSS * LADD_ARENA) if at.get("ladd") else _attack_varde(data, at, {})[0] * ARENA_GANGER
    mx = djur_liv(data)[1]
    sk = skold(data)
    return {"agare": agare, "namn": d.get("namn", "?"), "art": d.get("art"), "steg": _djur_steg(data),
            "niva": djur_niva(data)["niva"], "cp": djur_cp(data), "liv": mx, "max": mx, "ap": ARENA_AP_START, "drag": drag,
            "skold": sk["id"] if sk else "", "def": sk["def"] if sk else 0, "traning": traning(data)}


def _drag_info(at_id: str) -> dict:
    return KNUFF if at_id == "knuff" else next(x for x in ATTACKER if x["id"] == at_id)


def arena_kampe(data: dict) -> dict | None:
    """Det en vän i ett annat hem får veta om husdjuret för att kunna utmana det."""
    if not _m(data).get("djur"):
        return None
    k = _kampe(data, "")
    return {x: k[x] for x in ("namn", "art", "steg", "niva", "cp", "max", "drag", "skold", "traning")}


def _int(v, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return lo


def rensa_kampe(k: dict, agare: str) -> tuple[dict, int]:
    """Kontrollera en väns husdjur från ett annat hem. Drag vi inte känner till tas bort, och inga värden
    får vara större än vad som går att få i Skolan. Returnerar (kämpe, antal borttagna drag)."""
    if not isinstance(k, dict) or not isinstance(k.get("drag"), dict):
        raise ValueError("Vännens husdjur gick inte att läsa.")
    kompis_max = max([b.get("kraft", 0) for b in KOMPIS_BOOST.values()] or [0]) * 4  # bästis och kompisveckan ger dubbelt var
    kraft_max = (1 + (DJUR_NIVA_MAX - 1) * 0.02) * (1 + LAG_BONUS_PER * LAG_MAX) * (1 + kompis_max) * 1.5 * PASSFORM_BRA  # 1,5: veckans händelse
    kanda = {"knuff": KNUFF, **{x["id"]: x for x in ATTACKER}}
    drag, okanda = {}, 0
    for at_id, varde in list(k["drag"].items())[:30]:
        at = kanda.get(at_id)
        if not at:
            okanda += 1
            continue
        tak = math.ceil((attack_skada(at, ATTACK_NIVA_MAX) * 2 + 3) * kraft_max * ARENA_GANGER * 1.2)
        drag[at_id] = _int(varde, 1, tak)
    drag.setdefault("knuff", KNUFF["skada"] * ARENA_GANGER)
    liv_tak = LIV_MAX[-1] + (DJUR_NIVA_MAX - 1) * 4 + max([b.get("liv", 0) for b in KOMPIS_BOOST.values()] or [0]) * 4
    mx = _int(k.get("max"), 1, liv_tak)
    sk = SKOLD.get(k.get("skold") if isinstance(k.get("skold"), str) else "")  # DEF räknas här, vännens siffra används inte
    return {"agare": str(agare)[:16], "namn": str(k.get("namn") or "?")[:20], "art": str(k.get("art") or "")[:8],
            "steg": _int(k.get("steg"), 0, len(DJUR_STEG) - 1), "niva": _int(k.get("niva"), 1, DJUR_NIVA_MAX), "cp": _int(k.get("cp"), 0, 10**6),
            "liv": mx, "max": mx, "ap": ARENA_AP_START, "drag": drag, "skold": sk["id"] if sk else "", "def": sk["def"] if sk else 0,
            "traning": _int(k.get("traning"), 0, len(TRANING) - 1)}, okanda


ARENA_LAG_MAX = 3  # så många egna husdjur man kan ta med till arenan


def _kampe_husdjur(data: dict, hid: str, agare: str) -> dict:
    """Ett av barnets husdjur som kämpe, räknat på en kopia som om man bytt till det."""
    import copy

    if hid == (_m(data).get("djur") or {}).get("aktiv"):
        k = _kampe(data, agare)
    else:
        kopia = copy.deepcopy(data)
        _byt_till(kopia, next(x for x in _m(kopia)["djur"]["husdjur"] if x["id"] == hid))
        k = _kampe(kopia, agare)
    k["hid"] = hid
    h = next((x for x in (_m(data).get("djur") or {}).get("husdjur", []) if x["id"] == hid), None)
    k["humor"] = _humor(data, h)[0] if h else "glad"
    if k["humor"] in ("hungrig", "ledsen"):  # ett hungrigt husdjur orkar mindre
        k["drag"] = {a: max(1, round(v * HUNGRIG_KRAFT)) for a, v in k["drag"].items()}
    return k


def antal_husdjur(data: dict | None) -> int:
    return len(((_m(data or {}).get("djur") or {}).get("husdjur")) or []) or (1 if _m(data or {}).get("djur") else 0)


def _arena_lag(data: dict, agare: str, antal: int) -> list[dict]:
    """Det aktiva husdjuret först, sedan de starkaste av de andra."""
    d = _m(data).get("djur") or {}
    lag = [_kampe_husdjur(data, d.get("aktiv"), agare)]
    ovriga = [h["id"] for h in d.get("husdjur", []) if h["id"] != d.get("aktiv")]
    if antal > 1 and ovriga:
        boende = {x.get("hid") for x in d.get("vaningar") or []}  # husdjur med en egen våning går först
        andra = [x for x in (_kampe_husdjur(data, hid, agare) for hid in ovriga) if x["humor"] != "ledsen"]  # ledsna stannar hemma
        lag += sorted(andra, key=lambda x: (x["hid"] not in boende, -x["cp"]))[: antal - 1]
    return lag


def _lag_antal(lag) -> int:
    try:
        return max(1, min(ARENA_LAG_MAX, int(lag or 1)))
    except (TypeError, ValueError):
        return 1


def _kort_kampe(x: dict) -> dict:
    return {y: x.get(y) for y in ("hid", "namn", "art", "steg", "niva", "max", "skold", "def")}


def _hoppa_in(a: dict, sida: str) -> dict | None:
    """Nästa husdjur med liv kvar hoppar in när det som slåss orkar inte mer."""
    res = a.get(f"{sida}_res") or []
    i = next((i for i, x in enumerate(res) if x["liv"] > 0), None)
    if i is None:
        return None
    ny = res.pop(i)
    res.append(a[sida])
    a[sida] = ny
    return ny


def arena_start(data: dict, jag: str, mot_id: str, mot_namn: str, mot_data: dict | None = None, de: dict | None = None, lag=1) -> dict:
    m = _m(data)
    if not m.get("djur"):
        raise ValueError("Du behöver ett husdjur först.")
    if de is None and not _m(mot_data).get("djur"):
        raise ValueError(f"{mot_namn} har inget husdjur än.")
    k = _karta(data)
    if k.get("lagstrid"):
        raise ValueError("Gör klart lagstriden först.")
    if k.get("energi", 0) < 1:
        raise ValueError("Du behöver 1 ⚡ energi för att gå in i arenan. Plugga så laddas den!")
    n = min(_lag_antal(lag), lag_max(data), 1 if de is not None else antal_husdjur(mot_data))  # lika många husdjur på båda sidor
    k["energi"] -= 1
    mina = _arena_lag(data, jag, n)
    deras = [_forsvarare(de)] if de is not None else [_forsvarare(x) for x in _arena_lag(mot_data, mot_namn, n)]
    k["arena"] = {"mot": mot_id, "mot_namn": mot_namn, "jag": mina[0], "de": deras[0], "jag_res": mina[1:], "de_res": deras[1:],
                  "turer": [], "start": dt_util.now().isoformat(timespec="seconds")}
    return k["arena"]


KORT_MONSTER_CHANS = 0.5

# ---------- revansch: slå en världsboss man redan har besegrat igen, i arenans stridsmotor ----------
REVANSCH_ENERGI = 2
REVANSCH_XP = 5
REVANSCH_KORT_DAG = 3  # så många revanschvinster per dag ger kort
ELEMENT_FRAN_SVAGHET = {v: k for k, v in ELEMENT_SVAG_MOT.items()}  # bossens svaghet → bossens element


def _bossar_slagna(data: dict) -> list[int]:
    """Index på världarna vars boss barnet har besegrat (minst en gång)."""
    n = _karta(data)["niva"]
    return sorted({vi % len(VARLDAR) for vi in range(0, (n - 1) // NIVA_PER_VARLD)})


def revansch_kort_kvar(data: dict) -> int:
    rk = _karta(data).get("revansch_kort", {})
    return REVANSCH_KORT_DAG - (rk.get("n", 0) if rk.get("dag") == dt_util.now().date().isoformat() else 0)


def revansch_lista(data: dict) -> list[dict]:
    kort = _m(data).get("kort", {})
    ut = []
    for vi in _bossar_slagna(data):
        b, v = BOSSAR[vi], VARLDAR[vi]
        ut.append({"varld": v["id"], "varld_namn": v["namn"], "farg": v["farg"], "ikon": b["ikon"], "namn": b["namn"], "svag": b["svag"],
                   "kort_kvar": sum(1 for i in range(10) if not kort.get(f"{v['id']}:{i}")), "har_bosskort": bool(kort.get(f"{v['id']}:9"))})
    return ut


def _boss_kampe(data: dict, vi: int) -> dict:
    """Bossen som datorstyrd motståndare: lika stark som husdjuret, lite starkare för senare världar."""
    b = BOSSAR[vi]
    jag = _kampe(data, "")
    faktor = (1.0 + 0.05 * vi) * b["svar"]
    vanliga = [v for a, v in jag["drag"].items() if a != "knuff" and not _drag_info(a).get("ladd")]
    bas = max(vanliga or [KNUFF["skada"] * ARENA_GANGER])
    slag = VARLD_SLAG.get(VARLDAR[vi]["id"], "kraft")
    pool = [x for x in ATTACKER if x["typ"] in (slag, "kraft") and not x.get("ladd") and not x.get("per_dag") and x["id"] != "a_super"]
    if len(pool) < 3:
        pool += [x for x in ATTACKER if x not in pool and not x.get("ladd") and not x.get("per_dag") and x["id"] != "a_super"][: 3 - len(pool)]
    pool = sorted(pool, key=lambda x: x["skada"])[:3]
    drag = {"knuff": round(KNUFF["skada"] * ARENA_GANGER * faktor)}
    for i, x in enumerate(pool):
        drag[x["id"]] = max(1, round(bas * (0.5 + 0.2 * i) * faktor))
    if vi >= 2:  # bossar längre fram har en egen laddattack
        la = next((x for x in ATTACKER if x.get("ladd") and x["typ"] == slag), next(x for x in ATTACKER if x["id"] == "l_stjarna"))
        drag[la["id"]] = round(bas * 1.4 * faktor)
    mx = round(jag["max"] * (1.1 + 0.06 * vi) * b["svar"])
    return {"agare": "boss", "namn": b["namn"], "art": b["ikon"], "element": ELEMENT_FRAN_SVAGHET.get(b["svag"], "kraft"), "boss": True,
            "steg": 5, "niva": 0, "cp": 0, "liv": mx, "max": mx, "ap": ARENA_AP_START, "drag": drag, "skold": "", "def": 0, "traning": min(5, 1 + vi)}


def revansch_start(data: dict, varld: str, lag=1) -> dict:
    m = _m(data)
    if not m.get("djur"):
        raise ValueError("Du behöver ett husdjur först.")
    vi = next((i for i, v in enumerate(VARLDAR) if v["id"] == varld), None)
    if vi is None or vi not in _bossar_slagna(data):
        raise ValueError("Den bossen har du inte besegrat än.")
    k = _karta(data)
    if k.get("arena") or k.get("lagstrid"):
        raise ValueError("Gör klart striden som pågår först.")
    if k.get("energi", 0) < REVANSCH_ENERGI:
        raise ValueError(f"En revansch kostar {REVANSCH_ENERGI} ⚡. Plugga så laddas energin!")
    k["energi"] -= REVANSCH_ENERGI
    mina = _arena_lag(data, "jag", min(_lag_antal(lag), lag_max(data)))
    boss = _boss_kampe(data, vi)
    if len(mina) > 1:  # flera husdjur mot en boss: bossen får mer liv
        boss["max"] = boss["liv"] = round(boss["max"] * (1 + 0.6 * (len(mina) - 1)))
    k["arena"] = {"mot": "boss", "mot_namn": BOSSAR[vi]["namn"], "revansch": varld, "jag": mina[0], "de": boss, "jag_res": mina[1:], "de_res": [],
                  "turer": [], "start": dt_util.now().isoformat(timespec="seconds")}
    return k["arena"]


def _revansch_kort(data: dict, varld: str) -> str:
    """Vinst: bossens eget kort om det saknas, annars ett kort från världen (helst ett man inte har)."""
    kort = _m(data).get("kort", {})
    if not kort.get(f"{varld}:9"):
        kid = f"{varld}:9"
    else:
        saknas = [i for i in range(9) if not kort.get(f"{varld}:{i}")]
        kid = f"{varld}:{random.choice(saknas) if saknas and random.random() < 0.6 else random.randint(0, 8)}"
    _kort_ge(data, kid)
    return kid


def _slag(kampe: dict, at_id: str, mal: dict) -> dict:
    """Ett anfall i arenan. Målets sköld tar emot träffen."""
    ls = SKOLD.get(kampe.get("skold") or "")
    if ls and ls.get("laka"):
        kampe["liv"] = min(kampe["max"], kampe["liv"] + ls["laka"])
    info = _drag_info(at_id)
    if info.get("ladd"):  # laddattacken använder mätaren
        kampe["ladd"] = max(0, kampe.get("ladd", 0) - info["ladd"])
        anv = kampe.setdefault("ladd_anv", {})
        anv[at_id] = anv.get(at_id, 0) + 1
    if random.random() < ARENA_MISS and not info.get("ladd"):
        return {"skada": 0, "miss": True, "skydd": "", "tillbaka": 0, "super": False}
    ra = max(1, round(kampe["drag"][at_id] * random.uniform(0.85, 1.15)))
    sup = ELEMENT_SVAG_MOT.get(mal.get("element") or DJUR_ELEMENT.get(mal.get("art") or "", "kraft")) == info["typ"] and at_id != "knuff"
    if sup:
        ra = round(ra * ARENA_SUPER)
    s = SKOLD.get(mal.get("skold") or "")
    sk = _skydda(s, info["typ"], ra, not mal.get("bubbla_anv"))
    if sk["skydd"] == "bubbla":
        mal["bubbla_anv"] = True
    mal["liv"] = max(0, mal["liv"] - sk["skada"])
    if sk["tillbaka"]:
        kampe["liv"] = max(0, kampe["liv"] - sk["tillbaka"])
    if s and s.get("magnet") and sk["skada"] > 0:
        mal["ap"] = min(ARENA_AP_MAX, mal["ap"] + s["magnet"])
    if sk["skada"] > 0:  # bra träffar laddar laddattacken, och den som blir träffad laddar lite
        if not info.get("ladd"):
            kampe["ladd"] = min(LADD_MAX, kampe.get("ladd", 0) + (LADD_SUPER if sup else LADD_TRAFF))
        mal["ladd"] = min(LADD_MAX, mal.get("ladd", 0) + LADD_TRAFFAD)
    return {"skada": sk["skada"], "miss": False, "skydd": sk["skydd"], "tillbaka": sk["tillbaka"], "super": sup}


def _kan_drag(kampe: dict, at_id: str) -> bool:
    info = _drag_info(at_id)
    if info["energi"] > kampe["ap"]:
        return False
    if info.get("ladd"):
        return kampe.get("ladd", 0) >= info["ladd"] and kampe.get("ladd_anv", {}).get(at_id, 0) < info["ganger"]
    return True


def _ai_val(de: dict, mal: dict | None = None) -> str:
    """Datorns val av drag. Tränade husdjur väljer smartare."""
    t = max(0, min(len(TRANING) - 1, int(de.get("traning", 0) or 0)))
    kan = [a for a in de["drag"] if _kan_drag(de, a)]
    laddat = [a for a in kan if _drag_info(a).get("ladd")]
    if laddat:  # en laddad attack används direkt
        return max(laddat, key=lambda a: de["drag"][a])
    kan = [a for a in kan if not _drag_info(a).get("ladd")] or ["knuff"]
    if mal and t >= 2:  # kan den slå ut motståndaren nu tar den det billigaste draget som räcker
        racker = [a for a in kan if de["drag"][a] >= mal["liv"]]
        if racker:
            return min(racker, key=lambda a: _drag_info(a)["energi"])
    if t >= 4:  # sparar energi till sitt starkaste drag om det går nästa tur
        basta = max((a for a in de["drag"] if not _drag_info(a).get("ladd")), key=lambda a: de["drag"][a])
        if basta not in kan and de["ap"] + ARENA_AP_TUR >= _drag_info(basta)["energi"]:
            return "knuff"
    if random.random() < 0.7 + 0.06 * t:
        return max(kan, key=lambda a: de["drag"][a])
    return random.choice(kan)


def arena_drag(data: dict, at_id: str) -> dict:
    k = _karta(data)
    a = k.get("arena")
    if not a:
        raise ValueError("Ingen strid pågår.")
    jag, de = a["jag"], a["de"]
    if at_id not in jag["drag"]:
        raise ValueError("Det draget kan ditt husdjur inte.")
    info = _drag_info(at_id)
    kostar = info["energi"]
    if kostar > jag["ap"]:
        raise ValueError(f"Du behöver {kostar} ⚡ i striden. Använd Knuff 🐾 och vänta en tur.")
    if info.get("ladd") and not _kan_drag(jag, at_id):
        if jag.get("ladd_anv", {}).get(at_id, 0) >= info["ganger"]:
            raise ValueError(f"{info['namn']} är redan använd i den här striden.")
        raise ValueError(f"Laddmätaren är på {jag.get('ladd', 0)} av {info['ladd']}. Träffa motståndarens svaga punkt så laddas den snabbare!")
    tur = {"at": at_id, "jag_fore": jag["liv"], "de_fore": de["liv"]}
    jag["ap"] -= kostar
    x = _slag(jag, at_id, de)
    tur.update({"skada": x["skada"], "miss": x["miss"], "skydd": x["skydd"], "tillbaka": x["tillbaka"], "super": x.get("super")})
    return _arena_tur(data, a, tur)


def _arena_tur(data: dict, a: dict, tur: dict) -> dict:
    """Motståndarens drag, nästa husdjur hoppar in om något orkar inte mer, och slutet."""
    jag, de = a["jag"], a["de"]
    if a.get("jag_res") or a.get("de_res"):  # flera husdjur: vilka som slogs den här turen (för reprisen)
        tur["j"], tur["d"] = _kort_kampe(jag), _kort_kampe(de)
    if de["liv"] > 0 and jag["liv"] > 0:
        mot = _ai_val(de, jag)
        de["ap"] -= _drag_info(mot)["energi"]
        tur["mot_at"] = mot
        y = _slag(de, mot, jag)
        tur.update({"mot": y["skada"], "mot_miss": y["miss"], "mot_skydd": y["skydd"], "mot_tillbaka": y["tillbaka"], "mot_super": y.get("super")})
    tur["jag_efter"], tur["de_efter"] = jag["liv"], de["liv"]
    jag["ap"] = min(ARENA_AP_MAX, jag["ap"] + ARENA_AP_TUR)
    de["ap"] = min(ARENA_AP_MAX, de["ap"] + ARENA_AP_TUR)
    if de["liv"] <= 0 and (ny := _hoppa_in(a, "de")):
        tur["de_in"] = _kort_kampe(ny)
    if jag["liv"] <= 0 and (ny := _hoppa_in(a, "jag")):
        tur["jag_in"] = _kort_kampe(ny)
    a["turer"].append(tur)
    storlek = 1 + max(len(a.get("jag_res") or []), len(a.get("de_res") or []))
    if a["de"]["liv"] <= 0 or a["jag"]["liv"] <= 0 or len(a["turer"]) >= 40 * storlek:
        vann = a["de"]["liv"] <= 0 and a["jag"]["liv"] > 0
        tur["slut"] = "vinst" if vann else "forlust"
        _arena_slut(data, vann)
    return tur


def arena_byt(data: dict, hid: str) -> dict:
    """Byt husdjur mitt i striden. Det kostar turen: motståndaren hinner anfalla den som hoppar in."""
    a = _karta(data).get("arena")
    if not a:
        raise ValueError("Ingen strid pågår.")
    res = a.get("jag_res") or []
    i = next((i for i, x in enumerate(res) if x.get("hid") == hid), None)
    if i is None or res[i]["liv"] <= 0:
        raise ValueError("Det husdjuret kan inte hoppa in.")
    res[i], a["jag"] = a["jag"], res[i]
    tur = {"at": "byt", "byt": True, "jag_fore": a["jag"]["liv"], "de_fore": a["de"]["liv"], "skada": 0, "miss": False, "skydd": "",
           "tillbaka": 0, "jag_in": _kort_kampe(a["jag"])}
    return _arena_tur(data, a, tur)


def arena_ge_upp(data: dict) -> None:
    if _karta(data).get("arena"):
        _arena_slut(data, False, gav_upp=True)


def _arena_slut(data: dict, vann: bool, gav_upp: bool = False) -> None:
    k = _karta(data)
    a = k.pop("arena")
    if a.get("provboss"):
        _provboss_slut(data, a, vann, gav_upp)
        return
    if a.get("revansch"):  # revansch mot en boss: kort i stället för arenapoäng
        idag = dt_util.now().date().isoformat()
        rk = k.setdefault("revansch_kort", {})
        if rk.get("dag") != idag:
            rk.clear()
            rk["dag"] = idag
        kid = None
        if vann and rk.get("n", 0) < REVANSCH_KORT_DAG:
            rk["n"] = rk.get("n", 0) + 1
            kid = _revansch_kort(data, a["revansch"])
        _djur_xp(data, 0)
        k["djur_xp"] += REVANSCH_XP if vann else 0
        k["revansch_hist"] = (k.get("revansch_hist", []) + [{"varld": a["revansch"], "mot_namn": a["mot_namn"], "vann": vann, "gav_upp": gav_upp,
                                                             "kort": kid, "tid": dt_util.now().isoformat(timespec="seconds"), "turer": a["turer"][-40:]}])[-10:]
        return
    k["arena_poang"] = k.get("arena_poang", 0) + (ARENA_VINST if vann else ARENA_FORLUST if not gav_upp else 0)
    _djur_xp(data, 0)
    k["djur_xp"] += ARENA_XP_VINST if vann else ARENA_XP_FORLUST if not gav_upp else 0
    if vann:
        _rakna(data, "arena_vinster")
        kolla_medaljer(data)
    k["arena_hist"] = (k.get("arena_hist", []) + [{
        "mot": a["mot"], "mot_namn": a["mot_namn"], "vann": vann, "gav_upp": gav_upp, "tid": dt_util.now().isoformat(timespec="seconds"),
        "jag": {x: a["jag"].get(x) for x in ("namn", "art", "steg", "niva", "max", "skold", "def")},
        "de": {x: a["de"].get(x) for x in ("namn", "art", "steg", "niva", "max", "skold", "def")},
        **({"jag_lag": [_kort_kampe(x) for x in [a["jag"], *a["jag_res"]]], "de_lag": [_kort_kampe(x) for x in [a["de"], *a["de_res"]]]}
           if a.get("jag_res") or a.get("de_res") else {}),
        "turer": a["turer"][-120:]}])[-10:]


def arena_status(data: dict) -> dict:
    k = _karta(data)
    a = k.get("arena")
    n = djur_niva(data)
    return {"niva": n, "cp": djur_cp(data), "def": djur_def(data), "traning": traning_status(data), "kraft": round(djur_kraft(data), 2), "poang": k.get("arena_poang", 0),
            "vinster": _m(data)["raknare"].get("arena_vinster", 0), "pagar": a, "hist": k.get("arena_hist", [])[-5:],
            "knuff": KNUFF, "ap_max": ARENA_AP_MAX, "ver": ARENA_VER, "lag_max": lag_max(data), "husdjur_antal": antal_husdjur(data), "drag": {x["id"]: {y: x.get(y) for y in ("ikon", "namn", "typ", "energi", "ladd", "ganger")} for x in [KNUFF, *ATTACKER]},
            "ladd_max": LADD_MAX, "svag_mot": ELEMENT_SVAG_MOT, "element": DJUR_ELEMENT}


# ---------- husdjurets rum ----------
RUM_PLATSER = ["tapet", "golv", "sang", "lampa", "tavla", "vaxt", "leksak", "fonster"]
RUM_SAKER = [
    {"id": "r_tapet_bla", "typ": "rum", "plats": "tapet", "ikon": "🟦", "namn": "Blå tapet", "pris": 40, "steg": 0, "farg": "#90caf9"},
    {"id": "r_tapet_rosa", "typ": "rum", "plats": "tapet", "ikon": "🟪", "namn": "Rosa tapet", "pris": 40, "steg": 0, "farg": "#f8bbd0"},
    {"id": "r_tapet_gron", "typ": "rum", "plats": "tapet", "ikon": "🟩", "namn": "Grön tapet", "pris": 40, "steg": 0, "farg": "#a5d6a7"},
    {"id": "r_tapet_rymd", "typ": "rum", "plats": "tapet", "ikon": "🌌", "namn": "Rymdtapet", "pris": 200, "steg": 1, "farg": "linear-gradient(#0d1b4c,#311b92)"},
    {"id": "r_tapet_regnbage", "typ": "rum", "plats": "tapet", "ikon": "🌈", "namn": "Regnbågstapet", "pris": 350, "steg": 2, "farg": "linear-gradient(90deg,#ef9a9a,#ffe082,#a5d6a7,#90caf9,#ce93d8)"},
    {"id": "r_golv_tra", "typ": "rum", "plats": "golv", "ikon": "🟫", "namn": "Trägolv", "pris": 40, "steg": 0, "farg": "#a1887f"},
    {"id": "r_golv_matta", "typ": "rum", "plats": "golv", "ikon": "🧶", "namn": "Mjuk matta", "pris": 80, "steg": 0, "farg": "#ef9a9a"},
    {"id": "r_golv_gras", "typ": "rum", "plats": "golv", "ikon": "🌱", "namn": "Gräsmatta", "pris": 120, "steg": 1, "farg": "#7cb342"},
    {"id": "r_golv_guld", "typ": "rum", "plats": "golv", "ikon": "🟨", "namn": "Guldgolv", "pris": 600, "steg": 3, "farg": "#ffd54f"},
    {"id": "r_sang_enkel", "typ": "rum", "plats": "sang", "ikon": "🛏️", "namn": "Säng", "pris": 80, "steg": 0},
    {"id": "r_sang_soffa", "typ": "rum", "plats": "sang", "ikon": "🛋️", "namn": "Soffa", "pris": 150, "steg": 1},
    {"id": "r_sang_talt", "typ": "rum", "plats": "sang", "ikon": "⛺", "namn": "Tält", "pris": 200, "steg": 1},
    {"id": "r_sang_slott", "typ": "rum", "plats": "sang", "ikon": "🏰", "namn": "Slottssäng", "pris": 700, "steg": 3},
    {"id": "r_lampa_lampa", "typ": "rum", "plats": "lampa", "ikon": "💡", "namn": "Lampa", "pris": 50, "steg": 0},
    {"id": "r_lampa_ljus", "typ": "rum", "plats": "lampa", "ikon": "🕯️", "namn": "Ljus", "pris": 60, "steg": 0},
    {"id": "r_lampa_lykta", "typ": "rum", "plats": "lampa", "ikon": "🏮", "namn": "Lykta", "pris": 120, "steg": 1},
    {"id": "r_lampa_diskokula", "typ": "rum", "plats": "lampa", "ikon": "🪩", "namn": "Discokula", "pris": 400, "steg": 2},
    {"id": "r_tavla_bild", "typ": "rum", "plats": "tavla", "ikon": "🖼️", "namn": "Tavla", "pris": 60, "steg": 0},
    {"id": "r_tavla_karta", "typ": "rum", "plats": "tavla", "ikon": "🗺️", "namn": "Skattkarta", "pris": 120, "steg": 1},
    {"id": "r_tavla_klocka", "typ": "rum", "plats": "tavla", "ikon": "🕰️", "namn": "Klocka", "pris": 150, "steg": 1},
    {"id": "r_tavla_pokal", "typ": "rum", "plats": "tavla", "ikon": "🏆", "namn": "Pokalhylla", "pris": 500, "steg": 3},
    {"id": "r_vaxt_kaktus", "typ": "rum", "plats": "vaxt", "ikon": "🌵", "namn": "Kaktus", "pris": 40, "steg": 0},
    {"id": "r_vaxt_blomma", "typ": "rum", "plats": "vaxt", "ikon": "🪴", "namn": "Krukväxt", "pris": 50, "steg": 0},
    {"id": "r_vaxt_solros", "typ": "rum", "plats": "vaxt", "ikon": "🌻", "namn": "Solros", "pris": 80, "steg": 0},
    {"id": "r_vaxt_trad", "typ": "rum", "plats": "vaxt", "ikon": "🌳", "namn": "Inomhusträd", "pris": 300, "steg": 2},
    {"id": "r_leksak_boll", "typ": "rum", "plats": "leksak", "ikon": "⚽", "namn": "Boll", "pris": 40, "steg": 0},
    {"id": "r_leksak_nalle", "typ": "rum", "plats": "leksak", "ikon": "🧸", "namn": "Nalle", "pris": 60, "steg": 0},
    {"id": "r_leksak_spel", "typ": "rum", "plats": "leksak", "ikon": "🎮", "namn": "Spelkonsol", "pris": 250, "steg": 1},
    {"id": "r_leksak_robot", "typ": "rum", "plats": "leksak", "ikon": "🤖", "namn": "Leksaksrobot", "pris": 300, "steg": 2},
    {"id": "r_leksak_raket", "typ": "rum", "plats": "leksak", "ikon": "🚀", "namn": "Leksaksraket", "pris": 450, "steg": 2},
    {"id": "r_fonster_sol", "typ": "rum", "plats": "fonster", "ikon": "🌤️", "namn": "Solfönster", "pris": 60, "steg": 0},
    {"id": "r_fonster_natt", "typ": "rum", "plats": "fonster", "ikon": "🌙", "namn": "Nattfönster", "pris": 80, "steg": 0},
    {"id": "r_fonster_snö", "typ": "rum", "plats": "fonster", "ikon": "🌨️", "namn": "Snöfönster", "pris": 100, "steg": 1},
    {"id": "r_fonster_hav", "typ": "rum", "plats": "fonster", "ikon": "🏝️", "namn": "Havsutsikt", "pris": 250, "steg": 2},
    {"id": "r_fonster_rymd", "typ": "rum", "plats": "fonster", "ikon": "🪐", "namn": "Rymdutsikt", "pris": 500, "steg": 3},
]


def rum_stall(data: dict, plats: str, sak_id: str | None, vaning=None) -> None:
    d = _m(data).get("djur")
    if not d or plats not in RUM_PLATSER:
        raise ValueError("Det går inte.")
    rum = _vaning(d, vaning)["rum"]
    if not sak_id:
        rum.pop(plats, None)
        return
    sak = _sak(sak_id)
    if not sak or sak.get("plats") != plats or sak_id not in d.get("agt", []):
        raise ValueError("Du har inte köpt den.")
    if rum.get(plats) != sak_id and _rum_ledig(d, sak_id) <= 0:
        raise ValueError(f"{sak['namn']} står redan på en annan våning. Köp en till eller flytta den.")
    rum[plats] = sak_id


RUM_MYS = 4  # så många saker i rummet: husdjuret blir hungrigt en dag senare
RUM_SET_XP = 0.05  # alla platser inredda: +5 % XP från plugg

# Våningar: varje våning är ett eget rum åt ett av husdjuren. När översta våningen har VANING_KRAV saker kan man
# bygga nästa. Varje våning gör att man kan ta med ett husdjur till i arenan. Rumsaker köps till varje våning.
VANING_MAX = 3
VANING_KRAV = 6
VANING_PRIS = [0, 300, 600]


def _vaningar(d: dict) -> list[dict]:
    v = d.get("vaningar")
    if not v:  # första gången: det gamla rummet blir våning 1, och det aktiva husdjuret bor där
        v = d["vaningar"] = [{"hid": d.get("aktiv"), "rum": d.pop("rum", None) or {}}]
    return v


def _vaning(d: dict, nr=None) -> dict:
    v = _vaningar(d)
    if nr is None or nr == "":
        return next((x for x in v if x.get("hid") and x["hid"] == d.get("aktiv")), v[0])
    try:
        return v[int(nr)]
    except (ValueError, IndexError, TypeError):
        raise ValueError("Den våningen finns inte.") from None


def _rum_agda(d: dict, sak_id: str) -> int:
    return int((d.get("rum_antal") or {}).get(sak_id) or (1 if sak_id in d.get("agt", []) else 0))


def _rum_ledig(d: dict, sak_id: str) -> int:
    """Hur många av saken som inte står i något rum."""
    return _rum_agda(d, sak_id) - sum(1 for x in _vaningar(d) for s in x["rum"].values() if s == sak_id)


def _bonus_av(rum: dict) -> dict:
    n = sum(1 for p in RUM_PLATSER if rum.get(p))
    return {"saker": n, "max": len(RUM_PLATSER), "mys": n >= RUM_MYS, "set": n >= len(RUM_PLATSER),
            "mys_grans": RUM_MYS, "xp": round(RUM_SET_XP * 100)}


def rum_bonus(data: dict) -> dict:
    """Bonusen för det aktiva husdjurets eget rum (ingen bonus om det inte har någon våning)."""
    d = _m(data).get("djur") or {}
    if not d:
        return _bonus_av({})
    v = next((x for x in _vaningar(d) if x.get("hid") == d.get("aktiv")), None)
    return {**_bonus_av(v["rum"] if v else {}), "eget_rum": bool(v)}


def vaningar(data: dict) -> dict:
    d = _m(data).get("djur") or {}
    if not d:
        return {"lista": [], "max": VANING_MAX}
    v = _vaningar(d)
    nasta = len(v) if len(v) < VANING_MAX else None
    topp = _bonus_av(v[-1]["rum"])["saker"]
    return {"lista": [{"nr": i, "hid": x.get("hid"), "rum": x["rum"], "bonus": _bonus_av(x["rum"])} for i, x in enumerate(v)],
            "max": VANING_MAX, "krav": VANING_KRAV, "topp_saker": topp,
            "nasta": {"nr": nasta, "pris": VANING_PRIS[nasta], "kan": topp >= VANING_KRAV} if nasta is not None else None,
            "antal": {k: _rum_agda(d, k) for k in d.get("agt", []) if k.startswith("r_")}}


def vaning_kop(data: dict) -> None:
    m = _m(data)
    d = m.get("djur")
    if not d:
        raise ValueError("Du behöver ett husdjur först.")
    v = _vaningar(d)
    if len(v) >= VANING_MAX:
        raise ValueError(f"Huset har redan {VANING_MAX} våningar.")
    if _bonus_av(v[-1]["rum"])["saker"] < VANING_KRAV:
        raise ValueError(f"Inred översta våningen med minst {VANING_KRAV} saker först.")
    pris = VANING_PRIS[len(v)]
    if m.get("saldo", 0) < pris:
        raise ValueError(f"En ny våning kostar {pris} ⭐ (du har {m.get('saldo', 0)}).")
    ge(data, -pris, f"🏗️ Byggde våning {len(v) + 1} i husdjurens hus", None, "🛍️")
    boende = {x.get("hid") for x in v}
    ledig = next((h["id"] for h in d.get("husdjur", []) if h["id"] not in boende), None)
    v.append({"hid": ledig, "rum": {}})


def vaning_djur(data: dict, nr, hid: str | None) -> None:
    """Välj vem som bor på en våning. Bor husdjuret redan på en annan våning byter de plats."""
    d = _m(data).get("djur")
    if not d:
        raise ValueError("Det går inte.")
    v = _vaning(d, nr)
    if hid and not any(h["id"] == hid for h in d.get("husdjur", [])):
        raise ValueError("Det husdjuret har du inte.")
    annan = next((x for x in _vaningar(d) if hid and x.get("hid") == hid and x is not v), None)
    if annan:
        annan["hid"] = v.get("hid")
    v["hid"] = hid or None


def lag_max(data: dict | None) -> int:
    """Så många husdjur man kan ta med till arenan: en per våning (och inte fler än man har)."""
    d = _m(data or {}).get("djur") or {}
    return min(ARENA_LAG_MAX, len(_vaningar(d)) if d else 1, max(1, antal_husdjur(data)))


# ---------- utvecklingsformer och titlar ----------
FORMER = [  # (id, ikon, namn, titel, räknare, gräns)
    ("blixt", "⚡", "Blixtform", "⚡ Glosblixten", "rekord_max", 20),
    ("visdom", "📚", "Visdomsform", "📚 Bokmalen", "las_klara", 3),
    ("prick", "🎯", "Prickform", "🎯 Prickskytten", "full_pott", 3),
    ("flit", "✨", "Flitform", "✨ Flitmyran", "ovningar", 40),
    ("boss", "⚔️", "Hjälteform", "⚔️ Bossjägaren", "bossar", 2),
]


def _former(data: dict) -> list[tuple]:
    r = _m(data)["raknare"]
    return [f for f in FORMER if r.get(f[4], 0) >= f[5]]


def djur_form(data: dict, steg: int) -> dict | None:
    """Djuret utvecklas efter vanor (från storleken Liten). Den vana där barnet kommit längst vinner."""
    h = _aktivt(data)
    return _form_av(h.get("raknare", {}) if h else _m(data)["raknare"], steg)


def _form_av(r: dict, steg: int) -> dict | None:
    """Varje husdjur utvecklas efter vad barnet har gjort medan just det djuret var med."""
    if steg < 2:
        return None
    upplasta = sorted([f for f in FORMER if r.get(f[4], 0) >= f[5]], key=lambda f: -(r.get(f[4], 0) / f[5]))
    if not upplasta:
        return None
    f = upplasta[0]
    return {"id": f[0], "ikon": f[1], "namn": f[2]}


def titel(data: dict) -> str | None:
    """Titeln som syns vid namnet på topplistan."""
    m = _m(data)
    st = djur(data) or {}
    if st.get("steg", 0) >= 5:
        return "👑 Legenden"
    if pass_status(data)["niva"] >= PASS_NIVAER:
        return "🎟️ Månadens mästare"
    if _streak(m["ovningsdagar"]) >= 30:
        return "🔥 Eldsjälen"
    r = m["raknare"]
    f = sorted(_former(data), key=lambda f: -(r.get(f[4], 0) / f[5]))
    return f[0][3] if f else None


# ---------- lag: lagboss, lagbonus och lagstrid 2 mot 2 ----------
# Föräldrarna skapar lagen (lag.json). Ett barn är med i högst ett lag.
LAG_MARKEN = ["🏳️", "🦁", "🐺", "🦅", "🐉", "⚡", "🔥", "🌊", "⭐", "🚀", "🛡️", "👑"]
LAG_MAX = 4
LAG_BONUS_PER = 0.05  # +5 % skada för varje lagmedlem som har pluggat idag (även en själv)
LAGBOSSAR = [
    {"ikon": "🐲", "namn": "Läxdraken Maxi"}, {"ikon": "🦖", "namn": "Glos-Rex"}, {"ikon": "🐙", "namn": "Kraken Glömska"},
    {"ikon": "👹", "namn": "Jätten Slarv"}, {"ikon": "🤖", "namn": "Megaroboten"}, {"ikon": "🧊", "namn": "Isjätten"},
    {"ikon": "🌋", "namn": "Lavamonstret"}, {"ikon": "👻", "namn": "Spökkungen"},
]
LAGBOSS_ANDEL = 0.7  # lagbossens liv = 70 % av vad lagmedlemmarna brukar plugga tillsammans en vecka
LAGBOSS_MIN = 150
LAGBOSS_BELONING = 40  # ⭐ till varje lagmedlem när bossen är besegrad
LAGSTRID_VINST, LAGSTRID_FORLUST = 15, 3  # arenapoäng 🏆
LAGSTRID_XP_VINST, LAGSTRID_XP_FORLUST = 20, 6
UTMANARE = ["Skuggan", "Blixten", "Klon-Kalle", "Vilda Vera", "Turbo", "Mörkermyran", "Kapten Kaos", "Gnistan"]


def _dag_poang(data: dict, iso: str) -> int:
    return sum(x["p"] for x in _m(data)["logg"] if x["p"] > 0 and x.get("ikon") not in EJ_SKADA and x["tid"][:10] == iso)


def _vecka_nu() -> str:
    return "{}-W{:02d}".format(*dt_util.now().date().isocalendar()[:2])


def lag_satt(data: dict, lag: dict | None, bonus: int) -> None:
    """Spara barnets lag och dagens lagbonus i barnets data (läses av djur_kraft)."""
    m = _m(data)
    if not lag:
        m.pop("lag", None)
        return
    m["lag"] = {"id": lag["id"], "namn": lag["namn"], "marke": lag["marke"], "dag": dt_util.now().date().isoformat(), "bonus": int(bonus)}


def lag_bonus(data: dict) -> float:
    lag = _m(data).get("lag")
    if not lag or lag.get("dag") != dt_util.now().date().isoformat():
        return 0.0
    return LAG_BONUS_PER * max(0, min(LAG_MAX, int(lag.get("bonus", 0))))


def lag_kort(data: dict) -> dict:
    """Det en vän i ett annat hem behöver för ett vänlag."""
    return {"vecka_id": _vecka_nu(), "vecka": _vecko_poang(data).get(_vecka_nu(), 0), "dag": dt_util.now().date().isoformat(),
            "idag": _dag_poang(data, dt_util.now().date().isoformat()) > 0, "mal": boss_mal_vecka(data),
            "cp": djur_cp(data) if _m(data).get("djur") else 0, "def": djur_def(data)}


def lag_status(lag: dict, medlemmar: list[tuple[str, str, dict]], vanner: list[dict] | None = None) -> dict:
    """Lagets läge. medlemmar = [(barn-id, namn, data)], vanner = vänners senast hämtade kort."""
    idag = dt_util.now().date().isoformat()
    vecka = _vecka_nu()
    ar, v = int(vecka[:4]), int(vecka[-2:])
    boss = LAGBOSSAR[(ar * 53 + v) % len(LAGBOSSAR)]
    hp = max(LAGBOSS_MIN, round(sum(boss_mal_vecka(d) for _i, _n, d in medlemmar) * LAGBOSS_ANDEL))
    folk = []
    for bid, namn, d in medlemmar:
        dj = _m(d).get("djur") or {}
        folk.append({"id": bid, "namn": namn, "art": dj.get("art"), "djur": dj.get("namn"), "steg": _djur_steg(d),
                     "cp": djur_cp(d) if dj else 0, "def": djur_def(d), "idag": _dag_poang(d, idag) > 0,
                     "vecka": _vecko_poang(d).get(vecka, 0)})
    for v in vanner or []:
        lk = v.get("lag") or {}
        denna = lk.get("vecka_id") == vecka
        hp += round((lk.get("mal") or 0) * LAGBOSS_ANDEL)
        folk.append({"id": "van:" + v["kod"], "namn": v.get("smeknamn", "?"), "art": v.get("art"), "djur": "", "steg": v.get("steg", 0),
                     "cp": lk.get("cp", 0), "def": lk.get("def", 0), "idag": bool(lk.get("idag")) and lk.get("dag") == idag,
                     "vecka": lk.get("vecka", 0) if denna else 0, "van": True})
    skada = sum(x["vecka"] for x in folk)
    idag_n = sum(1 for x in folk if x["idag"])
    slut = dt_util.now().date() + timedelta(days=6 - dt_util.now().date().weekday())
    return {"id": lag["id"], "namn": lag["namn"], "marke": lag["marke"], "medlemmar": folk,
            "bonus": idag_n, "bonus_pct": round(idag_n * LAG_BONUS_PER * 100), "bonus_per": round(LAG_BONUS_PER * 100),
            "boss": {**boss, "hp": hp, "skada": min(skada, hp), "klar": skada >= hp, "vecka": vecka,
                     "slut": slut.isoformat(), "beloning": LAGBOSS_BELONING}}


def lagboss_belona(data: dict, st: dict) -> bool:
    """Ge lagbossens belöning till barnet en gång per vecka när laget har besegrat den."""
    b = st["boss"]
    if not b["klar"]:
        return False
    if ge(data, LAGBOSS_BELONING, f"{st['marke']} Laget {st['namn']} besegrade {b['namn']} {b['ikon']}!", f"lagboss:{b['vecka']}", "🏳️"):
        _rakna(data, "lagbossar")
        return True
    return False


def _utmanarlag(lag: list[dict]) -> list[dict]:
    """Ett datorstyrt lag som är ungefär lika starkt som barnens."""
    namn = random.sample(UTMANARE, len(lag))
    arter = random.sample([x for x in DJUR if x not in {k.get("art") for k in lag}] or DJUR, len(lag))
    ut = []
    for i, k in enumerate(lag):
        f = random.uniform(0.92, 1.05)
        sk = random.choice([x for x in SKOLDAR if x["def"] <= max(5, k.get("def", 0) + 5)] + [None])
        mx = max(10, round(k["max"] * f))
        ut.append({"agare": "ai", "namn": namn[i], "art": arter[i], "steg": k["steg"], "niva": k["niva"], "cp": round(k["cp"] * f),
                   "liv": mx, "max": mx, "ap": ARENA_AP_START, "drag": {a: max(1, round(v * f)) for a, v in k["drag"].items()},
                   "skold": sk["id"] if sk else "", "def": sk["def"] if sk else 0})
    return ut


def lagstrid_start(data: dict, jag: str, lag_namn: str, kampar: list[dict], de: list[dict] | None = None, de_namn: str = "") -> dict:
    """kampar[0] är barnets eget husdjur (styrs av barnet), resten styrs av datorn."""
    m = _m(data)
    if not m.get("djur"):
        raise ValueError("Du behöver ett husdjur först.")
    if len(kampar) < 2:
        raise ValueError("Laget behöver minst två husdjur för en lagstrid.")
    k = _karta(data)
    if k.get("arena") or k.get("lagstrid"):
        raise ValueError("Du har redan en strid som pågår.")
    if k.get("energi", 0) < 1:
        raise ValueError("Du behöver 1 ⚡ energi för en lagstrid. Plugga så laddas den!")
    k["energi"] -= 1
    for x in kampar + (de or []):  # laddattacker finns bara i arenan och mot bossar
        x["drag"] = {a: v for a, v in x["drag"].items() if not _drag_info(a).get("ladd")}
    k["lagstrid"] = {"jag": jag, "lag_namn": lag_namn, "lag": kampar, "de": de or _utmanarlag(kampar),
                     "de_namn": de_namn or "Utmanarlaget", "turer": [], "start": dt_util.now().isoformat(timespec="seconds")}
    return k["lagstrid"]


def _levande(lista: list[dict]) -> list[int]:
    return [i for i, x in enumerate(lista) if x["liv"] > 0]


def _ls_slag(sida: str, i: int, kampe: dict, at_id: str, mal_sida: str, mal_lista: list[dict], mal_i: int) -> dict:
    kampe["ap"] -= _drag_info(at_id)["energi"]
    x = _slag(kampe, at_id, mal_lista[mal_i])
    return {"sida": sida, "i": i, "at": at_id, "mal_sida": mal_sida, "mal": mal_i, **x}


def lagstrid_drag(data: dict, at_id: str, mal: int) -> dict:
    k = _karta(data)
    s = k.get("lagstrid")
    if not s:
        raise ValueError("Ingen lagstrid pågår.")
    lag, de = s["lag"], s["de"]
    h = []
    jag = lag[0]
    if jag["liv"] > 0:
        if at_id not in jag["drag"]:
            raise ValueError("Det draget kan ditt husdjur inte.")
        if _drag_info(at_id)["energi"] > jag["ap"]:
            raise ValueError(f"Du behöver {_drag_info(at_id)['energi']} ⚡ i striden. Använd Knuff 🐾 och vänta en tur.")
        lev = _levande(de)
        h.append(_ls_slag("lag", 0, jag, at_id, "de", de, mal if mal in lev else lev[0]))
    for i, x in enumerate(lag[1:], 1):  # lagkamraterna (datorn styr) anfaller den svagaste
        lev = _levande(de)
        if x["liv"] > 0 and lev:
            m_i = min(lev, key=lambda j: de[j]["liv"])
            h.append(_ls_slag("lag", i, x, _ai_val(x, de[m_i]), "de", de, m_i))
    for i, x in enumerate(de):  # motståndarna anfaller någon i laget
        lev = _levande(lag)
        if x["liv"] > 0 and lev:
            m_i = random.choice(lev)
            h.append(_ls_slag("de", i, x, _ai_val(x, lag[m_i]), "lag", lag, m_i))
    for x in lag + de:
        x["ap"] = min(ARENA_AP_MAX, x["ap"] + ARENA_AP_TUR)
    tur = {"h": h, "liv_lag": [x["liv"] for x in lag], "liv_de": [x["liv"] for x in de]}
    s["turer"].append(tur)
    if not _levande(de) or not _levande(lag) or len(s["turer"]) >= 30:
        vann = not _levande(de) and bool(_levande(lag))
        tur["slut"] = "vinst" if vann else "forlust"
        _lagstrid_slut(data, vann)
    return tur


def lagstrid_ge_upp(data: dict) -> None:
    if _karta(data).get("lagstrid"):
        _lagstrid_slut(data, False, gav_upp=True)


def _lagstrid_slut(data: dict, vann: bool, gav_upp: bool = False) -> None:
    k = _karta(data)
    s = k.pop("lagstrid")
    k["arena_poang"] = k.get("arena_poang", 0) + (LAGSTRID_VINST if vann else 0 if gav_upp else LAGSTRID_FORLUST)
    _djur_xp(data, 0)
    k["djur_xp"] += LAGSTRID_XP_VINST if vann else 0 if gav_upp else LAGSTRID_XP_FORLUST
    if vann:
        _rakna(data, "lagstrid_vinster")
        kolla_medaljer(data)
    kort = lambda x: {y: x.get(y) for y in ("namn", "art", "steg", "niva", "max", "skold", "def")}  # noqa: E731
    k["lagstrid_hist"] = (k.get("lagstrid_hist", []) + [{
        "lag_namn": s["lag_namn"], "de_namn": s["de_namn"], "vann": vann, "gav_upp": gav_upp,
        "tid": dt_util.now().isoformat(timespec="seconds"), "lag": [kort(x) for x in s["lag"]], "de": [kort(x) for x in s["de"]],
        "turer": s["turer"][-30:]}])[-5:]


def lagstrid_status(data: dict) -> dict:
    k = _karta(data)
    return {"pagar": k.get("lagstrid"), "hist": k.get("lagstrid_hist", [])[-3:], "vinster": _m(data)["raknare"].get("lagstrid_vinster", 0),
            "vinst": LAGSTRID_VINST, "forlust": LAGSTRID_FORLUST}


# ---------- fångstkista: en belöning direkt när barnet lägger in läxor och prov ----------
KISTA_DAG = 4  # högst så många kistor per dag
KISTA_TYPER = {
    "brons": {"ikon": "🎁", "namn": "Kista"},
    "silver": {"ikon": "💎", "namn": "Silverkista"},
    "guld": {"ikon": "👑", "namn": "Guldkista"},
}
# (vikt, vad) per kista. Guldkistan ger alltid kort + energi + stjärnor.
KISTA_INNEHALL = {
    "brons": [(60, ("stjarnor", 3, 6)), (30, ("energi", 1, 1)), (10, ("kort", 1, 1))],
    "silver": [(45, ("stjarnor", 6, 10)), (35, ("energi", 2, 2)), (20, ("kort", 1, 1))],
}


def kista_ge(data: dict, typ: str, orsak: str, nyckel: str) -> bool:
    m = _m(data)
    if nyckel in m["nycklar"]:
        return False
    idag = dt_util.now().date().isoformat()
    kd = m.setdefault("kista_dag", {})
    if kd.get("dag") != idag:
        kd.clear()
        kd.update({"dag": idag, "n": 0})
    if kd["n"] >= KISTA_DAG:
        return False
    kd["n"] += 1
    m["nycklar"].append(nyckel)
    m["kistor"] = (m.get("kistor", []) + [{"id": f"{random.getrandbits(40):x}", "typ": typ, "orsak": orsak, "nyckel": nyckel,
                                           "tid": dt_util.now().isoformat(timespec="minutes")}])[-10:]
    return True


def kista_ta_bort(data: dict, nyckel: str) -> None:
    """Barnet tog bort det som gav kistan: oöppnad kista försvinner också."""
    m = _m(data)
    m["kistor"] = [x for x in m.get("kistor", []) if x.get("nyckel") != nyckel]


def _kista_kort(data: dict) -> str:
    kort = _m(data).get("kort", {})
    k = _m(data).get("karta") or {}
    hogsta = min(len(VARLDAR) - 1, (k.get("niva", 1) - 1) // NIVA_PER_VARLD + 1)
    alla = [f"{VARLDAR[v]['id']}:{i}" for v in range(hogsta + 1) for i in range(9)]
    saknas = [x for x in alla if not kort.get(x)]
    kid = random.choice(saknas) if saknas and random.random() < 0.6 else random.choice(alla)
    _kort_ge(data, kid)
    return kid


def kista_oppna(data: dict, kista_id: str) -> dict:
    m = _m(data)
    x = next((y for y in m.get("kistor", []) if y["id"] == kista_id), None)
    if not x:
        raise ValueError("Kistan finns inte.")
    m["kistor"].remove(x)
    if x["typ"] == "guld":
        delar = [("kort", 1, 1), ("energi", 2, 2), ("stjarnor", 10, 10)]
    else:
        lista = KISTA_INNEHALL.get(x["typ"], KISTA_INNEHALL["brons"])
        delar = [random.choices([v for _w, v in lista], weights=[w for w, _v in lista])[0]]
    ut = {"typ": x["typ"], "saker": []}
    for vad, lo, hi in delar:
        n = random.randint(lo, hi)
        if vad == "stjarnor":
            ge(data, n, f"{KISTA_TYPER[x['typ']]['ikon']} {KISTA_TYPER[x['typ']]['namn']}: {x['orsak']}", None, "🎁")
            ut["saker"].append({"ikon": "⭐", "text": f"+{n} ⭐"})
        elif vad == "energi":
            k = _karta(data)
            k["energi"] = min(ENERGI_MAX, k.get("energi", 0) + n)
            ut["saker"].append({"ikon": "⚡", "text": f"+{n} ⚡"})
        else:
            kid = _kista_kort(data)
            info = _kort_info(kid)
            ut["saker"].append({"ikon": info["ikon"], "text": f"🃏 {info['namn']}"})
    m["kista_senast"] = ut
    return ut


def kista_status(data: dict) -> dict:
    m = _m(data)
    return {"kistor": [{**x, **KISTA_TYPER.get(x["typ"], KISTA_TYPER["brons"])} for x in m.get("kistor", [])], "typer": KISTA_TYPER, "per_dag": KISTA_DAG}


# ---------- provboss: varje prov blir ett monster som man gör svagare genom att plugga ----------
PROVBOSS_DAG_SKADA = 0.15  # varje pluggdag före provet
PROVBOSS_KLART_SKADA = 0.20  # allt inför provet klart i tid
PROVBOSS_MAX_SKADA = 0.80
PROVBOSS_FORE = 1  # slutstriden öppnar dagen före provet
PROVBOSS_EFTER = 3  # och går att göra så här många dagar efter
PROVBOSS_STARK = 1.6  # en opluggad provboss har mer liv än husdjuret
PROVBOSS_SLAG = 1.15  # och slår lite hårdare
P_PROVBOSS = 20
PROVBOSS_XP = 10
PROVBOSS_IKONER = ["👹", "👺", "🐲", "👾", "🤖", "🧟", "🦑", "🦂", "🐉", "👻"]
PROVBOSS_ELEMENT = ["eld", "vatten", "blixt", "natur", "is", "kraft"]


def _provboss_info(data: dict, u: dict) -> dict:
    h = sum(ord(c) for c in u["id"])
    el = PROVBOSS_ELEMENT[h % len(PROVBOSS_ELEMENT)]
    dagar = len([d for d in u.get("studiedagar", []) if d < u["datum"]])
    klart = bool(u.get("klart")) and u["klart"][:10] < u["datum"]
    skada = min(PROVBOSS_MAX_SKADA, min(5, dagar) * PROVBOSS_DAG_SKADA + (PROVBOSS_KLART_SKADA if klart else 0))
    idag = dt_util.now().date()
    datum = date.fromisoformat(u["datum"])
    amne = (u.get("amne_namn") or u["namn"]).strip()
    return {"id": u["id"], "prov": u["namn"], "namn": f"{amne[:1].upper()}{amne[1:]}-monstret", "ikon": PROVBOSS_IKONER[h % len(PROVBOSS_IKONER)],
            "element": el, "svag": ELEMENT_SVAG_MOT[el], "datum": u["datum"], "dagar_kvar": (datum - idag).days,
            "pluggdagar": dagar, "klart": klart, "skada": round(skada * 100),
            "oppen": -PROVBOSS_EFTER <= (datum - idag).days <= PROVBOSS_FORE, "vunnen": bool(u.get("provboss_vunnen")),
            "pluggat_idag": idag.isoformat() in u.get("studiedagar", []), "pluggat_vantar": idag.isoformat() in (u.get("pluggat_vantar") or [])}


def provboss_lista(data: dict) -> list[dict]:
    idag = dt_util.now().date()
    ut = []
    for u in data.get("uppdrag", []):
        if u.get("typ") != "prov":
            continue
        try:
            dagar = (date.fromisoformat(u["datum"]) - idag).days
        except (ValueError, KeyError):
            continue
        if dagar >= -PROVBOSS_EFTER:
            ut.append(_provboss_info(data, u))
    return sorted(ut, key=lambda x: x["datum"])


def provboss_start(data: dict, uid: str) -> dict:
    m = _m(data)
    if not m.get("djur"):
        raise ValueError("Du behöver ett husdjur först.")
    u = next((x for x in data.get("uppdrag", []) if x["id"] == uid and x.get("typ") == "prov"), None)
    if not u:
        raise ValueError("Provet finns inte.")
    info = _provboss_info(data, u)
    if info["vunnen"]:
        raise ValueError("Den provbossen har du redan besegrat!")
    if not info["oppen"]:
        raise ValueError(f"Slutstriden öppnar dagen före provet. Plugga så länge, så blir {info['namn']} svagare!")
    k = _karta(data)
    if k.get("arena") or k.get("lagstrid"):
        raise ValueError("Gör klart striden som pågår först.")
    vi = min(len(VARLDAR) - 1, (k.get("niva", 1) - 1) // NIVA_PER_VARLD)
    de = _boss_kampe(data, vi)
    s = info["skada"] / 100
    de["drag"] = {a: max(1, round(v * (PROVBOSS_SLAG - s / 2))) for a, v in de["drag"].items()}
    de["max"] = round(de["max"] * PROVBOSS_STARK / (1.1 + 0.06 * vi))
    de["liv"] = max(1, round(de["max"] * (1 - s)))
    de.update({"namn": info["namn"], "art": info["ikon"], "element": info["element"]})
    k["arena"] = {"mot": "boss", "mot_namn": info["namn"], "provboss": uid, "jag": _kampe(data, "jag"), "de": de,
                  "turer": [], "start": dt_util.now().isoformat(timespec="seconds")}
    return k["arena"]


def _provboss_slut(data: dict, a: dict, vann: bool, gav_upp: bool) -> None:
    k = _karta(data)
    u = next((x for x in data.get("uppdrag", []) if x["id"] == a["provboss"]), None)
    trofe = None
    if vann and u and not u.get("provboss_vunnen"):
        u["provboss_vunnen"] = dt_util.now().isoformat(timespec="minutes")
        ge(data, P_PROVBOSS, f"Besegrade {a['mot_namn']} ({u['namn']})", f"provboss:{u['id']}", "🏆")
        trofe = {"namn": a["mot_namn"], "ikon": a["de"]["art"], "prov": u["namn"], "datum": u["datum"]}
        k["provtrofeer"] = (k.get("provtrofeer", []) + [trofe])[-60:]
        _djur_xp(data, 0)
        k["djur_xp"] += PROVBOSS_XP
    k["revansch_hist"] = (k.get("revansch_hist", []) + [{"provboss": a["provboss"], "mot_namn": a["mot_namn"], "vann": vann, "gav_upp": gav_upp,
                                                         "trofe": trofe, "tid": dt_util.now().isoformat(timespec="seconds"), "turer": a["turer"][-40:]}])[-10:]


# ---------- husdjuret frågar efter skolan: fick du någon läxa idag? ----------
P_LAXFRAGA = 2
LAXFRAGA_FRAN = 12  # klockslag


def laxfraga(data: dict) -> dict | None:
    nu = dt_util.now()
    idag = nu.date().isoformat()
    m = _m(data)
    if nu.weekday() >= 5 or nu.hour < LAXFRAGA_FRAN or m.get("laxfraga") == idag or m.get("registrerat_dag") == idag or ledig(data, nu.date()):
        return None
    lektioner = sorted([x for x in data.get("lektioner", []) if x.get("dag") == nu.weekday() and not x.get("ej")], key=lambda x: x.get("start") or "")
    amnen = list(dict.fromkeys(x["namn"] for x in lektioner))
    schema = [s["namn"] for s in data.get("schema", []) if int(s["kommer"]) == nu.weekday()]
    return {"amnen": amnen, "schema": schema, "p": P_LAXFRAGA}


def laxfraga_svar(data: dict, ja: bool) -> None:
    idag = dt_util.now().date().isoformat()
    m = _m(data)
    if m.get("laxfraga") == idag:
        return
    m["laxfraga"] = idag
    if not ja:
        ge(data, P_LAXFRAGA, "Berättade för husdjuret att det inte blev någon läxa idag", f"laxfraga:{idag}", "🐾")


def har_registrerat(data: dict) -> None:
    _m(data)["registrerat_dag"] = dt_util.now().date().isoformat()


# ---------- veckans koll: alla läxor i läxschemat inlagda i tid ----------
P_VECKOKOLL = 15


def veckokoll(data: dict) -> dict | None:
    st = schema_status(data)
    if not st:
        return None
    idag = dt_util.now().date()
    mandag = (idag - timedelta(days=idag.weekday())).isoformat()
    return {"klara": sum(1 for x in st if x["status"] == "i_tid"), "av": len(st), "miss": any(x["status"] in ("sent", "ej") for x in st),
            "klar": f"veckokoll:{mandag}" in _m(data)["nycklar"], "p": P_VECKOKOLL}


def _veckokoll_kolla(data: dict) -> None:
    st = schema_status(data)
    if not st or not all(x["status"] == "i_tid" for x in st):
        return
    idag = dt_util.now().date()
    mandag = (idag - timedelta(days=idag.weekday())).isoformat()
    m = _m(data)
    if ge(data, P_VECKOKOLL, "📅 Veckans koll: alla läxor inlagda i tid!", f"veckokoll:{mandag}", "📅"):
        m["skydd"] = min(SKYDD_MAX, m.get("skydd", 0) + 1)
        kista_ge(data, "guld", "Veckans koll", f"kista:veckokoll:{mandag}")


# ---------- husdjuret frågar efter studiematerial till ämnen som saknar det ----------
MATERIAL_VANTA = 3  # "inte nu" = frågar inte om ämnet igen på så här många dagar


def har_material(a: dict) -> bool:
    return any(b.get("sidor") for b in a.get("bocker", [])) or bool(a.get("glosor")) or bool((a.get("anteckningar") or "").strip())


def material_fraga(data: dict) -> dict | None:
    """Ett ämne utan studiematerial som husdjuret frågar om. Ämnen man har lektion i idag först."""
    nu = dt_util.now()
    idag = nu.date().isoformat()
    vanta = _m(data).get("material_vanta", {})
    lekt = [x for x in data.get("lektioner", []) if not x.get("ej")]
    idag_amnen = {x.get("amne") for x in lekt if x.get("dag") == nu.weekday()}
    vecka_amnen = {x.get("amne") for x in lekt}
    saknar = [a for a in data.get("amnen", []) if not har_material(a) and vanta.get(a["id"], "") <= idag]
    if not saknar:
        return None
    saknar.sort(key=lambda a: (a["id"] not in idag_amnen, a["id"] not in vecka_amnen))
    a = saknar[0]
    return {"amne": a["id"], "namn": a["namn"], "idag": a["id"] in idag_amnen and nu.weekday() < 5, "fler": len(saknar) - 1}


def material_vanta(data: dict, amne_id: str) -> None:
    v = _m(data).setdefault("material_vanta", {})
    v[amne_id] = (dt_util.now().date() + timedelta(days=MATERIAL_VANTA)).isoformat()


def material_ny(data: dict, a: dict) -> None:
    """Barnet lade in det första studiematerialet i ett ämne."""
    _m(data).get("material_vanta", {}).pop(a["id"], None)
    kista_ge(data, "silver", f"Första materialet i {a['namn']}", f"kista:material:{a['id']}")


# ---------- lektionsschemat i widgeten: nästa ämne och närmaste rast ----------
RAST_MIN = 5  # minuter mellan lektioner som räknas som rast
LUNCH_MIN = 30


def _min(hhmm: str) -> int | None:
    try:
        h, m = str(hhmm).split(":")
        return int(h) * 60 + int(m)
    except (ValueError, AttributeError):
        return None


def _hhmm(n: int) -> str:
    return f"{n // 60:02d}:{n % 60:02d}"


def lektion_nu(data: dict) -> dict | None:
    lekt = [x for x in data.get("lektioner") or [] if not x.get("ej")]  # bara barnets egna lektioner (inte andra gruppens vid delad tid)
    if not lekt:
        return None
    nu = dt_util.now()
    klocka = nu.hour * 60 + nu.minute
    ledig_idag = ledig(data, nu.date())
    idag = [] if ledig_idag else sorted([x for x in lekt if x.get("dag") == nu.weekday() and _min(x.get("start")) is not None], key=lambda x: _min(x["start"]))
    ut = {"nu": None, "nasta": None, "nasta_dag": None, "rast": None, "byte": None, "ledig": ledig_idag}
    byten = []
    for i, x in enumerate(idag):
        st = _min(x["start"])
        sl = _min(x.get("slut")) or (_min(idag[i + 1]["start"]) if i + 1 < len(idag) else st + 40)
        byten += [st, sl]
        if st <= klocka < sl:
            ut["nu"] = {"namn": x["namn"], "slut": _hhmm(sl)}
        if st > klocka and not ut["nasta"]:
            ut["nasta"] = {"namn": x["namn"], "start": x["start"]}
        if i + 1 < len(idag) and not ut["rast"]:
            nst = _min(idag[i + 1]["start"])
            if nst - sl >= RAST_MIN and nst > klocka:
                ut["rast"] = {"start": _hhmm(sl), "slut": _hhmm(nst), "nu": sl <= klocka, "lunch": nst - sl >= LUNCH_MIN}
    if not ut["nasta"] and not ut["nu"]:  # skoldagen är slut: första lektionen nästa skoldag
        for n in range(1, 21):  # nästa skoldag med lektioner som inte är ledig
            d = nu.date() + timedelta(days=n)
            forsta = sorted([x for x in lekt if x.get("dag") == d.weekday() and _min(x.get("start")) is not None], key=lambda x: _min(x["start"]))
            if forsta and not ledig(data, d):
                ut["nasta"] = {"namn": forsta[0]["namn"], "start": forsta[0]["start"]}
                ut["nasta_dag"] = "imorgon" if n == 1 else VECKODAGAR[d.weekday()] if n < 7 else f"{VECKODAGAR[d.weekday()]} {d.day}/{d.month}"
                if n == 1 or ledig(data, nu.date() + timedelta(days=1)):
                    ut["ledig_imorgon"] = ledig(data, nu.date() + timedelta(days=1))
                break
    kommande = [b for b in byten if b > klocka]
    if kommande:
        ut["byte"] = nu.replace(hour=min(kommande) // 60, minute=min(kommande) % 60, second=5, microsecond=0).isoformat()
    return ut


# ---------- från skolan: händelser och kom ihåg ur veckobrevet ----------
_INFO_VANLIGA = {"skolan", "skola", "eleverna", "elever", "klassen", "årskurs", "kommer", "dagen", "under", "efter", "innan", "gärna", "finns", "alla", "till"}


def _info_ord(t: str) -> list[str]:
    return _re.sub(r"[^a-zåäö0-9 ]", " ", str(t or "").lower()).split()


def samma_info(a: dict, b: dict) -> bool:
    """Samma händelse från skolan: samma dag och liknande text, eller ett gemensamt ovanligt ord
    (t.ex. "Julmingel." och "Julmingel F-3! 15.00-17.30", "Utflykt årskurs 1-3 Tekniska museet." och
    "Utflykt till Tekniska museet. Ta med: ...")."""
    if (a.get("datum") or "") != (b.get("datum") or "") or not a.get("datum"):
        return a.get("text", "").strip().lower() == b.get("text", "").strip().lower() and not a.get("datum") and not b.get("datum")
    import difflib

    oa, ob = _info_ord(a.get("text")), _info_ord(b.get("text"))
    if difflib.SequenceMatcher(None, " ".join(oa[:4]), " ".join(ob[:4])).ratio() > 0.6:
        return True
    sa = {w for w in oa if len(w) >= 5 and w not in _INFO_VANLIGA}
    return bool(sa & {w for w in ob if len(w) >= 5 and w not in _INFO_VANLIGA})


def sla_ihop_info(a: dict, b: dict) -> dict:
    """Behåll den utförligaste texten, och lägg till "Ta med: ..." om bara den andra har det."""
    lang, kort = (a, b) if len(a.get("text", "")) >= len(b.get("text", "")) else (b, a)
    text = lang.get("text", "")
    m = _re.search(r"ta med:?.*", kort.get("text", ""), _re.I)
    if m and "ta med" not in text.lower():
        text = f"{text.rstrip()} {m.group(0)}"
    ut = {**kort, **lang, "text": text[:300], "tid": lang.get("tid") or kort.get("tid") or ""}
    if a.get("ledig") or b.get("ledig"):
        ut["ledig"] = True
    return ut


def skolinfo(data: dict) -> list[dict]:
    """Det som är aktuellt: händelser de närmaste 3 veckorna och veckans kom ihåg.
    Samma sak från flera veckobrev och från kalendern visas en gång."""
    idag = dt_util.now().date()
    mandag = idag - timedelta(days=idag.weekday())
    if idag.weekday() >= 5:
        mandag += timedelta(days=7)
    ut: list[dict] = []

    def lagg(x: dict) -> None:
        for i, y in enumerate(ut):
            if samma_info(x, y):
                bas = y if not y.get("kalender") else x  # veckobrevets rad behåller sitt id (✕-knappen) och sin typ
                ut[i] = {**sla_ihop_info(y, x), "id": bas.get("id"), "kalender": bas.get("kalender", False), "dagar": y.get("dagar")}
                if bas.get("kalender"):
                    ut[i]["ny_start"] = bas.get("ny_start")
                return
        ut.append(x)

    for x in data.get("skolinfo", []):
        if x.get("datum"):
            try:
                d = (date.fromisoformat(x["datum"]) - idag).days
            except ValueError:
                continue
            if 0 <= d <= 21:
                lagg({**x, "dagar": d})
        elif x.get("vecka", "") >= (mandag - timedelta(days=7)).isoformat():
            lagg({**x, "dagar": None})
    for k in _kalender_info(data, idag):
        lagg(k)
    return sorted(ut, key=lambda x: (x["dagar"] is None, x["dagar"] or 0, x.get("tid") or ""))


# ---------- skolkalendern (prenumeration, t.ex. InfoMentor): lov, utvecklingsdagar, möten ----------
import re as _re

LEDIG_ORD = _re.compile(r"lov\b|lovdag|utvecklingsdag|studiedag|planeringsdag|skola och fritids stängt|skolan stängd|ledig dag|klämdag", _re.I)


def _ics_datum(namn_param: str, varde: str) -> tuple[date, str]:
    """(datum, "HH:MM" eller "") ur DTSTART/DTEND. Tider med Z görs om till lokal tid."""
    v = varde.strip()
    if "T" not in v:
        return date(int(v[:4]), int(v[4:6]), int(v[6:8])), ""
    t = datetime(int(v[:4]), int(v[4:6]), int(v[6:8]), int(v[9:11]), int(v[11:13]))
    if v.endswith("Z"):
        from datetime import timezone
        t = dt_util.as_local(t.replace(tzinfo=timezone.utc))
    return t.date(), f"{t.hour:02d}:{t.minute:02d}"


def ics_las(text: str) -> list[dict]:
    """Enkel tolkning av en iCal-fil: heldagar, flerdagar och händelser med tid."""
    rader = []
    for r in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if r[:1] in (" ", "\t") and rader:
            rader[-1] += r[1:]
        else:
            rader.append(r)
    ut, ev = [], None
    avesc = lambda s: s.replace("\\n", " ").replace("\\N", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\").strip()  # noqa: E731
    for r in rader:
        if r == "BEGIN:VEVENT":
            ev = {}
        elif r == "END:VEVENT" and ev is not None:
            if ev.get("DTSTART") and ev.get("SUMMARY"):
                try:
                    start, tid = _ics_datum(*ev["DTSTART"])
                    if ev.get("DTEND"):
                        slut, sluttid = _ics_datum(*ev["DTEND"])
                        if not sluttid and slut > start:
                            slut -= timedelta(days=1)  # heldagar: slutdatum är dagen efter
                    else:
                        slut, sluttid = start, ""
                    text = avesc(ev["SUMMARY"][1])
                    info = avesc(ev.get("DESCRIPTION", ("", ""))[1])
                    ut.append({"uid": avesc(ev.get("UID", ("", f"{start}{text}"))[1])[:120], "start": start.isoformat(), "slut": max(slut, start).isoformat(),
                               "tid": tid, "sluttid": sluttid, "text": text[:160], "info": info[:300] if info and info.lower() not in text.lower() else "",
                               "plats": avesc(ev.get("LOCATION", ("", ""))[1])[:80], "ledig": bool(LEDIG_ORD.search(text))})
                except (ValueError, IndexError):
                    pass
            ev = None
        elif ev is not None and ":" in r:
            nyckel, varde = r.split(":", 1)
            namn, _, param = nyckel.partition(";")
            ev[namn.upper()] = (param, varde)
    return sorted(ut, key=lambda x: (x["start"], x["tid"]))


def kalender_spara(data: dict, handelser: list[dict]) -> None:
    idag = dt_util.now().date()
    fran, till = (idag - timedelta(days=7)).isoformat(), (idag + timedelta(days=200)).isoformat()
    data["skolkalender"] = [x for x in handelser if x["slut"] >= fran and x["start"] <= till][:150]


def ledig(data: dict, dag: date) -> str | None:
    """Texten om dagen är ledig enligt skolkalendern (lov, utvecklingsdag …), annars None."""
    d = dag.isoformat()
    for x in data.get("skolkalender", []):
        if x.get("ledig") and x["start"] <= d <= x["slut"] and x.get("uid") not in data.get("kalender_dolda", []):
            return x["text"]
    return None


def _kalender_info(data: dict, idag: date) -> list[dict]:
    dolda = set(data.get("kalender_dolda", []))
    ut = []
    for x in data.get("skolkalender", []):
        if x.get("uid") in dolda:
            continue
        start, slut = date.fromisoformat(x["start"]), date.fromisoformat(x["slut"])
        if slut < idag or (start - idag).days > 21:
            continue
        text = x["text"].rstrip(".") + "."
        if slut > start:
            text += f" Till och med {VECKODAGAR[slut.weekday()]} {slut.day}/{slut.month}."
        if x.get("info"):
            text += f" {x['info'].rstrip('.')}."
        if x.get("plats"):
            text += f" Plats: {x['plats']}."
        d = max(start, idag)
        ut.append({"id": f"kal:{x['uid']}", "text": text, "datum": d.isoformat(), "tid": x.get("tid") if start >= idag else "",
                   "dagar": (d - idag).days, "kalender": True, "ny_start": start >= idag, "ledig": bool(x.get("ledig"))})
    return ut



def kal_handelse(start: str, slut: str, text: str, tid: str = "", info: str = "", plats: str = "", uid: str = "", sluttid: str = "") -> dict | None:
    """En händelse i samma form som ics_las ger, från andra källor (HA-kalender, AI)."""
    try:
        a = date.fromisoformat(str(start)[:10])
        b = date.fromisoformat(str(slut or start)[:10])
    except ValueError:
        return None
    text = str(text or "").strip()
    if not text:
        return None
    tid = str(tid or "")[:5] if _re.fullmatch(r"\d{1,2}:\d{2}", str(tid or "")[:5]) else ""
    return {"uid": (uid or f"{a.isoformat()}:{text}")[:120], "start": a.isoformat(), "slut": max(a, b).isoformat(), "tid": tid.zfill(5) if tid else "",
            "sluttid": str(sluttid or "")[:5], "text": text[:160], "info": str(info or "").strip()[:300], "plats": str(plats or "").strip()[:80],
            "ledig": bool(LEDIG_ORD.search(text))}


def kalender_samla(handelser: list[dict]) -> list[dict]:
    """Slå ihop händelser från flera källor. Samma dag och samma text visas en gång."""
    sett, ut = set(), []
    for x in sorted(handelser, key=lambda y: (y["start"], y.get("tid") or "")):
        k = (x["start"], _re.sub(r"\W+", "", x["text"].lower())[:40])
        if k in sett:
            continue
        sett.add(k)
        ut.append(x)
    return ut
