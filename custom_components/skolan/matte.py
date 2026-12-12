"""Mattehjälp: formler och uppställningar, från mellanstadiet till högstadiet (David 2026-12-12).

- Uppställningar (plus, minus, gånger, delat) i fyra nivåer. Servern skapar talen, rättar och kan visa
  steg för steg hur man gör (regelbaserat, ingen AI behövs).
- Formelsamling med övningar: servern slumpar tal och räknar facit själv.
- AI får förklara en formel eller uppställning på barnets nivå, med EGNA exempel (aldrig facit till läxor).
Belöning: godkänd uppställningsrunda / formelövning ger ⭐ en gång per dag var. Räknas som studier om det inte finns läxa
(samma regel som gångertabellen).
"""
from __future__ import annotations

import random

from homeassistant.util import dt as dt_util

from . import gangertabell, meriter, plugg

P_UPPST = 3
P_FORMEL = 3
AI_PER_DAG = 400  # bara skydd mot loopar – vill barnet lära ska AI:n alltid finnas (David 2026-12-12)
RUNDA = 5  # uppgifter per runda

# ---------------------------------------------------------------- uppställningar

UPPST_TYPER = {"plus": "Addition", "minus": "Subtraktion", "ganger": "Multiplikation", "delat": "Division"}
NIVA_TEXT = {
    "plus": ["2-siffriga med minnessiffra", "3-siffriga", "4-siffriga", "Decimaltal"],
    "minus": ["2-siffriga med växling", "3-siffriga", "Växla över noll", "Decimaltal"],
    "ganger": ["2-siffrigt · 1-siffrigt", "3-siffrigt · 1-siffrigt", "2-siffrigt · 2-siffrigt", "3-siffrigt · 2-siffrigt"],
    "delat": ["2-siffrigt / 1-siffrigt", "3-siffrigt / 1-siffrigt", "4-siffrigt / 1-siffrigt", "3-siffrigt / 2-siffrigt"],
}


def _r(a: int, b: int) -> int:
    return random.randint(a, b)


def ny_uppst(typ: str, niva: int) -> dict:
    typ = typ if typ in UPPST_TYPER else "plus"
    niva = max(1, min(4, int(niva)))
    dec = 0
    if typ == "plus":
        if niva == 1:
            a, b = _r(15, 89), _r(15, 89)
            while (a % 10) + (b % 10) < 10:
                a, b = _r(15, 89), _r(15, 89)
        elif niva == 2:
            a, b = _r(120, 899), _r(120, 899)
        elif niva == 3:
            a, b = _r(1200, 8999), _r(1200, 8999)
        else:
            a, b, dec = _r(105, 9899), _r(105, 9899), random.choice([1, 2])
        facit = a + b
    elif typ == "minus":
        if niva == 1:
            a, b = _r(31, 98), _r(12, 29)
            while a % 10 >= b % 10:
                a, b = _r(31, 98), _r(12, 29)
        elif niva == 2:
            a, b = _r(400, 999), _r(120, 399)
        elif niva == 3:
            a = random.choice([_r(1, 9) * 100 + _r(0, 9), _r(1, 9) * 1000 + _r(0, 9) * 10 + _r(0, 9), _r(1, 9) * 1000])
            a = max(a, 200)
            b = _r(11, a - 1)
        else:
            a, b, dec = _r(500, 9999), _r(105, 499), random.choice([1, 2])
        a, b = max(a, b), min(a, b)
        facit = a - b
    elif typ == "ganger":
        a, b = {1: (_r(12, 98), _r(3, 9)), 2: (_r(112, 987), _r(3, 9)), 3: (_r(12, 98), _r(12, 98)), 4: (_r(112, 987), _r(12, 98))}[niva]
        facit = a * b
    else:
        b = _r(12, 39) if niva == 4 else _r(2, 9)
        kvot = {1: _r(11, 49), 2: _r(21, 199), 3: _r(201, 1999), 4: _r(11, 49)}[niva]
        while not (10 <= b * kvot <= 9999) or (niva == 1 and b * kvot > 99) or (niva == 2 and not 100 <= b * kvot <= 999):
            kvot = _r(11, 199) if niva < 3 else kvot - 1
        a, facit = b * kvot, kvot
    return {"typ": typ, "niva": niva, "a": a, "b": b, "dec": dec, "facit": facit, "text": _text(typ, a, b, dec)}


def _fmt(n: int, dec: int) -> str:
    if not dec:
        return str(n)
    s = str(n).rjust(dec + 1, "0")
    return f"{s[:-dec]},{s[-dec:]}"


def _text(typ: str, a: int, b: int, dec: int) -> str:
    return f"{_fmt(a, dec)} {dict(plus='+', minus='−', ganger='·', delat='/')[typ]} {_fmt(b, dec)}"


def ratta_uppst(u: dict, svar: str) -> bool:
    s = str(svar or "").strip().replace(" ", "").replace(".", ",")
    return s == _fmt(int(u["facit"]), int(u.get("dec") or 0)) or (not u.get("dec") and s.lstrip("0") == str(u["facit"]))


def steg_uppst(u: dict) -> list[str]:
    """Steg för steg på svenska, som man gör på papper."""
    typ, a, b, dec = u["typ"], int(u["a"]), int(u["b"]), int(u.get("dec") or 0)
    pos = ["ental", "tiotal", "hundratal", "tusental", "tiotusental", "hundratusental"]
    if dec:
        pos = (["hundradelar", "tiondelar"] if dec == 2 else ["tiondelar"]) + pos
    rad = [f"Ställ upp talen under varandra så att {'decimalkommat hamnar rakt under varandra' if dec else 'entalen hamnar rakt under varandra'}. Börja längst till höger."]
    if typ == "plus":
        da, db, minne = str(a)[::-1], str(b)[::-1], 0
        for i in range(max(len(da), len(db))):
            x, y = int(da[i]) if i < len(da) else 0, int(db[i]) if i < len(db) else 0
            s = x + y + minne
            t = f"{pos[i].capitalize()}: {x} + {y}" + (f" + {minne} (minnessiffran)" if minne else "") + f" = {s}."
            t += f" Skriv {s % 10} och lägg minnessiffran 1 ovanför {pos[i + 1]}." if s >= 10 else f" Skriv {s}."
            rad.append(t)
            minne = s // 10
        if minne:
            rad.append(f"Minnessiffran 1 skrivs först. Svar: {_fmt(a + b, dec)}")
        else:
            rad.append(f"Svar: {_fmt(a + b, dec)}")
    elif typ == "minus":
        da = [int(c) for c in str(a)[::-1]]
        db = [int(c) for c in str(b)[::-1]] + [0] * (len(str(a)) - len(str(b)))
        for i in range(len(da)):
            if da[i] < db[i]:
                j = i + 1
                while da[j] == 0:
                    j += 1
                vaxla = f"Växla: låna 1 från {pos[j]}"
                if j > i + 1:
                    vaxla += f" ({' och '.join(pos[k] for k in range(i + 1, j))} blir 9 på vägen)"
                da[j] -= 1
                for k in range(i + 1, j):
                    da[k] = 9
                rad.append(f"{pos[i].capitalize()}: {da[i]} − {db[i]} går inte. {vaxla}. Nu har du {da[i] + 10} {pos[i]}: {da[i] + 10} − {db[i]} = {da[i] + 10 - db[i]}.")
                da[i] = da[i] + 10 - db[i]
            else:
                if i < len(str(b)) or da[i]:
                    rad.append(f"{pos[i].capitalize()}: {da[i]} − {db[i]} = {da[i] - db[i]}.")
                da[i] -= db[i]
        rad.append(f"Svar: {_fmt(a - b, dec)}")
    elif typ == "ganger":
        if b < 10:
            minne = 0
            for i, c in enumerate(str(a)[::-1]):
                s = int(c) * b + minne
                t = f"{pos[i].capitalize()}: {c} · {b}" + (f" + {minne} i minne" if minne else "") + f" = {s}."
                t += f" Skriv {s % 10}, minne {s // 10}." if s >= 10 and i < len(str(a)) - 1 else f" Skriv {s}."
                rad.append(t)
                minne = s // 10
        else:
            delar = []
            for i, c in enumerate(str(b)[::-1]):
                d = a * int(c) * 10 ** i
                delar.append(d)
                rad.append(f"Rad {i + 1}: {a} · {c}" + (f" (det är {pos[i]}, så skriv en nolla först)" if i else "") + f" = {d}.")
            rad.append(f"Lägg ihop raderna: {' + '.join(map(str, delar))} = {sum(delar)}.")
        rad.append(f"Svar: {a * b}")
    else:
        rad = [f"Trappan (kort division): skriv {a} och dela med {b}. Ta en siffra i taget från vänster."]
        rest, svar = 0, ""
        for c in str(a):
            tal = rest * 10 + int(c)
            q = tal // b
            if svar or q:
                rad.append(f"Hur många gånger går {b} i {tal}? {q} {'gång' if q == 1 else 'gånger'} ({q} · {b} = {q * b}). Skriv {q}" + (f", rest {tal - q * b} flyttas till nästa siffra." if tal - q * b else "."))
                svar += str(q)
            else:
                rad.append(f"{b} går inte i {tal}. Ta med nästa siffra.")
            rest = tal - q * b
        rad.append(f"Svar: {a // b}")
    return rad


def anim_uppst(u: dict) -> dict:
    """Bildrutor för den animerade uppställningen (läses upp en i taget, aktiv kolumn markeras).
    Rutnät: rader = tal överst (högerjusterade), svar = svarsraden. kol räknas från höger (0 = sista siffran)."""
    typ, a, b, dec = u["typ"], int(u["a"]), int(u["b"]), int(u.get("dec") or 0)
    text = steg_uppst(u)
    fr: list[dict] = [{"text": text[0]}]
    if typ == "delat":
        q = str(a // b)
        rest, qi, started = 0, 0, False
        for i, c in enumerate(str(a)):
            tal = rest * 10 + int(c)
            n = tal // b
            f = {"text": text[len(fr)] if len(fr) < len(text) else "", "kolv": i}
            if started or n:
                started = True
                f["kvot"] = {"pos": i, "siffra": q[qi]}
                qi += 1
            fr.append(f)
            rest = tal - n * b
        fr.append({"text": text[-1]})
        return {"typ": typ, "a": str(a), "b": str(b), "frames": fr}
    rader = [_fmt(a, dec), ("+ " if typ == "plus" else "− " if typ == "minus" else "· ") + _fmt(b, dec)]
    svar = _fmt(a + b if typ == "plus" else a - b if typ == "minus" else a * b, dec)
    def kol_i(i: int) -> int:  # siffra nr i från höger -> kolumn från höger (hoppa över kommat)
        return i + (1 if dec and i >= dec else 0)
    if typ == "plus":
        da, db, minne = str(a)[::-1], str(b)[::-1], 0
        n = max(len(da), len(db))
        for i in range(n):
            s_ = (int(da[i]) if i < len(da) else 0) + (int(db[i]) if i < len(db) else 0) + minne
            f = {"text": text[i + 1], "kol": kol_i(i), "skriv": {"kol": kol_i(i), "siffra": str(s_ % 10 if (s_ >= 10 and i < n - 1) or s_ < 10 else s_ % 10)}}
            if s_ >= 10:
                f["minne"] = {"kol": kol_i(i + 1), "siffra": "1"}
                if i == n - 1:
                    f["skriv2"] = {"kol": kol_i(i + 1), "siffra": "1"}
            fr.append(f)
            minne = s_ // 10
    elif typ == "minus":
        da = [int(c) for c in str(a)[::-1]]
        db = [int(c) for c in str(b)[::-1]] + [0] * (len(str(a)) - len(str(b)))
        ti = 1
        for i in range(len(da)):
            f = {"text": text[ti] if ti < len(text) - 1 else "", "kol": kol_i(i)}
            if da[i] < db[i]:
                j = i + 1
                while da[j] == 0:
                    j += 1
                andr = [{"kol": kol_i(j), "siffra": str(da[j] - 1)}] + [{"kol": kol_i(k), "siffra": "9"} for k in range(i + 1, j)] + [{"kol": kol_i(i), "siffra": str(da[i] + 10)}]
                da[j] -= 1
                for k in range(i + 1, j):
                    da[k] = 9
                da[i] += 10
                f["vaxla"] = andr
            res = da[i] - db[i]
            if i < len(str(b)) or res or i < len(str(a - b)):
                f["skriv"] = {"kol": kol_i(i), "siffra": str(res)}
                fr.append(f)
                ti += 1
            da[i] = res
    elif typ == "ganger" and b < 10:
        minne = 0
        da = str(a)[::-1]
        for i, c in enumerate(da):
            s_ = int(c) * b + minne
            sista = i == len(da) - 1
            f = {"text": text[i + 1], "kol": i, "skriv": {"kol": i, "siffra": str(s_ if sista else s_ % 10)}}
            if s_ >= 10 and not sista:
                f["minne"] = {"kol": i + 1, "siffra": str(s_ // 10)}
            fr.append(f)
            minne = s_ // 10
    else:  # flersiffrig multiplikation: en delprodukt per rad, sedan summan
        for i, c in enumerate(str(b)[::-1]):
            fr.append({"text": text[i + 1], "rad": str(a * int(c) * 10 ** i)})
        fr.append({"text": text[-2], "summa": True})
    fr.append({"text": text[-1], "visa_svar": svar})
    return {"typ": typ, "rader": rader, "svar": svar, "dec": dec, "frames": fr}


# ---------------------------------------------------------------- formler

def _pyth() -> tuple[int, int, int]:
    a, b, c = random.choice([(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29)])
    k = random.choice([1, 1, 2, 3])
    return a * k, b * k, c * k


FORMLER = [
    # mellanstadiet
    {"id": "rekt_a", "niva": "mellan", "omrade": "Geometri", "namn": "Rektangelns area", "formel": "A = b · h", "kort": "Area är hur många rutor (t.ex. cm²) som får plats inuti. Bas gånger höjd."},
    {"id": "rekt_o", "niva": "mellan", "omrade": "Geometri", "namn": "Rektangelns omkrets", "formel": "O = 2b + 2h", "kort": "Omkretsen är sträckan runt figuren. Lägg ihop alla fyra sidor."},
    {"id": "tri_a", "niva": "mellan", "omrade": "Geometri", "namn": "Triangelns area", "formel": "A = b · h / 2", "kort": "En triangel är en halv rektangel med samma bas och höjd."},
    {"id": "medel", "niva": "mellan", "omrade": "Statistik", "namn": "Medelvärde", "formel": "Medelvärde = summan / antalet", "kort": "Lägg ihop alla värden och dela med hur många de är."},
    {"id": "proc_av", "niva": "mellan", "omrade": "Procent", "namn": "Procent av ett tal", "formel": "Del = procent / 100 · helhet", "kort": "1 % är en hundradel. 25 % av 80 = 0,25 · 80."},
    {"id": "tid_s", "niva": "mellan", "omrade": "Vardag", "namn": "Sträcka, hastighet, tid", "formel": "s = v · t", "kort": "Sträckan är hastigheten gånger tiden. v = s / t och t = s / v."},
    # högstadiet
    {"id": "cirkel_a", "niva": "hog", "omrade": "Geometri", "namn": "Cirkelns area", "formel": "A = π · r²", "kort": "r är radien (halva diametern). π ≈ 3,14."},
    {"id": "cirkel_o", "niva": "hog", "omrade": "Geometri", "namn": "Cirkelns omkrets", "formel": "O = π · d", "kort": "d är diametern. O = 2 · π · r."},
    {"id": "ratblock", "niva": "hog", "omrade": "Geometri", "namn": "Rätblockets volym", "formel": "V = l · b · h", "kort": "Volym är hur mycket som får plats inuti, t.ex. cm³. 1 dm³ = 1 liter."},
    {"id": "cylinder", "niva": "hog", "omrade": "Geometri", "namn": "Cylinderns volym", "formel": "V = π · r² · h", "kort": "Bottenytans area gånger höjden."},
    {"id": "pyth", "niva": "hog", "omrade": "Geometri", "namn": "Pythagoras sats", "formel": "a² + b² = c²", "kort": "Gäller rätvinkliga trianglar. c är hypotenusan, den längsta sidan mitt emot den räta vinkeln."},
    {"id": "proc_andr", "niva": "hog", "omrade": "Procent", "namn": "Procentuell förändring", "formel": "Förändring i % = (nytt − gammalt) / gammalt · 100", "kort": "Jämför alltid med det gamla värdet."},
    {"id": "faktor", "niva": "hog", "omrade": "Procent", "namn": "Förändringsfaktor", "formel": "Nytt värde = gammalt · förändringsfaktor", "kort": "Ökning 20 % → faktor 1,20. Minskning 15 % → faktor 0,85."},
    {"id": "ekv", "niva": "hog", "omrade": "Algebra", "namn": "Ekvation", "formel": "ax + b = c  →  x = (c − b) / a", "kort": "Gör samma sak på båda sidor om likhetstecknet tills x står ensamt."},
    {"id": "linje", "niva": "hog", "omrade": "Funktioner", "namn": "Räta linjens ekvation", "formel": "y = kx + m", "kort": "k är lutningen, m är var linjen skär y-axeln."},
    {"id": "lutning", "niva": "hog", "omrade": "Funktioner", "namn": "Lutning (k-värde)", "formel": "k = (y₂ − y₁) / (x₂ − x₁)", "kort": "Hur mycket y ändras när x ökar med 1."},
    {"id": "potens", "niva": "hog", "omrade": "Algebra", "namn": "Potenser", "formel": "aⁿ = a · a · … · a (n gånger)", "kort": "2³ = 2 · 2 · 2 = 8. Räknas före gånger och plus."},
    {"id": "densitet", "niva": "hog", "omrade": "Vardag", "namn": "Densitet", "formel": "ρ = m / V", "kort": "Massan delat med volymen, t.ex. g/cm³."},
    {"id": "sannol", "niva": "hog", "omrade": "Statistik", "namn": "Sannolikhet", "formel": "P = gynnsamma utfall / möjliga utfall", "kort": "Svaret är mellan 0 och 1, ofta som bråk eller procent."},
]
_F = {f["id"]: f for f in FORMLER}


def _uppg(fid: str) -> tuple[str, float, str, float]:
    """(fråga, facit, enhet, tolerans)"""
    if fid == "rekt_a":
        b, h = _r(3, 15), _r(2, 12)
        return f"En rektangel är {b} cm bred och {h} cm hög. Vad är arean?", b * h, "cm²", 0
    if fid == "rekt_o":
        b, h = _r(3, 25), _r(2, 20)
        return f"En rektangel är {b} m bred och {h} m hög. Vad är omkretsen?", 2 * b + 2 * h, "m", 0
    if fid == "tri_a":
        b, h = _r(2, 10) * 2, _r(3, 12)
        return f"En triangel har basen {b} cm och höjden {h} cm. Vad är arean?", b * h / 2, "cm²", 0
    if fid == "medel":
        n = _r(3, 5)
        tal = [_r(2, 20) for _ in range(n)]
        while sum(tal) % n:
            tal[-1] += 1
        return f"Vad är medelvärdet av {', '.join(map(str, tal))}?", sum(tal) / n, "", 0
    if fid == "proc_av":
        p, hel = random.choice([10, 20, 25, 50, 75, 5, 30]), _r(2, 20) * 20
        return f"Hur mycket är {p} % av {hel} kr?", p * hel / 100, "kr", 0
    if fid == "tid_s":
        v, t = random.choice([4, 5, 10, 15, 20, 50, 60, 80, 90]), _r(2, 6)
        if random.random() < 0.5:
            return f"En bil kör {v} km/h i {t} timmar. Hur långt kommer den?", v * t, "km", 0
        return f"En cyklist åker {v * t} km på {t} timmar. Vilken är medelhastigheten?", v, "km/h", 0
    if fid == "cirkel_a":
        r = _r(2, 12)
        return f"En cirkel har radien {r} cm. Vad är arean? (π ≈ 3,14, svara med en decimal)", round(3.14 * r * r, 1), "cm²", max(0.6, 0.012 * r * r)
    if fid == "cirkel_o":
        d = _r(2, 30)
        return f"En cirkel har diametern {d} cm. Vad är omkretsen? (π ≈ 3,14, en decimal)", round(3.14 * d, 1), "cm", max(0.2, 0.01 * d)
    if fid == "ratblock":
        l, b, h = _r(2, 12), _r(2, 10), _r(2, 10)
        return f"En låda är {l} dm lång, {b} dm bred och {h} dm hög. Vad är volymen?", l * b * h, "dm³", 0
    if fid == "cylinder":
        r, h = _r(2, 8), _r(3, 15)
        return f"En burk har radien {r} cm och höjden {h} cm. Vad är volymen? (π ≈ 3,14, heltal)", round(3.14 * r * r * h), "cm³", max(1.0, 0.01 * r * r * h)
    if fid == "pyth":
        a, b, c = _pyth()
        if random.random() < 0.5:
            return f"En rätvinklig triangel har kateterna {a} cm och {b} cm. Hur lång är hypotenusan?", c, "cm", 0
        return f"En rätvinklig triangel har hypotenusan {c} cm och en katet {a} cm. Hur lång är den andra kateten?", b, "cm", 0
    if fid == "proc_andr":
        gam = _r(2, 20) * 50
        p = random.choice([10, 20, 25, 40, 50, -10, -20, -25])
        return f"Ett pris ändras från {gam} kr till {gam * (100 + p) // 100} kr. Hur många procent är förändringen? (minus om det minskar)", p, "%", 0
    if fid == "faktor":
        gam, p = _r(2, 40) * 100, random.choice([5, 10, 12, 20, 25, -10, -15, -30])
        return f"Något kostar {gam} kr och priset {'ökar' if p > 0 else 'minskar'} med {abs(p)} %. Vad blir det nya priset?", round(gam * (100 + p) / 100, 2), "kr", 0.01
    if fid == "ekv":
        a, x, b = _r(2, 9), _r(-5, 12), _r(-20, 20)
        return f"Lös ekvationen {a}x {'+' if b >= 0 else '−'} {abs(b)} = {a * x + b}. Vad är x?", x, "", 0
    if fid == "linje":
        k, m, x = _r(-4, 5) or 2, _r(-6, 8), _r(-3, 6)
        return f"Linjen y = {k}x {'+' if m >= 0 else '−'} {abs(m)}. Vad är y när x = {x}?", k * x + m, "", 0
    if fid == "lutning":
        x1, k = _r(-3, 3), random.choice([-3, -2, -1, 1, 2, 3, 4])
        dx, y1 = _r(1, 4), _r(-5, 5)
        return f"En linje går genom ({x1}, {y1}) och ({x1 + dx}, {y1 + k * dx}). Vad är lutningen k?", k, "", 0
    if fid == "potens":
        a, n = random.choice([(2, 3), (2, 5), (3, 2), (3, 3), (5, 2), (10, 3), (4, 3), (2, 6)])
        return f"Vad är {a}^{n}?", a ** n, "", 0
    if fid == "densitet":
        rho, v = random.choice([2, 3, 7, 8, 11]), _r(2, 12)
        return f"En klump väger {rho * v} g och har volymen {v} cm³. Vad är densiteten?", rho, "g/cm³", 0
    if fid == "sannol":
        tot = random.choice([6, 10, 20, 52])
        g = _r(1, tot // 2)
        return f"En påse har {tot} kulor och {g} av dem är röda. Hur stor är sannolikheten att dra en röd? (svara i procent, en decimal)", round(100 * g / tot, 1), "%", 0.15
    raise ValueError("Okänd formel.")


def _tal(s: str) -> float | None:
    try:
        return float(str(s).strip().replace(" ", "").replace(",", ".").replace("−", "-"))
    except ValueError:
        return None


# ---------------------------------------------------------------- state och ops

def _st(data: dict) -> dict:
    m = data.setdefault("mattehjalp", {})
    m.setdefault("uppst", {})   # typ -> {niva, ratt_i_rad}
    m.setdefault("formel", {})  # id -> {ratt, fel}
    return m


def status(data: dict, alder: int | None) -> dict:
    m = _st(data)
    return {"formler": [{k: f[k] for k in ("id", "niva", "omrade", "namn", "formel", "kort")} | {"klarat": (m["formel"].get(f["id"]) or {}).get("ratt", 0)} for f in FORMLER],
            "typer": UPPST_TYPER, "niva_text": NIVA_TEXT, "uppst": m["uppst"], "standard": "hog" if (alder or 10) >= 12 else "mellan",
            "laxa_finns": gangertabell.laxa_finns(data)}


def runda_uppst(data: dict, typ: str, niva: int | None) -> dict:
    m = _st(data)
    st = m["uppst"].setdefault(typ if typ in UPPST_TYPER else "plus", {"niva": 1})
    niva = int(niva or st["niva"])
    uppg = [ny_uppst(typ, niva) for _ in range(RUNDA)]
    m["aktuell"] = {"slag": "uppst", "typ": typ, "niva": niva, "uppg": uppg}
    return {"typ": typ, "niva": niva, "uppg": [{k: u[k] for k in ("typ", "a", "b", "dec", "text")} | {"langd": len(_fmt(u["facit"], u["dec"]))} for u in uppg]}


def runda_formel(data: dict, fid: str) -> dict:
    if fid not in _F:
        raise ValueError("Okänd formel.")
    m = _st(data)
    uppg = []
    for _ in range(RUNDA):
        q, facit, enhet, tol = _uppg(fid)
        uppg.append({"fraga": q, "facit": facit, "enhet": enhet, "tol": tol})
    m["aktuell"] = {"slag": "formel", "id": fid, "uppg": uppg}
    return {"id": fid, "namn": _F[fid]["namn"], "formel": _F[fid]["formel"], "uppg": [{"fraga": u["fraga"], "enhet": u["enhet"]} for u in uppg]}


def svara(data: dict, i: int, svar: str) -> dict:
    """Rätta en uppgift i aktuell runda. Första svaret räknas. Efter två fel visas facit (och steg för steg)."""
    m = _st(data)
    a = m.get("aktuell") or {}
    u = (a.get("uppg") or [])[int(i)]
    if a.get("slag") == "uppst":
        ok = ratta_uppst(u, svar)
        facit = _fmt(u["facit"], u["dec"])
    else:
        t = _tal(svar)
        ok = t is not None and abs(t - float(u["facit"])) <= float(u["tol"]) + 1e-9
        f = float(u["facit"])
        facit = (str(int(f)) if f.is_integer() else str(f).replace(".", ",")) + (f" {u['enhet']}" if u["enhet"] else "")
    if "res" not in u:
        u["res"] = bool(ok)
    if not ok:
        u["forsok"] = u.get("forsok", 0) + 1
    visa = ok or u.get("forsok", 0) >= 2
    return {"ok": ok, "facit": facit if visa else None, "forsok": u.get("forsok", 0),
            "steg": steg_uppst(u) if a.get("slag") == "uppst" and not ok and visa else [],
            "anim": anim_uppst(u) if a.get("slag") == "uppst" and not ok and visa else None}


def visa_steg(data: dict, i: int) -> dict:
    m = _st(data)
    a = m.get("aktuell") or {}
    u = (a.get("uppg") or [])[int(i)]
    u.setdefault("res", False)  # tittat först = ingen poäng för den uppgiften
    if a.get("slag") != "uppst":
        return {"steg": []}
    return {"steg": steg_uppst(u), "anim": anim_uppst(u)}


def klar(data: dict, belona: bool = True) -> dict:
    m = _st(data)
    a = m.pop("aktuell", None) or {}
    uppg = a.get("uppg") or []
    ratt = sum(1 for u in uppg if u.get("res"))
    res = {"ratt": ratt, "antal": len(uppg), "p": 0, "ny_niva": None}
    idag = dt_util.now().date().isoformat()
    if not belona:  # förälder som provar: inga stjärnor eller nivåer till barnet
        return res
    if a.get("slag") == "uppst":
        st = m["uppst"].setdefault(a["typ"], {"niva": 1})
        if ratt == len(uppg) and a["niva"] == st["niva"] and st["niva"] < 4:
            st["niva"] += 1
            res["ny_niva"] = st["niva"]
        ok = ratt >= 4
        if ok and meriter.ge(data, P_UPPST, f"🧮 Uppställning ({UPPST_TYPER[a['typ']].lower()}): {ratt}/{len(uppg)}", f"uppst:{idag}", "🧮"):
            res["p"] += P_UPPST
    elif a.get("slag") == "formel":
        f = m["formel"].setdefault(a["id"], {"ratt": 0, "fel": 0})
        f["ratt"] += ratt
        f["fel"] += len(uppg) - ratt
        ok = ratt >= 4
        if ok and meriter.ge(data, P_FORMEL, f"📐 {_F[a['id']]['namn']}: {ratt}/{len(uppg)}", f"formel:{idag}", "📐"):
            res["p"] += P_FORMEL
    else:
        return res
    if ok:
        res["studier"] = plugg.rum_aktiv(data, idag)
        res["laxa_forst"] = not res["studier"]
    return res


# ---------------------------------------------------------------- AI-förklaring

def ai_prompt(data: dict, alder: int | None, vad: str, ref: str, fraga: str) -> str:
    if vad == "formel" and ref in _F:
        f = _F[ref]
        amne = f"formeln {f['namn']}: {f['formel']}"
    elif vad == "uppst" and ref in UPPST_TYPER:
        amne = f"uppställning i {UPPST_TYPER[ref].lower()}"
    else:
        amne = "ett matteområde"
    return (
        f"Du är en tålmodig mattelärare för ett barn som är {alder or 12} år. Förklara {amne} på enkel svenska. "
        "Upplägg: 1) vad det betyder och när man använder det, 2) ett eget exempel med påhittade tal som räknas steg för steg, "
        "3) ett vanligt fel att se upp med, 4) ett litet tips för att komma ihåg. Max cirka 180 ord. "
        "Om barnet frågar om en specifik uppgift: lös INTE den uppgiften och säg inte svaret – visa metoden med andra tal och ge en ledtråd. "
        + (f'Barnets fråga: "{fraga[:400]}". ' if fraga.strip() else "")
        + 'Svara som JSON: {"forklaring": "texten, använd radbrytningar \\n mellan stegen"}'
    )


def ai_rakna(data: dict) -> bool:
    m = _st(data)
    idag = dt_util.now().date().isoformat()
    r = m.setdefault("ai", {"dag": idag, "n": 0})
    if r["dag"] != idag:
        r.update(dag=idag, n=0)
    if r["n"] >= AI_PER_DAG:
        return False
    r["n"] += 1
    return True

