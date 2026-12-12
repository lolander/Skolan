"""Matematisk problemlösning i fyra steg: förstå – planera – lös – kontrollera (David 2026-12-12).

Problemen görs av mallar på servern (facit räknas här, aldrig av AI). Nivå 1–5 följer hur det går:
3 lösta i rad med högst ett tips → upp en nivå, 2 missade i rad → ner en nivå.
"""
from __future__ import annotations

import random

from homeassistant.util import dt as dt_util

from . import meriter, plugg

P_PROBLEM = 4        # tre lösta problem samma dag
LOSTA_FOR_P = 3

STRATEGIER = {
    "rita": ("✏️", "Rita en bild", "Rita det som händer. Ofta ser man lösningen när det står på papper."),
    "tabell": ("📊", "Gör en tabell", "Skriv upp talen i en tabell, rad för rad, så ser du hur det ändras."),
    "gissa": ("🎯", "Gissa och pröva", "Gissa ett svar, räkna och se om det stämmer. Justera och prova igen."),
    "monster": ("🔁", "Leta mönster", "Hur ändras talen varje gång? Fortsätt mönstret."),
    "baklanges": ("⏪", "Arbeta baklänges", "Börja i slutet och gör tvärtom, steg för steg."),
    "steg": ("🪜", "Dela upp i steg", "Lös en liten del i taget. Vad behöver du veta först?"),
}

NAMN = ["Alva", "Leo", "Maja", "Omar", "Elsa", "Noah", "Saga", "Ali", "Wilma", "Liam", "Ella", "Hugo"]


def _r(a: int, b: int) -> int:
    return random.randint(a, b)


def _p(niva: int) -> dict:
    """Ett slumpat problem på nivån. Returnerar text, facit, enhet, söks-alternativ, strategi, tips, lösning."""
    n1, n2 = random.sample(NAMN, 2)
    mallar = {
        1: ["handla", "jamfor", "monster1", "dela"],
        2: ["vaxel", "bussar", "tid", "baklanges"],
        3: ["ben", "kombination", "stangsel", "monster2"],
        4: ["brak", "rabatt", "alder", "fart"],
        5: ["ekvation", "procent2", "ben2", "handskak"],
    }[max(1, min(5, niva))]
    typ = random.choice(mallar)

    if typ == "handla":
        a, b = _r(12, 45), _r(5, 30)
        return dict(text=f"{n1} köper en bok för {a} kr och en penna för {b} kr. Hur mycket kostar det tillsammans?",
                    facit=a + b, enhet="kr", sok=["Vad allt kostar tillsammans", "Hur mycket boken kostar", "Hur mycket växel man får"],
                    strategi="steg", tips=["Vad ska du göra med de två priserna – lägga ihop eller ta bort?", f"Lägg ihop {a} och {b}.", f"{a} + {b} = ?"],
                    losning=[f"Boken kostar {a} kr och pennan {b} kr.", f"Tillsammans: {a} + {b} = {a + b} kr."], rimligt=f"Svaret måste vara mer än {max(a, b)} kr.")
    if typ == "jamfor":
        a, b = _r(30, 90), _r(10, 29)
        return dict(text=f"{n1} har {a} klistermärken. {n2} har {b}. Hur många fler har {n1}?",
                    facit=a - b, enhet="st", sok=[f"Hur många fler {n1} har", "Hur många de har tillsammans", f"Hur många {n2} har"],
                    strategi="rita", tips=["”Hur många fler” betyder skillnaden mellan talen.", "Ta det större talet minus det mindre.", f"{a} − {b} = ?"],
                    losning=[f"Skillnaden mellan {a} och {b}.", f"{a} − {b} = {a - b}."], rimligt=f"Svaret är mindre än {a}.")
    if typ == "monster1":
        start, steg = _r(1, 9), random.choice([2, 3, 4, 5, 10])
        tal = [start + steg * i for i in range(4)]
        return dict(text=f"{n1} bygger torn av klossar: {tal[0]}, {tal[1]}, {tal[2]}, {tal[3]} klossar … Hur många klossar har torn nummer 6?",
                    facit=start + steg * 5, enhet="klossar", sok=["Hur många klossar torn 6 har", "Hur många torn det finns", "Hur många klossar alla torn har"],
                    strategi="monster", tips=["Hur mycket ökar det varje gång?", f"Det ökar med {steg} varje gång. Fortsätt: torn 5, torn 6.", f"{tal[3]} + {steg} + {steg} = ?"],
                    losning=[f"Det ökar med {steg} varje gång.", f"Torn 5: {tal[3] + steg}, torn 6: {tal[3] + 2 * steg}."], rimligt="Svaret ska vara större än torn 4.")
    if typ == "dela":
        pers, var = random.choice([2, 3, 4, 5]), _r(3, 9)
        return dict(text=f"{n1} har {pers * var} kakor och vill dela lika mellan {pers} kompisar. Hur många kakor får var och en?",
                    facit=var, enhet="kakor", sok=["Hur många kakor var och en får", "Hur många kakor det finns", "Hur många kompisar det är"],
                    strategi="rita", tips=["Dela lika = division.", f"Rita {pers} tallrikar och dela ut kakorna en i taget.", f"{pers * var} / {pers} = ?"],
                    losning=[f"{pers * var} kakor delas på {pers}.", f"{pers * var} / {pers} = {var}."], rimligt="Var och en får färre än alla kakor.")
    if typ == "vaxel":
        a, b, c = _r(15, 49), _r(10, 39), random.choice([100, 200])
        return dict(text=f"{n1} köper en tröja för {a} kr och en mössa för {b} kr och betalar med en {c}-kronorssedel. Hur mycket får {n1} tillbaka?",
                    facit=c - a - b, enhet="kr", sok=["Hur mycket växel man får", "Vad sakerna kostar tillsammans", "Hur mycket sedeln är värd"],
                    strategi="steg", tips=["Två steg: först vad allt kostar, sedan växeln.", f"Allt kostar {a} + {b} = {a + b} kr.", f"{c} − {a + b} = ?"],
                    losning=[f"Allt kostar {a} + {b} = {a + b} kr.", f"Växel: {c} − {a + b} = {c - a - b} kr."], rimligt=f"Växeln måste vara mindre än {c} kr.")
    if typ == "bussar":
        plats, elever = random.choice([20, 25, 30, 40]), _r(41, 140)
        bussar = -(-elever // plats)
        return dict(text=f"{elever} elever ska åka på utflykt. Varje buss har plats för {plats} elever. Hur många bussar behövs?",
                    facit=bussar, enhet="bussar", sok=["Hur många bussar som behövs", "Hur många elever det är", "Hur många platser en buss har"],
                    strategi="rita", tips=[f"Hur många bussar blir fulla med {plats} elever i varje?", f"{elever} / {plats} blir inte jämnt. Vad gör man med eleverna som blir över?",
                                           "Alla måste få plats – då behövs en buss till för resten."],
                    losning=[f"{elever} / {plats} = {elever // plats} fulla bussar, och {elever % plats} elever blir över." if elever % plats else f"{elever} / {plats} = {bussar}.",
                             f"Alla måste med, så det behövs {bussar} bussar."], rimligt="Man kan inte ha en halv buss – svaret är ett heltal.")
    if typ == "tid":
        h, m, dur = _r(8, 15), random.choice([0, 15, 30, 45]), random.choice([45, 50, 75, 90, 105, 120])
        slut = h * 60 + m + dur
        return dict(text=f"Filmen börjar {h}:{m:02d} och är {dur} minuter lång. Vilken tid slutar den? (skriv t.ex. 14:30)",
                    facit=f"{slut // 60}:{slut % 60:02d}", enhet="", sok=["När filmen slutar", "Hur lång filmen är", "När filmen börjar"],
                    strategi="steg", tips=["Gör om minuterna till timmar och minuter.", f"{dur} minuter = {dur // 60} h {dur % 60} min.", f"Lägg till {dur // 60} timmar och {dur % 60} minuter på {h}:{m:02d}."],
                    losning=[f"{dur} min = {dur // 60} h {dur % 60} min.", f"{h}:{m:02d} + {dur // 60} h {dur % 60} min = {slut // 60}:{slut % 60:02d}."], rimligt="Filmen slutar senare än den börjar.")
    if typ == "baklanges":
        x, a, b = _r(3, 15), _r(2, 5), _r(2, 20)
        return dict(text=f"{n1} tänker på ett tal. Hen tar talet gånger {a} och lägger sedan till {b}. Då blir det {x * a + b}. Vilket tal tänkte {n1} på?",
                    facit=x, enhet="", sok=["Talet som " + n1 + " tänkte på", "Vad det blev till slut", "Hur mycket som lades till"],
                    strategi="baklanges", tips=["Börja med slutet och gör tvärtom.", f"Tvärtom mot att lägga till {b} är att ta bort {b}: {x * a + b} − {b} = {x * a}.", f"Tvärtom mot gånger {a} är delat med {a}: {x * a} / {a} = ?"],
                    losning=[f"Baklänges: {x * a + b} − {b} = {x * a}.", f"{x * a} / {a} = {x}.", f"Kontroll: {x} · {a} + {b} = {x * a + b} ✓"], rimligt="Prova: gör som i texten med ditt svar – blir det rätt?")
    if typ in ("ben", "ben2"):
        if typ == "ben":
            h, k = _r(2, 8), _r(2, 8)
            d1, d2, d2en, ben1, ben2 = "höns", "kaniner", "kanin", 2, 4
        else:
            h, k = _r(5, 15), _r(4, 12)
            d1, d2, d2en, ben1, ben2 = "fåglar", "spindlar", "spindel", 2, 8
        ben = h * ben1 + k * ben2
        return dict(text=f"I ett hus finns {d1} ({ben1} ben) och {d2} ({ben2} ben). Tillsammans är de {h + k} djur och har {ben} ben. Hur många {d2} finns det?",
                    facit=k, enhet="st", sok=[f"Hur många {d2} det finns", "Hur många djur det finns", "Hur många ben det finns"],
                    strategi="gissa", tips=["Gissa hur många av varje, räkna benen och justera.", f"Om alla {h + k} vore {d1} blir det {(h + k) * ben1} ben. Hur många ben saknas?",
                                            f"Varje {d2en} har {ben2 - ben1} ben mer än en av de andra. {ben - (h + k) * ben1} / {ben2 - ben1} = ?"],
                    losning=[f"Om alla vore {d1}: {(h + k) * ben1} ben.", f"Det saknas {ben} − {(h + k) * ben1} = {k * (ben2 - ben1)} ben.",
                             f"Varje {d2en} ger {ben2 - ben1} ben extra: {k * (ben2 - ben1)} / {ben2 - ben1} = {k}."], rimligt=f"Kontroll: {h} · {ben1} + {k} · {ben2} = {ben} ben.")
    if typ == "kombination":
        t, b = _r(2, 5), _r(2, 4)
        return dict(text=f"{n1} har {t} tröjor och {b} par byxor. Hur många olika sätt kan hen klä sig på (en tröja och ett par byxor)?",
                    facit=t * b, enhet="sätt", sok=["Hur många olika klädval det finns", "Hur många tröjor det finns", "Hur många plagg det är"],
                    strategi="tabell", tips=["Gör en tabell: tröjor på raderna, byxor i kolumnerna.", f"Varje tröja kan ha {b} olika byxor.", f"{t} · {b} = ?"],
                    losning=[f"Varje tröja passar med {b} byxor.", f"{t} tröjor · {b} byxor = {t * b} sätt."], rimligt="Fler än antalet tröjor, men inte jättemånga.")
    if typ == "stangsel":
        lang, bred = _r(5, 20), _r(3, 12)
        return dict(text=f"En rektangulär hage är {lang} m lång och {bred} m bred. Hur många meter staket behövs runt hela hagen?",
                    facit=2 * lang + 2 * bred, enhet="m", sok=["Hur långt staketet runt blir", "Hur stor hagen är (area)", "Hur lång en sida är"],
                    strategi="rita", tips=["Rita hagen och skriv måtten på alla fyra sidor.", "Runt om = omkrets. Två långa och två korta sidor.", f"{lang} + {lang} + {bred} + {bred} = ?"],
                    losning=[f"Två sidor är {lang} m och två är {bred} m.", f"{lang} + {lang} + {bred} + {bred} = {2 * lang + 2 * bred} m."], rimligt="Staket runt = omkrets, inte area.")
    if typ == "monster2":
        a = _r(1, 3)
        if random.random() < 0.5:
            tal, nasta = [a * i * i for i in range(1, 5)], a * 25
        else:
            tal, nasta = [a, a + 1, a + 3, a + 6], a + 10
        diff = [tal[i + 1] - tal[i] for i in range(3)]
        return dict(text=f"Talföljd: {tal[0]}, {tal[1]}, {tal[2]}, {tal[3]}, … Vilket är nästa tal?",
                    facit=nasta, enhet="", sok=["Nästa tal i följden", "Det första talet", "Hur många tal det finns"],
                    strategi="monster", tips=["Skriv skillnaden mellan talen under följden.", f"Skillnaderna är {diff[0]}, {diff[1]}, {diff[2]} … Hur ändras de?",
                                              f"Nästa skillnad blir {nasta - tal[3]}."],
                    losning=[f"Skillnaderna: {diff[0]}, {diff[1]}, {diff[2]}.", f"Nästa skillnad: {nasta - tal[3]}, så {tal[3]} + {nasta - tal[3]} = {nasta}."], rimligt="Följden växer – nästa tal är större.")
    if typ == "brak":
        hel, namn_, del_ = random.choice([(24, "tredjedel", 3), (30, "femtedel", 5), (36, "fjärdedel", 4), (40, "åttondel", 8), (60, "sjättedel", 6)])
        n = random.choice([1, 2, 3]) if del_ > 3 else 2
        ord_ = {1: "en", 2: "två", 3: "tre"}[n]
        return dict(text=f"En klass har {hel} elever. {ord_.capitalize()} {namn_}{'ar' if n > 1 else ''} av eleverna går till fots. Hur många går till fots?",
                    facit=hel // del_ * n, enhet="elever", sok=["Hur många som går till fots", "Hur många elever klassen har", "Hur många som inte går"],
                    strategi="rita", tips=[f"Dela klassen i {del_} lika stora grupper.", f"En {namn_} är {hel} / {del_} = {hel // del_}.", f"Du ska ha {n} sådana: {hel // del_} · {n} = ?"],
                    losning=[f"En {namn_} av {hel} = {hel // del_}.", f"{n} · {hel // del_} = {hel // del_ * n} elever."], rimligt="Det ska vara färre än hela klassen.")
    if typ == "rabatt":
        pris, p = _r(4, 30) * 50, random.choice([10, 20, 25, 30, 50])
        return dict(text=f"En jacka kostar {pris} kr. Den säljs med {p} % rabatt. Vad kostar jackan nu?",
                    facit=pris * (100 - p) // 100, enhet="kr", sok=["Vad jackan kostar efter rabatten", "Hur mycket rabatten är", "Vad jackan kostade förut"],
                    strategi="steg", tips=["Två steg: räkna ut rabatten i kronor, dra sedan bort den.", f"{p} % av {pris} = {pris * p // 100} kr.", f"{pris} − {pris * p // 100} = ?"],
                    losning=[f"Rabatt: {p} % av {pris} = {pris * p // 100} kr.", f"Nytt pris: {pris} − {pris * p // 100} = {pris * (100 - p) // 100} kr.",
                             f"(Snabbt: {100 - p} % av {pris} = {pris * (100 - p) // 100}.)"], rimligt=f"Billigare än {pris} kr men inte gratis.")
    if typ == "alder":
        barn_, ggr, ar = _r(4, 12), random.choice([2, 3, 4]), random.choice([2, 3, 5, 10])
        return dict(text=f"{n1}s pappa är {ggr} gånger så gammal som {n1}. {n1} är {barn_} år. Hur gammal är pappan om {ar} år?",
                    facit=barn_ * ggr + ar, enhet="år", sok=[f"Pappans ålder om {ar} år", "Pappans ålder nu", f"{n1}s ålder"],
                    strategi="steg", tips=["Ta reda på pappans ålder nu först.", f"Pappan är {ggr} · {barn_} = {barn_ * ggr} år nu.", f"Om {ar} år: {barn_ * ggr} + {ar} = ?"],
                    losning=[f"Nu: {ggr} · {barn_} = {barn_ * ggr} år.", f"Om {ar} år: {barn_ * ggr + ar} år."], rimligt="Pappan ska vara äldre än barnet.")
    if typ == "fart":
        v, t = random.choice([4, 5, 12, 15, 18, 20]), random.choice([2, 3, 4])
        return dict(text=f"{n1} cyklar med farten {v} km/h. Hur lång tid tar det att cykla {v * t} km?",
                    facit=t, enhet="h", sok=["Hur lång tid det tar", "Hur långt det är", "Hur fort hen cyklar"],
                    strategi="tabell", tips=[f"På 1 timme cyklar hen {v} km.", "Gör en tabell: 1 h, 2 h, 3 h … och hur långt det blir.", f"{v * t} / {v} = ?"],
                    losning=[f"Varje timme: {v} km.", f"{v * t} / {v} = {t} timmar."], rimligt="Längre sträcka tar längre tid.")
    if typ == "ekvation":
        x, a, b = _r(5, 30), _r(2, 6), _r(10, 90)
        return dict(text=f"{a} lika dyra biobiljetter och en popcorn för {b} kr kostar tillsammans {a * x + b} kr. Vad kostar en biobiljett?",
                    facit=x, enhet="kr", sok=["Vad en biobiljett kostar", "Vad allt kostar", "Vad popcornen kostar"],
                    strategi="baklanges", tips=["Kalla biljettpriset x och skriv en ekvation.", f"{a}x + {b} = {a * x + b}. Ta bort {b} på båda sidor.", f"{a}x = {a * x}. Dela med {a}."],
                    losning=[f"{a}x + {b} = {a * x + b}", f"{a}x = {a * x + b} − {b} = {a * x}", f"x = {a * x} / {a} = {x} kr."], rimligt=f"Kontroll: {a} · {x} + {b} = {a * x + b} ✓")
    if typ == "procent2":
        gam, p = _r(4, 20) * 100, random.choice([10, 20, 25, 50])
        ny = gam * (100 + p) // 100
        return dict(text=f"Priset på en cykel höjs från {gam} kr till {ny} kr. Med hur många procent höjdes priset?",
                    facit=p, enhet="%", sok=["Hur många procent priset höjdes", "Hur många kronor priset höjdes", "Vad cykeln kostar nu"],
                    strategi="steg", tips=["Hur många kronor höjdes priset?", f"Höjningen är {ny - gam} kr. Jämför med det GAMLA priset.", f"{ny - gam} / {gam} = ? Gör om till procent."],
                    losning=[f"Höjning: {ny} − {gam} = {ny - gam} kr.", f"{ny - gam} / {gam} = {p / 100} = {p} %."], rimligt="Jämför alltid med det gamla priset.")
    # handskak
    n = _r(4, 10)
    return dict(text=f"{n} kompisar träffas och alla skakar hand med alla andra en gång. Hur många handskakningar blir det?",
                facit=n * (n - 1) // 2, enhet="st", sok=["Hur många handskakningar det blir", "Hur många kompisar det är", "Hur många händer varje person skakar"],
                strategi="monster", tips=["Prova med färre personer: 2, 3, 4 … och leta mönster.", f"Den första skakar hand med {n - 1}, nästa med {n - 2} nya, och så vidare.",
                                          f"{' + '.join(str(i) for i in range(n - 1, 0, -1))} = ?"],
                losning=[f"Person 1: {n - 1} nya, person 2: {n - 2} nya, … sista: 0.", f"{' + '.join(str(i) for i in range(n - 1, 0, -1))} = {n * (n - 1) // 2}."],
                rimligt=f"Färre än {n} · {n}, eftersom man inte skakar hand två gånger.")


# ---------------------------------------------------------------- state och ops

def _st(data: dict, alder: int | None = None) -> dict:
    p = data.setdefault("problem", {})
    if "niva" not in p:
        p["niva"] = 1 if (alder or 9) <= 8 else 2 if alder <= 10 else 3 if alder <= 12 else 4
    p.setdefault("i_rad", 0)
    p.setdefault("miss_rad", 0)
    p.setdefault("historik", [])
    return p


def status(data: dict, alder: int | None) -> dict:
    p = _st(data, alder)
    idag = dt_util.now().date().isoformat()
    return {"niva": p["niva"], "idag": sum(1 for h in p["historik"] if h["tid"][:10] == idag and h["ok"]), "mal": LOSTA_FOR_P,
            "strategier": {k: {"ikon": v[0], "namn": v[1], "text": v[2]} for k, v in STRATEGIER.items()}, "losta": sum(1 for h in p["historik"] if h["ok"])}


def nytt(data: dict, alder: int | None) -> dict:
    p = _st(data, alder)
    q = _p(p["niva"])
    sok = list(q["sok"])
    ratt_sok = sok[0]
    random.shuffle(sok)
    p["aktuell"] = {**q, "ratt_sok": ratt_sok, "tips_visade": 0, "forsok": 0, "skapad": dt_util.now().isoformat(timespec="minutes")}
    return {"text": q["text"], "enhet": q["enhet"], "sok": sok, "niva": p["niva"], "forslag": q["strategi"], "antal_tips": len(q["tips"])}


def kolla_sok(data: dict, val: str) -> dict:
    a = (data.get("problem") or {}).get("aktuell") or {}
    return {"ok": val == a.get("ratt_sok"), "ratt": a.get("ratt_sok")}


def tips(data: dict, n: int) -> dict:
    a = (data.get("problem") or {}).get("aktuell") or {}
    t = a.get("tips") or []
    n = max(0, min(len(t) - 1, int(n)))
    a["tips_visade"] = max(a.get("tips_visade", 0), n + 1)
    return {"tips": t[: n + 1], "strategi_tips": STRATEGIER.get(a.get("strategi"), ("", "", ""))[2]}


def svara(data: dict, svar: str, strategi: str = "", belona: bool = True) -> dict:
    p = _st(data)
    a = p.get("aktuell")
    if not a:
        raise ValueError("Inget problem igång.")
    facit = a["facit"]
    s = str(svar or "").strip().replace(" ", "")
    if isinstance(facit, str):  # klockslag
        s2 = s.replace(".", ":").lstrip("0") or "0"
        ok = s2 == facit or s2 == facit.lstrip("0")
    else:
        try:
            ok = abs(float(s.replace(",", ".").replace("−", "-")) - float(facit)) < 1e-6
        except ValueError:
            ok = False
    a["forsok"] += 1
    if not ok and a["forsok"] < 3:
        return {"ok": False, "forsok": a["forsok"], "klar": False, "rimligt": a.get("rimligt")}
    # klart: rätt, eller tre försök
    res = {"ok": ok, "klar": True, "facit": f"{facit} {a['enhet']}".strip(), "losning": a["losning"], "rimligt": a.get("rimligt"), "p": 0, "ny_niva": None,
           "strategi": strategi, "forslag": a.get("strategi")}
    if not belona:  # förälder som provar: inget sparas på barnet
        p.pop("aktuell", None)
        return res
    bra = ok and a["tips_visade"] <= 1 and a["forsok"] <= 2
    if ok:
        p["miss_rad"] = 0
        p["i_rad"] = p["i_rad"] + 1 if bra else 0
        if p["i_rad"] >= 3 and p["niva"] < 5:
            p["niva"] += 1
            p["i_rad"] = 0
            res["ny_niva"] = p["niva"]
    else:
        p["i_rad"] = 0
        p["miss_rad"] += 1
        if p["miss_rad"] >= 2 and p["niva"] > 1:
            p["niva"] -= 1
            p["miss_rad"] = 0
            res["ny_niva"] = p["niva"]
    idag = dt_util.now().date().isoformat()
    p["historik"] = (p["historik"] + [{"tid": dt_util.now().isoformat(timespec="minutes"), "niva": a.get("niva_vid", p["niva"]), "ok": ok,
                                         "tips": a["tips_visade"], "forsok": a["forsok"], "strategi": strategi}])[-100:]
    p.pop("aktuell", None)
    losta_idag = sum(1 for h in p["historik"] if h["tid"][:10] == idag and h["ok"])
    res["losta_idag"] = losta_idag
    if ok and losta_idag >= LOSTA_FOR_P:
        if meriter.ge(data, P_PROBLEM, f"🧩 Löste {losta_idag} problem idag", f"problem:{idag}", "🧩"):
            res["p"] = P_PROBLEM
        res["studier"] = plugg.rum_aktiv(data, idag)
        res["laxa_forst"] = not res["studier"]
    return res


def ai_prompt(alder: int | None, text: str, fraga: str) -> str:
    return (f"Du är en tålmodig mattelärare för ett barn som är {alder or 11} år och övar problemlösning. Problemet: \"{text[:600]}\". "
            "Hjälp barnet att FÖRSTÅ och välja en strategi (rita, tabell, gissa och pröva, mönster, baklänges, dela upp i steg). "
            "Säg INTE svaret och räkna inte ut det sista steget. Förklara vad problemet frågar efter, vilka uppgifter som är viktiga, "
            "och ge en första ledtråd. Max 120 ord, enkel svenska, korta meningar (barnet kan ha dyslexi). "
            + (f'Barnets fråga: "{fraga[:300]}". ' if fraga.strip() else "")
            + 'Svara som JSON: {"forklaring": "texten med \\n mellan stegen"}')
