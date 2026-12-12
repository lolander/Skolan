"""Gångertabellen steg för steg (David 2026-12-12, efter skolans blad "Övningar steg 3").

Idé från bladet: man ska INTE räkna ut svaret, man ska kunna det utantill (eller titta i hjälptabellen).
- Steg med nya tabeller; varje pass = 20 uppgifter, mest nya fakta + repetition av äldre.
- Varje faktum (3·6 = 6·3) har en låda 0–5. Rätt INOM tidsgränsen = "kan" → upp en låda.
  Rätt men långsamt = räknade → ingen ändring (max låda 2). Fel → låda 0. Tittade i hjälptabellen → ingen ändring.
- Svårare och svårare: tidsgränsen krymper för varje bra pass (6 s → 3 s), och när stegets fakta sitter går man upp ett steg.
- Steg 5 = hela tabellen blandat, steg 6 = mästare (? · 7 = 42 och delat med).
Servern väljer uppgifterna och rättar, så ingen kan fuska till lådor eller stjärnor.
"""
from __future__ import annotations

import random

from homeassistant.util import dt as dt_util

from . import meriter, plugg

STEG = [
    {"nr": 1, "namn": "1:an, 2:an och 10:an", "nya": [1, 2, 10]},
    {"nr": 2, "namn": "3:an, 4:an och 5:an", "nya": [3, 4, 5]},
    {"nr": 3, "namn": "6:an och 7:an", "nya": [6, 7]},
    {"nr": 4, "namn": "8:an och 9:an", "nya": [8, 9]},
    {"nr": 5, "namn": "Hela tabellen blandat", "nya": []},
    {"nr": 6, "namn": "Mästare: ? · 7 = 42 och delat med", "nya": []},
]
MAX_STEG = len(STEG)
ANTAL = 20
TID_START, TID_MIN, TID_STEG = 6.0, 3.0, 0.5  # sekunder per uppgift
P_PASS = 3     # första godkända passet per dag
P_STEG = 10    # nytt steg
P_ALLA = 2     # alla rätt i tid (en gång per dag)
GODKANT = 15   # rätt av 20 för stjärnor


def _nyckel(a: int, b: int) -> str:
    a, b = sorted((a, b))
    return f"{a}x{b}"



def stegfakta(steg: int) -> list[str]:
    """Fakta som hör till steget (för steg 5–6: alla)."""
    if steg >= 5:
        return sorted({_nyckel(a, b) for a in range(1, 11) for b in range(1, 11)})
    return sorted({_nyckel(a, b) for a in STEG[steg - 1]["nya"] for b in range(1, 11)})


def tidigare_fakta(steg: int) -> list[str]:
    if steg <= 1:
        return []
    return sorted({k for s in range(1, min(steg, 5)) for k in stegfakta(s)} - set(stegfakta(steg) if steg < 5 else []))


def laxa_finns(data: dict) -> bool:
    return plugg.laxa_finns(data)


def _st(data: dict) -> dict:
    g = data.setdefault("gange", {})
    g.setdefault("steg", 1)
    g.setdefault("tid", TID_START)
    g.setdefault("fakta", {})
    g.setdefault("pass", [])
    return g


def _lada(g: dict, k: str) -> int:
    return int((g["fakta"].get(k) or {}).get("lada", 0))


def status(data: dict) -> dict:
    g = _st(data)
    steg = g["steg"]
    sf = stegfakta(steg)
    kan = sum(1 for k in sf if _lada(g, k) >= 3)
    idag = dt_util.now().date().isoformat()
    return {"steg": steg, "stegnamn": STEG[steg - 1]["namn"], "alla_steg": [{"nr": s["nr"], "namn": s["namn"]} for s in STEG],
            "tid": g["tid"], "kan": kan, "totalt": len(sf), "fakta": {k: _lada(g, k) for k in g["fakta"]},
            "stegfakta": sf, "idag": sum(1 for p in g["pass"] if p["tid"][:10] == idag),
            "pass": g["pass"][-10:], "laxa_finns": laxa_finns(data), "klar": steg == MAX_STEG and kan == len(sf)}


def _vikt(g: dict, k: str) -> float:
    return {0: 6, 1: 5, 2: 4, 3: 2, 4: 1, 5: 0.5}[min(5, _lada(g, k))]


def _valj(g: dict, pool: list[str], n: int) -> list[str]:
    if not pool or n <= 0:
        return []
    ut: list[str] = []
    while len(ut) < n:
        ut.append(random.choices(pool, weights=[_vikt(g, k) for k in pool])[0])
        if len(ut) >= 2 and ut[-1] == ut[-2] and len(pool) > 1:
            ut.pop()
    return ut


def nytt_pass(data: dict) -> dict:
    """20 uppgifter: ~70 % stegets fakta (svaga oftare), ~30 % repetition av tidigare steg."""
    g = _st(data)
    steg = g["steg"]
    sf, tf = stegfakta(steg), tidigare_fakta(steg)
    n_rep = 0 if not tf or steg >= 5 else 6
    keys = _valj(g, sf, ANTAL - n_rep) + _valj(g, tf, n_rep)
    random.shuffle(keys)
    fragor = []
    for k in keys:
        a, b = (int(x) for x in k.split("x"))
        if random.random() < 0.5:
            a, b = b, a
        typ = "gange"
        if steg == 6:
            typ = random.choice(["gange", "saknas", "delat"])
        if typ == "saknas":
            fragor.append({"k": k, "text": f"? · {b} = {a * b}", "typ": typ, "a": a, "b": b})
        elif typ == "delat":
            fragor.append({"k": k, "text": f"{a * b} / {b}", "typ": typ, "a": a, "b": b})
        else:
            fragor.append({"k": k, "text": f"{a} · {b}", "typ": typ, "a": a, "b": b})
    return {"fragor": fragor, "tid": g["tid"], "steg": steg, "stegnamn": STEG[steg - 1]["namn"], "hjalp": stegfakta(steg) if steg < 5 else []}


def _facit(f: dict) -> int:
    a, b = int(f["a"]), int(f["b"])
    return a if f.get("typ") in ("saknas", "delat") else a * b


def spara(data: dict, svar: list, spara_lador: bool = True) -> dict:
    """svar: [{a, b, typ, svar, ms, hjalp}] – servern rättar själv."""
    g = _st(data)
    steg, grans = g["steg"], float(g["tid"])
    sf = set(stegfakta(steg))
    ratt = i_tid = tittade = 0
    fel: list[str] = []
    for s in (svar or [])[:ANTAL]:
        try:
            a, b = int(s["a"]), int(s["b"])
            if not (1 <= a <= 10 and 1 <= b <= 10):
                continue
            f = {"a": a, "b": b, "typ": s.get("typ") or "gange"}
            ok = str(s.get("svar", "")).strip() == str(_facit(f))
            ms = max(0, int(s.get("ms") or 0))
        except (KeyError, TypeError, ValueError):
            continue
        k = _nyckel(a, b)
        hj = bool(s.get("hjalp"))
        snabb = ok and not hj and ms <= grans * 1000
        ratt += ok
        i_tid += snabb
        tittade += hj
        if not ok:
            fel.append(f"{a} · {b} = {a * b}" if f["typ"] == "gange" else f"{a * b} / {b} = {a}")
        if not spara_lador:
            continue
        x = g["fakta"].setdefault(k, {"lada": 0, "ratt": 0, "fel": 0})
        if hj:
            pass
        elif not ok:
            x["lada"] = 0
            x["fel"] += 1
        elif snabb:
            x["lada"] = min(5, x["lada"] + 1)
            x["ratt"] += 1
        else:
            x["lada"] = min(x["lada"], 2)
            x["ratt"] += 1
    n = max(1, min(ANTAL, len(svar or [])))
    res = {"ratt": ratt, "i_tid": i_tid, "tittade": tittade, "antal": n, "fel": fel, "p": 0, "nytt_steg": None, "tid_fore": grans}
    if not spara_lador:
        res["tid"] = grans
        return res
    idag = dt_util.now().date().isoformat()
    # svårare: bra pass → kortare tid; dåligt pass → lite mer tid igen
    if i_tid >= 18:
        g["tid"] = max(TID_MIN, round(grans - TID_STEG, 1))
    elif ratt < 12:
        g["tid"] = min(TID_START, round(grans + TID_STEG, 1))
    kan = sum(1 for k in sf if _lada(g, k) >= 3)
    if steg < MAX_STEG and kan == len(sf) and i_tid >= 17:
        g["steg"] = steg + 1
        g["tid"] = TID_START if steg + 1 < 5 else max(TID_MIN, min(g["tid"], 4.0))
        res["nytt_steg"] = {"nr": steg + 1, "namn": STEG[steg]["namn"]}
        if meriter.ge(data, P_STEG, f"✖️ Gångertabellen: klar med steg {steg}!", f"gange_steg:{steg + 1}", "✖️"):
            res["p"] += P_STEG
    if ratt >= GODKANT and tittade <= 5:
        if meriter.ge(data, P_PASS, f"✖️ Gångertabellen steg {steg}: {ratt}/{n} rätt", f"gange:{idag}", "✖️"):
            res["p"] += P_PASS
        if i_tid == n == ANTAL and meriter.ge(data, P_ALLA, "✖️ Alla rätt i tid!", f"gange_alla:{idag}", "⚡"):
            res["p"] += P_ALLA
        # Davids regel 2026-12-12: räknas som studier (svit, husdjur) om det inte finns läxa
        res["studier"] = plugg.rum_aktiv(data, idag)
        res["laxa_forst"] = not res["studier"]
    g["pass"] = (g["pass"] + [{"tid": dt_util.now().isoformat(timespec="minutes"), "steg": steg, "ratt": ratt, "i_tid": i_tid, "tittade": tittade, "grans": grans}])[-60:]
    res.update({"tid": g["tid"], "kan": kan, "totalt": len(sf), "steg": g["steg"]})
    return res


def satt_steg(data: dict, steg: int) -> dict:
    """Förälder väljer steg (t.ex. samma som skolan)."""
    g = _st(data)
    g["steg"] = max(1, min(MAX_STEG, int(steg)))
    g["tid"] = TID_START
    return status(data)
