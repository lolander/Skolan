"""Ämnesrummen: Språkrummet, NO-rummet och SO-rummet (David 2026-12-12).

Barnets egna ämnen sorteras in i rätt rum efter namnet. Saknar barnet ämnen i ett rum visas skolans vanliga ämnen.
I varje rum kan barnet välja ett område och få en kort lektion av AI:n (text + frågor, eller ord i ett språk) på sin nivå.
Läxan först: övning räknas som dagens plugg bara när ingen läxa finns kvar (plugg.rum_aktiv).
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from homeassistant.util import dt as dt_util

from . import meriter, plugg

P_RUM = 3          # en gång per dag och rum, när man klarar en lektion
P_FORKLARA = 2     # lär ut till husdjuret: en gång per dag och rum
KORT_INTERVALL = [1, 3, 7, 14]  # dagar till nästa repetition; efter sista = befäst
KORT_MAX = 400
XP = {"lektion": 10, "perfekt": 5, "kort": 2, "forklara": 8, "uttal": 1}
UTTAL_XP_DAG = 10
NIVA_XP = [0, 30, 80, 150, 250, 400, 600]  # nivå 1–7
MARKEN = ["", "Nybörjare", "Upptäckare", "Kunnig", "Expert", "Mästare", "Professor", "Legend"]
# Saker till husdjurets rum som bara går att få i ämnesrummen (nivå → sak)
SAKER = {
    "sprak": {2: {"id": "r_ar_flaggor", "plats": "tavla", "ikon": "🎌", "namn": "Flaggväggen"},
              4: {"id": "r_ar_jordglob", "plats": "leksak", "ikon": "🌍", "namn": "Jordgloben"},
              6: {"id": "r_ar_lykta", "plats": "lampa", "ikon": "🏮", "namn": "Lyktan från fjärran"}},
    "no": {2: {"id": "r_ar_mikroskop", "plats": "leksak", "ikon": "🔬", "namn": "Mikroskopet"},
           4: {"id": "r_ar_teleskop", "plats": "fonster", "ikon": "🔭", "namn": "Teleskopet i fönstret"},
           6: {"id": "r_ar_dna", "plats": "lampa", "ikon": "🧬", "namn": "DNA-lampan"}},
    "so": {2: {"id": "r_ar_karta", "plats": "tavla", "ikon": "🗺️", "namn": "Den gamla kartan"},
           4: {"id": "r_ar_skold", "plats": "leksak", "ikon": "🛡️", "namn": "Riddarskölden"},
           6: {"id": "r_ar_marmor", "plats": "golv", "ikon": "🏛️", "namn": "Marmorgolvet", "farg": "linear-gradient(135deg,#eceff1,#cfd8dc 50%,#eceff1)"}},
}
ALLA_SAKER = [{**x, "typ": "rum", "pris": 0, "steg": 0, "rum_niva": n, "rum": rid} for rid, v in SAKER.items() for n, x in v.items()]
AI_PER_DAG = 200   # bara ett skydd mot loopar, inte en gräns för barnet

RUM = {
    "sprak": {"ikon": "🌍", "namn": "Språkrummet", "text": "Ord och fraser i språken du läser, med uppläsning",
              "nyckel": ["engelsk", "spansk", "tysk", "fransk", "modern", "språk", "sprak", "italiensk", "kinesisk", "finsk", "arabisk", "teckenspråk"],
              "standard": ["Engelska"]},
    "no": {"ikon": "🔬", "namn": "NO-rummet", "text": "Biologi, fysik, kemi och teknik",
           "nyckel": ["fysik", "kemi", "biologi", "teknik", "naturorient", "no", "natur"],
           "standard": ["Biologi", "Fysik", "Kemi", "Teknik"]},
    "so": {"ikon": "🏛️", "namn": "SO-rummet", "text": "Historia, geografi, religion och samhällskunskap",
           "nyckel": ["historia", "geografi", "religion", "samhäll", "samhall", "so", "samhällsorient"],
           "standard": ["Historia", "Geografi", "Religion", "Samhällskunskap"]},
}

OMRADEN = {
    "fysik": ["Krafter och rörelse", "Elektricitet och magnetism", "Ljus", "Ljud", "Energi", "Rymden", "Väder"],
    "kemi": ["Atomer och molekyler", "Vatten", "Luft", "Syror och baser", "Förbränning", "Kemiska reaktioner", "Kemi i vardagen"],
    "biologi": ["Människokroppen", "Celler", "Ekosystem", "Djur i Sverige", "Växter och fotosyntes", "Evolution", "Hälsa"],
    "teknik": ["Hållfasta konstruktioner", "Mekanismer", "Elektriska kretsar", "Programmering", "Uppfinningar"],
    "historia": ["Stenåldern", "Vikingatiden", "Medeltiden", "Stormaktstiden", "Industriella revolutionen", "Första världskriget", "Andra världskriget", "Kalla kriget"],
    "geografi": ["Sveriges landskap", "Världsdelar", "Klimat och väder", "Kartor", "Befolkning och städer", "Hållbar utveckling"],
    "religion": ["Kristendomen", "Islam", "Judendomen", "Hinduismen", "Buddhismen", "Etik och moral"],
    "samhall": ["Demokrati", "Riksdag och regering", "Lag och rätt", "Privatekonomi", "Media och källkritik", "Mänskliga rättigheter"],
    "sprak": ["Hälsningar och fraser", "Familj", "Mat och dryck", "Skolan", "Fritid och sport", "Kläder", "Siffror och tid", "Resor", "Djur", "Känslor"],
}
SPRAK_KOD = {"engelsk": ("Engelska", "en-GB"), "spansk": ("Spanska", "es-ES"), "tysk": ("Tyska", "de-DE"), "fransk": ("Franska", "fr-FR"),
             "italiensk": ("Italienska", "it-IT"), "finsk": ("Finska", "fi-FI"), "kinesisk": ("Kinesiska", "zh-CN"), "arabisk": ("Arabiska", "ar-SA")}


def _norm(s: str) -> str:
    return str(s or "").strip().lower()


def klassa(namn: str) -> str | None:
    n = _norm(namn)
    for rid, r in RUM.items():
        for k in r["nyckel"]:
            if (len(k) <= 2 and n == k) or (len(k) > 2 and k in n):
                return rid
    return None


def _omraden(namn: str, rid: str) -> list[str]:
    n = _norm(namn)
    if rid == "sprak":
        return OMRADEN["sprak"]
    for k in ("fysik", "kemi", "biologi", "teknik", "historia", "geografi", "religion"):
        if k in n:
            return OMRADEN[k]
    if "samh" in n:
        return OMRADEN["samhall"]
    if rid == "no":
        return OMRADEN["biologi"][:3] + OMRADEN["fysik"][:3] + OMRADEN["kemi"][:2] + OMRADEN["teknik"][:2]
    return OMRADEN["historia"][1:4] + OMRADEN["geografi"][:3] + OMRADEN["samhall"][:3] + OMRADEN["religion"][-1:]


def sprak_for(namn: str) -> tuple[str, str]:
    """(språk, talkod) för ett språkämne. "Moderna språk" utan språknamn gissas från barnets andra ämnen av anroparen."""
    n = _norm(namn)
    for k, v in SPRAK_KOD.items():
        if k in n:
            return v
    return ("Engelska", "en-GB")


def _amnen(data: dict, rid: str) -> list[dict]:
    egna = [a for a in data.get("amnen", []) if klassa(a.get("namn")) == rid]
    ut = []
    sprak_namn = [sprak_for(a["namn"])[0] for a in egna if any(k in _norm(a["namn"]) for k in SPRAK_KOD)]
    for a in egna:
        namn = a["namn"]
        if rid == "sprak" and not any(k in _norm(namn) for k in SPRAK_KOD):
            if not sprak_namn or set(sprak_namn) <= {"Engelska"}:
                continue  # "Moderna språk" utan språk: hoppa över om vi inte vet vilket
            namn = next(s for s in sprak_namn if s != "Engelska")
            if any(x["namn"] == namn for x in ut):
                continue
        ut.append({"id": a["id"], "namn": namn, "glosor": len(a.get("glosor") or []), "bocker": len(a.get("bocker") or []),
                   "omraden": _omraden(namn, rid), "sprak": sprak_for(namn)[1] if rid == "sprak" else None})
    if not ut:
        ut = [{"id": None, "namn": n, "glosor": 0, "bocker": 0, "omraden": _omraden(n, rid), "sprak": sprak_for(n)[1] if rid == "sprak" else None}
              for n in RUM[rid]["standard"]]
    return ut


def _st(data: dict) -> dict:
    return data.setdefault("amnesrum", {})


def niva(xp: int) -> dict:
    n = sum(1 for g in NIVA_XP if xp >= g)
    nasta = NIVA_XP[n] if n < len(NIVA_XP) else None
    return {"niva": n, "xp": xp, "fran": NIVA_XP[n - 1], "nasta": nasta, "marke": MARKEN[n]}


def _prov(data: dict, rid: str) -> list[dict]:
    """Kommande prov (inom 14 dagar) i rummets ämnen."""
    idag = dt_util.now().date()
    mina = {a["id"] for a in data.get("amnen", []) if klassa(a.get("namn")) == rid}
    ut = []
    for u in data.get("uppdrag", []):
        if u.get("typ") != "prov" or u.get("klart"):
            continue
        try:
            dagar = (date.fromisoformat(u.get("datum") or "") - idag).days
        except ValueError:
            continue
        if 0 <= dagar <= 14 and (u.get("amne") in mina or klassa(u.get("amne_namn")) == rid):
            ut.append({"id": u["id"], "namn": u.get("namn") or "Prov", "amne": u.get("amne_namn") or "", "amne_id": u.get("amne"),
                       "omrade": " – ".join(x for x in (u.get("namn"), u.get("kapitel")) if x)[:60], "dagar": dagar, "datum": u["datum"]})
    return sorted(ut, key=lambda x: x["dagar"])


def _kort_idag(s: dict, rid: str) -> list[dict]:
    idag = dt_util.now().date().isoformat()
    return [k for k in s.get("kort", []) if k["rum"] == rid and not k.get("klar") and k["nasta"] <= idag]


def status(data: dict) -> dict:
    s = _st(data)
    idag = dt_util.now().date().isoformat()
    ut = {}
    for rid, r in RUM.items():
        mina = [k for k in s.get("kort", []) if k["rum"] == rid]
        ut[rid] = {**{k: r[k] for k in ("ikon", "namn", "text")}, "amnen": _amnen(data, rid), "klar_idag": (s.get("klart") or {}).get(rid) == idag,
                   "niva": niva((s.get("xp") or {}).get(rid, 0)), "prov": _prov(data, rid),
                   "saker": [{**x, "har": x["id"] in ((meriter._m(data).get("djur") or {}).get("agt") or [])} for x in ALLA_SAKER if x["rum"] == rid],
                   "kort_idag": [{k2: k[k2] for k2 in ("id", "amne", "fram", "bak", "sprak")} for k in _kort_idag(s, rid)][:15],
                   "kort_antal": len([k for k in mina if not k.get("klar")]), "kort_befasta": len([k for k in mina if k.get("klar")]),
                   "begrepp": [{k2: k[k2] for k2 in ("id", "amne", "fram", "bak")} for k in mina if not k.get("sprak")][-30:],
                   "forklarat_idag": (s.get("forklarat") or {}).get(rid) == idag}
    ut["_aktuell"] = publik(data)
    return ut


def _ge_xp(data: dict, rid: str, n: int) -> dict:
    """XP i rummet. Ny nivå kan ge en sak till husdjurets rum."""
    s = _st(data)
    xp = s.setdefault("xp", {})
    fore = niva(xp.get(rid, 0))["niva"]
    xp[rid] = xp.get(rid, 0) + n
    efter = niva(xp[rid])
    res = {"xp": n, "niva": efter, "ny_niva": efter["niva"] if efter["niva"] > fore else None, "ny_sak": None}
    for nv in range(fore + 1, efter["niva"] + 1):
        sak = SAKER[rid].get(nv)
        if sak and meriter.ge_sak(data, sak["id"]):
            res["ny_sak"] = sak
    return res


def _kort_ny(s: dict, rid: str, amne: str, fram: str, bak: str, sprak: str | None) -> None:
    fram, bak = fram.strip()[:80], bak.strip()[:200]
    if not fram or not bak:
        return
    lista = s.setdefault("kort", [])
    if any(k["fram"].lower() == fram.lower() and k["amne"] == amne for k in lista):
        return
    lista.append({"id": uuid.uuid4().hex[:10], "rum": rid, "amne": amne, "fram": fram, "bak": bak, "sprak": sprak, "steg": 0,
                  "nasta": (dt_util.now().date() + timedelta(days=1)).isoformat(), "klar": None})
    if len(lista) > KORT_MAX:
        aktiva = [k for k in lista if not k.get("klar")]
        s["kort"] = aktiva[-KORT_MAX:]


def kort_svar(data: dict, kid: str, kunde: bool, belona: bool = True) -> dict:
    s = _st(data)
    k = next((x for x in s.get("kort", []) if x["id"] == kid), None)
    if not k:
        raise ValueError("Kortet finns inte.")
    if not belona:
        return {"ok": True}
    idag = dt_util.now().date()
    if kunde:
        k["steg"] += 1
        if k["steg"] >= len(KORT_INTERVALL):
            k["klar"] = idag.isoformat()
        else:
            k["nasta"] = (idag + timedelta(days=KORT_INTERVALL[k["steg"]])).isoformat()
    else:
        k["steg"], k["nasta"] = 0, (idag + timedelta(days=1)).isoformat()
        aid = next((a["id"] for a in data.get("amnen", []) if a.get("namn") == k["amne"]), None)
        if aid and not k.get("sprak"):  # missade begrepp hamnar också bland svaga punkter
            plugg.svag_ny(data, aid, None, f"Vad betyder {k['fram']}?", k["bak"], "amnesrum")
    res = _ge_xp(data, k["rum"], XP["kort"]) if kunde else {"xp": 0}
    r = s.setdefault("kort_dag", {})
    if r.get("dag") != idag.isoformat():
        r.clear()
        r.update({"dag": idag.isoformat(), "n": 0})
    r["n"] += 1
    if r["n"] == 5:  # fem repeterade kort = plugg (om läxan är gjord)
        res["studier"] = plugg.rum_aktiv(data, idag.isoformat())
    res.update({"befast": bool(k.get("klar")), "kvar": len(_kort_idag(s, k["rum"]))})
    return res


def forklara_prompt(alder: int | None, djurnamn: str, fram: str, bak: str, text: str) -> str:
    return (f"Ett barn som är {alder or 11} år lär ut ett begrepp till sitt husdjur {djurnamn} i ett pluggspel. "
            f"Begreppet: \"{fram}\". Rätt betydelse: \"{bak}\". Barnets förklaring: \"{text[:800]}\". "
            "Bedöm snällt om förklaringen visar att barnet förstått (egna ord räcker, stavfel och talspråk gör inget; "
            "det får gärna vara ett exempel). ok=false om förklaringen är fel, för kort eller bara upprepar ordet. "
            f"Svara också som husdjuret {djurnamn} med en kort, glad mening (1–2 meningar) där det säger vad det lärde sig, "
            "eller frågar om det som saknas. "
            'Svara ENDAST med JSON: {"ok": true/false, "bra": "en sak som var bra, till barnet", "tips": "vad som saknas eller kan bli bättre", "husdjur": "..."}')


def forklara_res(data: dict, rid: str, fram: str, bed: dict, belona: bool = True) -> dict:
    ok = bool(bed.get("ok"))
    res = {"ok": ok, "bra": str(bed.get("bra") or "")[:300], "tips": str(bed.get("tips") or "")[:300], "husdjur": str(bed.get("husdjur") or "")[:300], "p": 0}
    if not ok or not belona:
        return res
    s = _st(data)
    idag = dt_util.now().date().isoformat()
    res.update(_ge_xp(data, rid, XP["forklara"]))
    if (s.setdefault("forklarat", {})).get(rid) != idag:
        s["forklarat"][rid] = idag
        if meriter.ge(data, P_FORKLARA, f"🐾 Lärde ut {fram[:30]} till husdjuret", f"forklara:{rid}:{idag}", "🐾"):
            res["p"] = P_FORKLARA
    res["studier"] = plugg.rum_aktiv(data, idag)
    return res


def uttal(data: dict, rid: str, ratt: bool, belona: bool = True) -> dict:
    s = _st(data)
    idag = dt_util.now().date().isoformat()
    r = s.setdefault("uttal_dag", {})
    if r.get("dag") != idag:
        r.clear()
        r.update({"dag": idag, "n": 0})
    if not ratt or not belona or r["n"] >= UTTAL_XP_DAG:
        return {"xp": 0}
    r["n"] += 1
    return _ge_xp(data, rid, XP["uttal"])


def ai_rakna(data: dict) -> bool:
    s = _st(data)
    idag = dt_util.now().date().isoformat()
    if s.get("ai_dag") != idag:
        s["ai_dag"], s["ai_n"] = idag, 0
    if s["ai_n"] >= AI_PER_DAG:
        return False
    s["ai_n"] += 1
    return True


def prompt(alder: int | None, rid: str, amne: str, omrade: str, intressen: str = "", prov_dagar: int | None = None) -> str:
    a = alder or 11
    niva = f"ett barn som är {a} år (svensk skola, årskurs {max(1, min(9, a - 6))})"
    if prov_dagar is not None:
        niva += (f". Barnet har PROV om {prov_dagar} dagar på det här området: täck det viktigaste som brukar komma på prov, "
                 + ("och gör frågorna på provnivå" if prov_dagar <= 2 else "och gör frågorna lite svårare än vanligt"))
    if rid == "sprak":
        sprak = sprak_for(amne)[0]
        return (f"Gör en kort ordlektion i {sprak} för {niva}. Tema: {omrade}. "
                f"Välj 8 användbara ord eller korta fraser på rätt nivå (lätta för de yngre, svårare för högstadiet). "
                f"Skriv en kort förklaring på svenska (max 2 meningar) om något bra att veta, t.ex. uttal eller grammatik. "
                f"Gör sedan 5 flervalsfrågor där barnet ska välja rätt översättning (blanda åt båda hållen, {sprak}→svenska och svenska→{sprak}). "
                "Exakt ett alternativ är rätt, och alla fyra alternativen ska vara rimliga ord från samma tema. "
                'Svara ENDAST med JSON: {"rubrik": "...", "forklaring": "...", "ord": [{"ord": "på språket", "sv": "på svenska"}], '
                '"fragor": [{"fraga": "...", "alt": ["...", "...", "...", "..."], "ratt": index 0-3, "varfor": "kort förklaring"}]}')
    return (f"Gör en kort lektion i {amne} för {niva}, om: {omrade}. "
            f"Skriv en lättläst faktatext på svenska, {'120' if a <= 9 else '180' if a <= 12 else '250'} ord, i 2–4 korta stycken med korta meningar "
            "(barnet kan ha dyslexi). Använd bara fakta du är säker på, och förklara svåra ord direkt i texten. "
            + (f"Använd gärna ett exempel som knyter an till det barnet gillar ({intressen}). " if intressen else "")
            + "Lista 3–5 viktiga begrepp med en kort förklaring. Gör sedan 4 flervalsfrågor om texten (4 alternativ, exakt ett rätt; "
            "minst en fråga ska kräva att man förstår, inte bara minns). Ge också en emoji som passar som bild till texten. "
            'Svara ENDAST med JSON: {"rubrik": "...", "bild": "emoji", "text": "stycken åtskilda med \\n\\n", '
            '"begrepp": [{"ord": "...", "betyder": "..."}], '
            '"fragor": [{"fraga": "...", "alt": ["...", "...", "...", "..."], "ratt": index 0-3, "varfor": "kort förklaring"}]}')


def spara(data: dict, rid: str, amne: str, omrade: str, ai: dict, prov_id: str | None = None) -> dict:
    if rid not in RUM:
        raise ValueError("Okänt rum.")
    fr = []
    for f in (ai.get("fragor") if isinstance(ai, dict) else None) or []:
        alt = [str(x)[:150] for x in (f.get("alt") or [])][:4]
        try:
            ratt = int(f.get("ratt"))
        except (TypeError, ValueError):
            continue
        if len(alt) == 4 and 0 <= ratt < 4 and len(set(alt)) == 4 and str(f.get("fraga") or "").strip():
            fr.append({"fraga": str(f["fraga"])[:250], "alt": alt, "ratt": ratt, "varfor": str(f.get("varfor") or "")[:300]})
    if len(fr) < 3:
        raise ValueError("AI:n gjorde ingen bra lektion den här gången. Försök igen!")
    x = {"rum": rid, "amne": amne[:40], "omrade": omrade[:60], "rubrik": str(ai.get("rubrik") or omrade)[:80], "fragor": fr[:5],
         "skapad": dt_util.now().isoformat(timespec="minutes"), "prov": prov_id,
         "amne_id": next((a["id"] for a in data.get("amnen", []) if a.get("namn") == amne), None)}
    if rid == "sprak":
        ord_ = [{"ord": str(o.get("ord") or "")[:60], "sv": str(o.get("sv") or "")[:60]} for o in (ai.get("ord") or []) if o.get("ord") and o.get("sv")]
        if len(ord_) < 4:
            raise ValueError("AI:n gjorde ingen bra ordlista den här gången. Försök igen!")
        x.update({"ord": ord_[:10], "forklaring": str(ai.get("forklaring") or "")[:400], "sprak": sprak_for(amne)[1]})
    else:
        text = str(ai.get("text") or "").strip()
        if len(text) < 150:
            raise ValueError("AI:n skrev ingen bra text den här gången. Försök igen!")
        x.update({"text": text[:3500], "bild": str(ai.get("bild") or "")[:8],
                  "begrepp": [{"ord": str(b.get("ord") or "")[:40], "betyder": str(b.get("betyder") or "")[:200]} for b in (ai.get("begrepp") or []) if b.get("ord")][:6]})
    s = _st(data)
    for o in x.get("ord") or []:
        _kort_ny(s, rid, x["amne"], o["ord"], o["sv"], x.get("sprak"))
    for b in x.get("begrepp") or []:
        _kort_ny(s, rid, x["amne"], b["ord"], b["betyder"], None)
    s["aktuell"] = x
    return publik(data)


def publik(data: dict) -> dict | None:
    x = _st(data).get("aktuell")
    if not x:
        return None
    return {**{k: v for k, v in x.items() if k != "fragor"}, "fragor": [{"fraga": f["fraga"], "alt": f["alt"]} for f in x["fragor"]]}


def svar(data: dict, svar_: list, belona: bool = True) -> dict:
    s = _st(data)
    x = s.get("aktuell")
    if not x:
        raise ValueError("Ingen lektion igång.")
    if x.get("res"):
        return x["res"]
    rader = []
    for i, f in enumerate(x["fragor"]):
        try:
            g = int(svar_[i])
        except (ValueError, IndexError, TypeError):
            g = None
        rader.append({"ratt": g == f["ratt"], "svar": f["ratt"], "gissning": g, "varfor": f.get("varfor", "")})
    ratt = sum(r["ratt"] for r in rader)
    res = {"rader": rader, "ratt": ratt, "av": len(rader), "p": 0, "studier": False}
    idag = dt_util.now().date().isoformat()
    if belona and x.get("amne_id"):  # missade frågor repeteras bland svaga punkter
        for f, r in zip(x["fragor"], rader):
            if not r["ratt"]:
                plugg.svag_ny(data, x["amne_id"], x.get("prov"), f["fraga"], f["alt"][f["ratt"]], "amnesrum")
    if belona and ratt * 3 >= len(rader) * 2:
        res.update(_ge_xp(data, x["rum"], XP["lektion"] + (XP["perfekt"] if ratt == len(rader) else 0)))
        u = next((u for u in data.get("uppdrag", []) if u["id"] == x.get("prov")), None) if x.get("prov") else None
        if u:
            meriter.prov_studiedag(data, u)
            res["prov"] = u.get("namn")
        rid = x["rum"]
        if (s.setdefault("klart", {})).get(rid) != idag:
            s["klart"][rid] = idag
            if meriter.ge(data, P_RUM, f"{RUM[rid]['ikon']} {x['amne']}: {x['omrade']} ({ratt} av {len(rader)} rätt)", f"amnesrum:{rid}:{idag}", RUM[rid]["ikon"]):
                res["p"] = P_RUM
        res["studier"] = plugg.rum_aktiv(data, idag)
        res["laxa_forst"] = not res["studier"]
    hist = s.setdefault("historik", [])
    hist.append({"tid": dt_util.now().isoformat(timespec="minutes"), "rum": x["rum"], "amne": x["amne"], "omrade": x["omrade"], "ratt": ratt, "av": len(rader)})
    s["historik"] = hist[-100:]
    if belona:
        x["res"] = res
    return res
