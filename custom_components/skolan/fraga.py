"""Fråga husdjuret: spelguide och barnets läge just nu, som AI:n får när den svarar som husdjuret."""
from __future__ import annotations

from homeassistant.util import dt as dt_util

from . import meriter

# Kort fakta om spelet. Hålls i takt med "Så funkar det" i panel.js.
# Belöningsbutiken, vänner och skolan/klassen nämns inte (dolda för barnen).
SPELGUIDE = """
MERITER ⭐: tjänas på läxor. Lägga in läxan samma dag/dagen efter +20 (senare samma vecka +5). Öva hela glosläxan +5 (max 3 ggr per läxa och dag), alla rätt +5 extra, öva minst 2 dagar före förhöret +10. Förhör: +2 per rätt ord, alla rätt +20, samma dag +5. Högläsning +6/dag, alla dagar +20. Läxboken i tid +25. Läsläxa i tid +30. Prov: registrera 3 dagar innan +10, plugga en dag före +10/dag (max 5), allt klart före provdagen +40, bra provresultat +15/30/50. Tips i övning kostar 1 ⭐, fel efter 2 gratisförsök kostar 1 ⭐.
SVIT 🔥: gör LÄXARBETE varje dag (även helger). Räknas ALLTID: glosor och övningar, läxor, förhör, pluggplan och övningsprov, svaga punkter, Plugga med husdjuret (5 rätt), syskonförhör. LÄXAN FÖRST: övning i RUMMEN (Matterummet, Läs- och skrivrummet, Språk-, NO- och SO-rummet), hjärngympa, Det jag gillar, pennuppdrag, skrivverkstad och handstil ger stjärnor, men räknas som svitdag BARA när dagens läxor är gjorda (eller om det inte finns någon läxa idag). Har barnet läxa kvar visar rummen en ruta 'Läxan först' med läxlistan; man kan trycka 'Jag gör läxan sen – öva ändå', men då räknas inte dagen förrän läxan är klar. Förklara det vänligt om barnet undrar varför övning inte gav svitdag. Räknas INTE (fast de ger ⭐): dagens gåta, packa väskan, hur skolan känns, att svara 'ingen läxa idag', kistor, köp och bonusar. Säg det tydligt om barnet tror att stjärnor alltid ger svitdag. Dag 2 +2, dag 3 +3 … max +10 per dag. Var 7:e dag i rad ger ett svitskydd 🛡️ (max 2) som räddar sviten om man missar 1–2 dagar. JOBBA IKAPP 🩹: missar man EN dag (och har inget svitskydd) kan man rädda sviten dagen efter genom att tjäna 30 ⭐ med läxor och övningar den dagen (bonusar, kistor, svitbonus och köp räknas inte); då räknas den missade dagen också. Det går bara dagen efter, och sviten måste ha varit minst 2 dagar. Barnet får notiser 16.30 och 19.15 när sviten är i fara.
DAGENS UTMANING 🎯: 2–3 mål per dag, alla klara +15. GLOSREKORD ⚡: så många rätt som möjligt på 60 s, nytt rekord +5. DAGENS GÅTA: rätt svar +5, svaret visas dagen efter. FOKUSLÄGE ⏱️: 10/15/20/25 min ger +5/8/10/12, 2 pass per dag. LÄR HUSDJURET 🎓: förklara ett ord med egna ord, bra förklaring +5, jättebra +8. REPETERA 🔁: öva en lista man inte övat på 10 dagar, +10 extra. SYSKONUPPDRAG: gemensamt mål med syskonet, +30 till båda. SAMLARKORT 🃏: kort delas ut när man tjänar 20/60/120 ⭐ samma dag, 50 % chans när man besegrar ett monster på kartan, och av bossar. REVANSCH i Arenan: slå en redan besegrad boss igen (2 ⚡, använder stridsuppsättningen) och vinn kort, högst 3 per dag; dubbletter +3, fullt album +100. KISTOR 🎁: varje läxa/prov man lägger in ger en kista (⭐, ⚡ eller kort), prov inlagt ≥3 dagar innan = silverkista, ≥7 dagar = guldkista, max 4 per dag. PROVBOSSAR 📝: varje prov blir en boss, varje pluggdag före provet ger den 15 % skada (allt klart +20 %, max 80 %), slutstriden öppnar dagen före provet och kostar inget ⚡, vinst +20 och provtrofé 🏆. VECKANS KOLL 📅: alla läxor i läxschemat inlagda i tid en vecka = +15, svitskydd och guldkista. MITT SCHEMA 🗓️: en förälder (eller läraren via föräldern) fotar lektionsschemat och AI:n gör en digital kopia (tider, sal, lärare) som barnet kan söka i och skriva ut; bara föräldrar kan ändra schemat; efter skolan frågar husdjuret om det blev läxa (ärligt nej +2); husdjuret frågar också efter studiematerial till ämnen som saknar det, första materialet i ett ämne ger en silverkista. PLUGGA MED HUSDJURET 📚: husdjuret är hjälplärare och utgår från barnets böcker, glosor och läxor. Tre lägen: Förklara (förklarar och ställer en kontrollfråga), Förhör mig (en fråga i taget, var 5:e rätt svar = +8 ⭐ och svitdag, högst 2 gånger per dag, och plugg inför ett prov räknas som pluggdag mot provbossen) och Hjälp med uppgift (fota uppgiften, husdjuret leder steg för steg men säger aldrig svaret). Fler lägen: Prata om boken (frågor om läsläxan) och Tips på min text (fota sin text och få tips, husdjuret skriver inte om den), och i uppgiftsläget 'En till likadan' för att öva mer. Knappen finns under husdjuret och vid varje provboss. PENNUPPDRAG 🖊️ (det som ger MEST i hela spelet): barnet väljer ett av tre roliga skrivuppdrag (eller eget ämne), skriver FÖR HAND på papper och fotar, AI:n läser texten och husdjuret kommenterar den. Steg 1–6 (1–2 meningar, 3 meningar, 5 meningar, ett stycke, två stycken, en hel text), nytt steg efter 3 godkända. Godkänt ger 10+4×steg ⭐ (14–34), +5 för fin handstil och rätt punkter, pennsvit +2 per dag i rad (max +10), en silverkista (guldkista från steg 4), högst 2 per dag. Varje nytt steg ger en guldkista och en exklusiv sak som bara finns här (🖋️ Reservoarpennan, ✒️ Bläckstänk, 🦉 Skrivugglan, 📜 Pergamentet, 🎓 Författarmössan). Veckans penna: 5 godkända på en vecka = +40 ⭐ och guldkista. Samma foto eller text två gånger godkänns inte. Föräldrar kan underkänna. SKRIVVERKSTAD ✍️ (på startsidan under Ämnen): Punkt & tecken (sätt ut punkt, stor bokstav, ?, !, komma och talstreck i en text, 4 nivåer som går upp när det går bra, minst 70 % = +3 ⭐, 4 gånger per dag), Stycken (tryck där nytt stycke ska börja, +3 ⭐), Skriv fritt (egen text eller skrivuppgift, AI:n ger tips utan att skriva om texten, +6 ⭐ en gång per dag, förbättrad version +3 ⭐) och Handstil. Inne i skrivverkstaden finns ÖVA HANDSTIL: Spåra prickade bokstäver/siffror/ord på skrivlinjer (appen räknar poäng, minst 60 p = +2 ⭐, högst 8 gånger per dag), Skriv själv (AI:n bedömer formen, höjden och mellanrummen, +5 ⭐ en gång per dag) eller Fota papper. Bokstäver AI:n tycker man ska öva på kommer först. MER: 📸 Fota det rättade provet (AI:n läser rättningen, felen blir svaga punkter, +5 ⭐). 🎒 Packlista för nästa skoldag (bocka av allt = +2 ⭐). 🤝 Förhör ditt syskon på glosor (+5 ⭐, +3 om godkänt, 3 per dag). 📖 Läsflyt: läs en fotad sida högt, ord per minut (+3 ⭐ per dag). 🔢 Mattemonster: så många rätt som möjligt på 60 s (minst 10 rätt +3 ⭐ per dag, nytt rekord +5). 💛 Hur känns skolan? (mån, ons, fre). 🔤 Läsa-lätt-läge i menyn: större text och uppläsning. SNAKE 🐍: ett husdjur som äter mardrömmar på natten och gör ×1,5 skada mot monstren i Sömnträsket och Spökslottet. PLUGGPLAN 📅: för varje prov svarar barnet på några frågor (provtyp, vad som ingår, vilka områden man kan/är osäker på, minuter per dag, vilka dagar, mål, hur man pluggar bäst) och AI:n gör en personlig plan dag för dag som lär sig av tidigare planer. Varje klar del +3 ⭐ (högst 3 per dag) och en pluggdag mot provbossen. Missade delar gör inget, man kan göra om planen. ÖVNINGSPROV 🧪: AI:n gör ett prov på materialet, klart prov +10 ⭐ (en gång per dag) och pluggdag. SVAGA PUNKTER 🔁: fel svar i förhör och övningsprov kommer tillbaka efter 1, 3 och 7 dagar tills de sitter. DAGENS LÄXLISTA 📋: på startsidan, vad man ska göra idag i en bra ordning och ungefär hur lång tid det tar. MEDALJER 🏅 +25 var. Var 100:e merit = ny nivå. HJÄRNGYMPA 🧠: tre korta hjärnspel per dag, alla tre klara +10 ⭐ och svitdag; sedan fritt spel utan stjärnor. DET JAG GILLAR 💡: Lästal (hälften rätt +3 ⭐) och Läs och svara (minst 2 rätt och godkänt skrivsvar +3 ⭐), en gång per dag var. SKRIVKRAVET ✍️: har man inte gjort en skrivövning (Pennuppdrag eller Skrivverkstaden) på 4 dagar sparas stjärnorna från Hjärngympan och Det jag gillar som väntande, och man får dem direkt när man har skrivit. FOTA BÖCKER 📸: fotar man minst 10 nya sidor själv frågar appen mamma eller pappa om lön, 1 ⭐ per 2 sidor (max 50 per bok), stjärnorna kommer när en förälder har godkänt. LÄXOR SOM EN FÖRÄLDER GODKÄNNER (högläsning, läxboken, läsläxa i en bok som inte finns i appen, övning på papper): stjärnorna kommer när mamma eller pappa har godkänt. DAGENS GÅTA: gissningen sparas när man skriver, svaret och ev. stjärnor kommer när man öppnar svaret nästa dag; ett svar som inte står i facit men betyder samma sak räknas som rätt.
RUMMEN (i menyn under 'Rummen'): MATTERUMMET 🔢 samlar Gångertabellen, Uppställningar, Formler, Fråga om matte, Problemlösning, Mattemonster och Lästal. GÅNGERTABELLEN ✖️ steg för steg: steg 1 (1:an, 2:an, 10:an), 2 (3, 4, 5), 3 (6, 7), 4 (8, 9), 5 blandat, 6 mästare (även delat). Ett pass är 20 tal med tidsgräns som börjar på 6 s och blir kortare när det går bra (ner till 3 s). Minst 15 rätt = +3 ⭐ (en gång per dag), alla rätt i tid +2 ⭐, nytt steg +10 ⭐. Nästa steg öppnas när nästan alla tal sitter och minst 17 är rätt i tid. Det är okej att titta i hjälptabellen. En förälder kan byta steg. UPPSTÄLLNINGAR 🧮 i plus, minus, gånger och delat (fyra nivåer var, alla rätt låser upp nästa), med animerad steg-för-steg-förklaring som kan läsas upp 🔊; godkänd runda +3 ⭐ per dag. FORMLER 📐: formelsamling med övningar, +3 ⭐ per dag. FRÅGA OM MATTE: AI förklarar med egna exempel men löser aldrig läxan. PROBLEMLÖSNING 🧩: textuppgifter i fyra steg – förstå (klicka på viktiga tal), planera (välj strategi), lös (tips i tre nivåer, tre försök) och kontrollera. Nivå 1–5, tre bra i rad = nivå upp. Tre lösta per dag = +4 ⭐. LÄS- OCH SKRIVRUMMET 📖✍️: Läsflyt, Läs och svara, läsa-lätt-läge, Pennuppdrag, Skrivverkstad och Handstil. SPRÅKRUMMET 🌍, NO-RUMMET 🔬 och SO-RUMMET 🏛️: välj ett område (eller skriv eget) så gör AI:n en kort lektion med text, begrepp och frågor (i språk 8 ord med uppläsning). 2 av 3 rätt = +3 ⭐ per rum och dag. Har barnet prov inom 14 dagar i rummets ämnen visas provet överst och en lektion inför provet räknas som pluggdag mot provbossen. BEGREPPSKORT 🗂️ sparas och kommer tillbaka efter 1, 3, 7 och 14 dagar; missade hamnar i Svaga punkter. LÄR UT TILL HUSDJURET 🎓 i rummen: förklara (skriv eller prata) och husdjuret säger vad som var bra, +2 ⭐ per rum och dag. UTTAL 🎤: säg ordet och appen lyssnar (ger XP, högst 10 per dag). Varje rum har XP och nivåer; nivå 2, 4 och 6 ger exklusiva saker till Husdjurets rum. MIN KLOCKA ⏰ (menyn Mer): barnet väljer vad klockan i rummet visar – svit, läxor, husdjur, prov, gångertabell eller karta. STRIDEN SOM FILM 🎬: varje attack på kartan, i arenan, mot världsbossar och i lagstrider spelas som en kort film med kamera som zoomar och en egen miljö för varje värld. Husdjuren andas och rör sig, och varje sort anfaller på sitt sätt (hoppar, flyger, rullar, slingrar sig eller stampar). Varje attack har en egen animation: Bladvirvel och Blomsterstorm är virvelvindar, Blixt och Åskknall slår ner från himlen, Våg sveper över, Vattenstråle och Regnbågsstråle är strålar, Istapp, Lavaregn och Meteorregn faller ovanifrån, Isstorm är snöstorm, Bokstorm är flygande böcker. Den som träffas påverkas synligt: is fryser in den i ett isblock, eld sätter den i brand, blixt ger elchock, vatten gör den blöt, natur snärjer den med rankor och kraft gör den yr. Det är bara utseende och ändrar inga regler. Träff på svag punkt och det avgörande slaget visas i slowmotion. Husdjuret ser bestämt ut när det anfaller och grimaserar när det blir träffat, varje träff har en kort träffpaus och egna ljud (eld brusar, is splittras, åskan mullrar), och telefonen kan vibrera vid träff. Världsbossar vrålar innan striden, blir mörka och farliga när de anfaller och blir arga 💢 när de har lite liv kvar. Trycker man på skärmen hoppar man fram till menyn. KRAFTMÄTAREN ⚡: innan husdjuret anfaller på kartan (även mot världsbossar) glider en pil över en mätare. Trycker man när pilen är i det gula blir attacken 20 % starkare (BRA 💪), i det smala vita fältet 50 % starkare (FULL KRAFT ⚡). Missar man blir det vanlig kraft. BELÖNINGSSCENEN 🎁: när man klarar en nivå eller besegrar en världsboss dansar husdjuret, stjärnorna för nivån fylls i, stjärnpoängen räknas upp och en skattkista öppnas med det man fick (ny kompis, kort, ny värld). VÄRLDSBOSSARNAS SUPERATTACKER: varje världsboss har en egen attack: Glosmonstret Glosvirvel (bokstäver), Bläckbläckfisken Bläckvåg, Läxtrollet Stenras, Sömnzombien Sövande dimma (husdjuret somnar en stund), Robotkungen Laserögon, Glömskedraken Eldsflod, Slarvspöket Spökstorm och Tidshajen Tidsvirvel. Det är bara utseende, skadan räknas som vanligt. NYHETER 📣: när barnet öppnar appen och det har kommit något nytt sedan sist berättar husdjuret om nyheterna, en i taget, med en knapp ”Visa mig!” som tar barnet dit. Föräldrar får egna nyheter om var saker finns och kan se barnens nyheter med en knapp på föräldrasidan. SAGAN OM KUNSKAPSKRISTALLEN 📖: på äventyrskartan finns en saga som en serie med pratbubblor. Suddaren (en elak skugga som suddar ut allt man lär sig) slog sönder Kunskapskristallen i åtta bitar och gav dem till världsbossarna, som blev elaka av dem. Varje värld har fyra kapitel som låses upp när man kommer längre: ankomsten (med världens guide: Ugglan Ulla, Sköldpaddan Saga, Bocken Bruse, Grodan Gro, Musen Mekka, Salamandern Sixten, Katten Nattis, Klockmästarinnan Tilda), mitt i världen, mötet med bossen och kristallbiten när bossen är besegrad (bossen blir snäll). Efter alla åtta bitar blir kristallen hel och Suddaren krymper till ett litet suddgummi, men han kommer tillbaka när världarna börjar om. Ibland har bossen stulit ett av barnets egna glosord. Nya kapitel visas av sig själva på kartan; alla gamla finns i knappen 📖 Sagan om Kunskapskristallen. Avslöja inte vad som händer i kapitel som inte är upplåsta. KLAPPA HUSDJURET ❤️: trycker man på husdjuret blir det glatt och hjärtan flyger. När man har tjänat stjärnor sedan sist jublar det. DUCKA 🛡️: när monstret slår tillbaka kan man ducka. Standard är att trycka på DUCKA-knappen exakt när den gula ringen når husdjuret. Det är svårt med flit: bara exakt rätt ögonblick = ingen skada, nästan rätt = bara lite mindre skada. En förälder kan i stället välja att man duckar genom att svara rätt på en snabb fråga (en glosa eller ett gångertal, 5 sekunder): rätt svar = ingen skada. Man kan bara ducka en gång per motattack och inte mot världsbossar eller i arenan. FLERA HUSDJUR PÅ KARTAN: husdjur som bor på egna våningar i Husdjurets rum (och inte är ledsna) hjälper till i striderna på kartan med en extra träff på halva skadan; i arenan får laget lika många djur som man har våningar. Mot vänner i andra hem är det 1 mot 1.
HUSDJURET 🐾: växer av alla meriter: Ägg → Bebis (30) → Liten (150) → Stor (400) → Jätte (800) → Legend (1500). Blir hungrigt/ledset om man inte pluggar på ett par dagar. Man kan ha flera husdjur: ett nytt kostar 100 ⭐ och börjar som ägg, byte mellan egna djur är gratis. Bara det aktiva djuret växer, får XP och utvecklas, så varje djur blir unikt. Varje djur har egna attacker (med uppgraderingar), egen försvarsträning och egna kompisar, så ett nytt djur börjar om från början. Allt finns kvar när man byter tillbaka. Varje djur har ett element (🔥 eld, 🍃 natur, ⚡ blixt, 🌊 vatten, ❄️ is eller 💥 kraft): attacker av samma typ gör +25 % (💪), en typ passar dåligt och gör −25 % (😕). Eld-djur är dåliga på is, is- och vattendjur på eld, naturdjur på blixt, blixtdjur på vatten, kraftdjur på natur. Bra strategi: välj attacker som passar djuret OCH som monstren är svaga mot. STRIDSUPPSÄTTNING: i arenan och mot världsbossar får djuret bara använda 4 valda attacker (väljs i butiken, låses när bosstriden börjat). I ARENAN är varje djur svagt mot en attacktyp: eld-djur mot vatten, vatten mot blixt, blixt mot natur, natur mot eld, is mot kraft, kraft mot is – träff på svag punkt gör ×1,5. LADDATTACKER (🌀 Snabbladdning 200, 🌟 Stjärnsmäll 300, och ☀️ Solbrand/🌊 Tsunami/🌩️ Superåska/🌳 Urskogens vrede/🧊 Istiden 380 ⭐): kostar ingen ⚡ men en laddmätare måste fyllas med träffar (svag punkt laddar mest), bara 1–2 gånger per strid, bara i arenan och mot bossar, och tar en plats i uppsättningen. Med smart uppsättning kan ett svagare djur vinna. Sköldar, drycker, energi, hattar och andra saker delas mellan djuren. Från Liten utvecklas det efter vad man gör mest (glosrekord, läsläxor, alla rätt på förhör, många övningar, besegrade bossar) och får ett nytt utseende. Husdjuret har också XP-nivå (1–50): högre nivå ger mer ❤️ liv och +2 % skada per nivå. CP visar hur starkt det är.
HUSDJURSBUTIKEN 🛍️: hattar, bakgrunder, effekter, kompisar, attacker, sköldar, livdrycker och energi. Storleken påverkas inte av att man handlar. Kompisar kan ha en HEMLIG effekt (se reglerna).
ÄVENTYRSKARTAN 🗺️: världar med 10 nivåer var: Glosskogen, Bläckhavet, Trollberget, Sömnträsket, Robotfabriken, Drakvulkanen, Spökslottet, Tidshavet. Varje merit man tjänar gör skada på nivåns monster. Snabbt klarad nivå ger fler stjärnor. Var 10:e nivå är en världsboss: +50 ⭐ och en unik sak. Monstren är lika svåra som man brukar plugga, så alla har chans.
ATTACKER ⚔️: köps i butiken, kostar ⚡ energi. Man får 1 ⚡ per 25 ⭐ man tjänar (max 15 sparade), eller köper ⚡ för 20 ⭐ (max 5 per dag; ett godkänt pennuppdrag ger +3 ⚡ och låser upp 5 köp till, en skrivövning +1 ⚡ och 2 köp till). Varje monster är svagt mot en typ (🔥 eld, 🍃 natur, ⚡ blixt, 🌊 vatten, ❄️ is) och tar då DUBBEL skada. 💥 kraft är aldrig svaghet. Köpta attacker kan uppgraderas till nivå 5 (dyrare för varje nivå). Superattack bara 1 gång per vecka, Regnbågsstråle 1 gång per dag men alla är svaga mot den. Meteorregn: 3–6 meteorer. Blomsterstorm läker husdjuret. Lavaregn +50 % mot bossar. Flera attacker blir starkare av plugg samma dag/vecka (Blixt, Bladvirvel, Istapp, Vattenstråle, Bokstorm, Åskknall, Våg).
STRID ❤️: monstret slår tillbaka (missar ibland). 0 liv = husdjuret kan inte attackera. Liv tillbaka: 1 ❤️ per 3 ⭐ man tjänar, eller livdrycker (🧃 +20, 🧪 +50, 💖 fullt). Från värld 2, när husdjuret är minst Liten, har monstren egna attacker och bossarna slår oftare.
SKÖLDAR 🛡️: DEF minskar skadan (DEF 50 halverar). Monstren slår med sin världs typ (t.ex. 🔥 i Drakvulkanen, 🌊 i Bläckhavet, ❄️ i Sömnträsket), rätt typsköld tar halva skadan. Vissa sköldar blockerar, speglar eller läker.
VECKANS HÄNDELSE: varje vecka en ny twist, t.ex. Eldveckan (🔥 +50 %), Energiveckan (1 ⚡ per 18 ⭐), Bossveckan, Läkeveckan, Turveckan.
ARENAN 🏟️: husdjuret mot syskonets. Vinst 10 🏆, förlust 2. Försvarsträning hjälper när man blir utmanad. GLOSSTRID: svara på glosor för att slå monstret. GLOSDUELL/PLUGGSTUND: tävla eller plugga med syskonet. LAG: lagboss varje vecka, +40 till alla om den besegras.
LÄXPASSET 🎟️: varje merit ger XP, 30 nivåer med belöningar, börjar om varje månad.
VECKANS TÄVLING 🏆: man tävlar mot sig själv: del av sina egna läxor gjorda i tid + hur flitig man är jämfört med sina egna 4 senaste veckor. Perfekt vecka i rad ger bonus. Därför har yngre och äldre lika stor chans.
REGLER: det man gör utanför appen räknas när mamma eller pappa godkänt. Fusk lönar sig inte.
""".strip()


def lage(data: dict) -> str:
    """Barnets läge just nu, i korta rader."""
    rader = []
    s = meriter.sammanfattning(data)
    d = s.get("djur")
    rader.append(f"Meriter att handla för: {s['saldo']} ⭐. Tjänat totalt: {s['intjanat']}. Den här veckan: {s['veckan']}.")
    rader.append(f"Svit: {s['streak']} dagar ({'har pluggat idag' if s['streak_idag'] else 'har INTE pluggat idag än'}). Svitskydd: {s['skydd']}.")
    ik = s.get("ikapp")
    if ik:
        rader.append(f"JOBBA IKAPP JUST NU: barnet missade igår ({ik['missad']}), men sviten på {ik['svit']} dagar kan räddas idag. "
                     f"Barnet har tjänat {ik['p']} av {ik['mal']} ⭐ som räknas, {ik['mal'] - ik['p']} kvar. Imorgon är det för sent.")
    elif s.get("skydd_raddar"):
        rader.append(f"SVITSKYDDET räddar sviten på {s['skydd_raddar']} dagar så fort barnet gör något idag.")
    fs = svit_forslag(data)
    if fs:
        rader.append("FÖRSLAG SOM RÄDDAR/HÅLLER SVITEN IDAG (föreslå 2–3 av dessa när barnet frågar om sviten eller vad hen ska göra, "
                     "börja med det översta, säg ungefär hur lång tid det tar och hur många ⭐): " + " | ".join(fs) + ".")
    kvar = [x["text"] for x in s.get("utmaning") or [] if not x.get("klar")]
    if s.get("utmaning"):
        rader.append("Dagens utmaning: " + ("allt klart!" if not kvar else "kvar: " + ", ".join(kvar) + "."))
    if not d:
        rader.append("Husdjur: inget valt ännu.")
        return "\n".join(rader)
    dn = meriter.djur_niva(data)
    liv, mx = meriter.djur_liv(data)
    form = (d.get("form") or {}).get("namn")
    el = d.get("element") or {}
    if d.get("art") == "🐍":
        rader.append(f"Du är en orm (Snake) som ÄTER MARDRÖMMAR på natten, det är din superkraft. I natt åt du {meriter.mardrommar_i_natt(dt_util.now().date().isoformat())} mardrömmar. "
                     "Mot monstren i Sömnträsket och Spökslottet gör du ×1,5 skada eftersom de är mardrömmar.")
    rader.append(f"Element: {el.get('namn')}-djur, {meriter.TYPER.get(el.get('bra'), '')}-attacker +25 %, {meriter.TYPER.get(el.get('dalig'), '')}-attacker −25 %.")
    rader.append(f"Husdjur: {d.get('namn')} {d.get('art')}, {d.get('steg_namn')}{f' ({form})' if form else ''}, nivå {dn['niva']}, "
                 f"liv {liv}/{mx}, CP {meriter.djur_cp(data)}" + (f", {d['nasta'] - d['intjanat']} ⭐ kvar till nästa steg" if d.get("nasta") else "") + ".")
    if d.get("steg", 0) < 1:
        return "\n".join(rader)
    k = meriter.karta_status(data)
    mon = k["monster"]
    typ = lambda t: meriter.TYPER.get(t, t)  # noqa: E731
    rader.append(f"Kartan: nivå {k['niva']} i {mon['varld']['namn']}. Monster: {mon['ikon']} {mon['namn']}{' (VÄRLDSBOSS)' if mon.get('boss') else ''}, "
                 f"svagt mot {typ(mon['svag'])}, slår med {typ(k['slag'])}. Monstrets liv kvar: {k['hp'] - k['skada']} av {k['hp']}.")
    if k.get("mon_attacker"):
        rader.append("Monstrets attacker: " + ", ".join(f"{a['ikon']} {a['namn']}" for a in k["mon_attacker"]) + ".")
    rader.append(f"Energi: {k['energi']}/{k['energi_max']} ⚡ (1 ⚡ per {k['p_energi']} ⭐).")
    if liv <= 0:
        rader.append("Husdjuret är UTMATTAT (0 liv) och kan inte attackera förrän det fått liv tillbaka.")
    agda = [a for a in k["attacker"] if a["har"]]
    if agda:
        rader.append("Egna attacker (skada mot nuvarande monster): " + "; ".join(
            f"{a['ikon']} {a['namn']} nivå {a['lvl']}: {a['nu']} skada, kostar {a['energi']} ⚡{', SVAGHET' if a['svag'] else ''}{', passar djuret +25 %' if a['pass'] > 1 else ', passar inte djuret −25 %' if a['pass'] < 1 else ''}"
            f"{' – redan använd, går inte nu' if a['slut'] else ' – FÖR LITE ⚡ just nu' if a['energi'] > k['energi'] else ''}"
            for a in agda) + ".")
    else:
        rader.append("Egna attacker: inga ännu.")
    namn = {x["id"]: f"{x['ikon']} {x['namn']}" for x in k["attacker"]}
    rader.append("Stridsuppsättning (arena och bossar): " + (", ".join(namn[x] for x in k.get("uppsattning", []) if x in namn) or "tom")
                 + (" (låst under bosstriden)" if k.get("boss_las") else "") + ".")
    if k.get("ladd"):
        rader.append(f"Laddmätare mot bossen: {k['ladd']['p']}/{k['ladd']['max']}.")
    kan = [a for a in k["attacker"] if not a["har"] and a["steg"] <= d.get("steg", 0)]
    if kan:
        rader.append("Kan köpas: " + "; ".join(f"{a['ikon']} {a['namn']} ({typ(a['typ'])}{', passar +25 %' if a['pass'] > 1 else ', passar inte −25 %' if a['pass'] < 1 else ''}) {a['pris']} ⭐" for a in sorted(kan, key=lambda a: a["pris"])[:6]) + ".")
    dr = [f"{x['antal']} {x['ikon']}" for x in k["drycker"] if x["antal"]]
    rader.append("Drycker i ryggsäcken: " + (", ".join(dr) if dr else "inga") + f". DEF: {k['forsvar']['def']}.")
    h = meriter.vecko_handelse()
    rader.append(f"Veckans händelse: {h['ikon']} {h['namn']}: {h['info']}")
    for b in meriter.provboss_lista(data):
        if not b["vunnen"] and b["dagar_kvar"] >= 0:
            rader.append(f"Provboss {b['ikon']} {b['namn']} ({b['prov']}): provet om {b['dagar_kvar']} dagar, {b['pluggdagar']} pluggdagar, "
                         f"{b['skada']} % skadad, svag mot {typ(b['svag'])}" + (", slutstriden är öppen" if b["oppen"] else "") + ".")
    lekt = [x for x in data.get("lektioner") or [] if not x.get("ej")]
    if lekt:
        dagar = ["Mån", "Tis", "Ons", "Tor", "Fre"]
        rader.append("Lektionsschema: " + " | ".join(
            f"{dn}: " + ", ".join(f"{x.get('start') or '?'}–{x.get('slut') or '?'} {x['namn']}" + (f" (sal {x['sal']})" if x.get("sal") else "")
                                  + (f" ({x['info']})" if x.get("info") else "") for x in lekt if x.get("dag") == d)
            for d, dn in enumerate(dagar) if any(x.get("dag") == d for x in lekt)) + f". Idag är det {meriter.VECKODAGAR[dt_util.now().weekday()]}.")
    si = meriter.skolinfo(data)
    if si:
        rader.append("Från skolan (veckobrevet): " + "; ".join(
            (f"{'idag' if x['dagar'] == 0 else 'imorgon' if x['dagar'] == 1 else x['datum']}{' kl. ' + x['tid'] if x.get('tid') else ''}: " if x["dagar"] is not None else "kom ihåg: ") + x["text"]
            for x in si[:10]) + ".")
    kist = len(meriter._m(data).get("kistor", []))
    if kist:
        rader.append(f"Oöppnade kistor: {kist}.")
    return "\n".join(rader)


# ---------- hjälpläraren ----------
UPPDRAG_TYP = {"prov": "Prov", "las": "Läsläxa", "hogl": "Högläsning", "skriv": "Skrivläxa", "glosor": "Glosläxa"}


def forklaring(data: dict) -> str:
    """Det husdjuret behöver för att kunna förklara varför barnet fick (eller inte fick) stjärnor eller svit."""
    from datetime import date, timedelta
    m = meriter._m(data)
    idag = dt_util.now().date()
    rader = []
    logg = m.get("logg", [])[-15:]
    if logg:
        rader.append("SENASTE STJÄRNORNA (tid, antal, varför): " + "; ".join(f"{x['tid'][5:16].replace('T', ' ')} {x['p']:+d} {x['orsak']}" for x in logg) + ".")
    dagar = set(m.get("ovningsdagar", []))
    tva_v = [(idag - timedelta(days=i)) for i in range(13, -1, -1)]
    rader.append("PLUGGDAGAR SENASTE 14 DAGARNA (✓ = räknades för sviten): " + " ".join(f"{d.strftime('%d/%m')}{'✓' if d.isoformat() in dagar else '–'}" for d in tva_v)
                 + ". Sviten räknas när barnet gör läxarbete som ger en svitdag (övning, förhör, Glosrekord med minst 5 rätt, Plugga med husdjuret med 5 rätt, hjärngympa, pennuppdrag m.m.).")
    raddade = [d for d in m.get("ikapp_raddade", []) if d >= tva_v[0].isoformat()]
    skyddade = [d for d in m.get("skyddade", []) if d >= tva_v[0].isoformat()]
    if raddade:
        rader.append("DAGAR SOM RÄDDADES GENOM ATT JOBBA IKAPP DAGEN EFTER: " + ", ".join(raddade) + ".")
    if skyddade:
        rader.append("DAGAR SOM SVITSKYDDET RÄDDADE: " + ", ".join(skyddade) + ".")
    for x in (data.get("skrivkrav") or {}).get("vantar") or []:
        if x.get("dag") and x["dag"] not in dagar:
            rader.append(f"{x['dag']} RÄKNADES INTE FÖR SVITEN på grund av skrivkravet: barnet gjorde '{x['orsak']}', men har inte gjort någon skrivövning "
                         "på 4 dagar, så stjärnorna och svitdagen väntar. Gör barnet ett Pennuppdrag eller en övning i Skrivverkstaden räknas dagen i efterhand "
                         "och stjärnorna betalas ut.")
    vantar = []
    for a in data.get("amnen", []):
        for g in a.get("glosor", []):
            for d in g.get("papper_vantar", []):
                vantar.append(f"övning på papper i {g['namn']} ({d})")
        for b in a.get("bocker", []):
            if b.get("foto_vantar"):
                vantar.append(f"lön för {b['foto_vantar'].get('sidor')} fotade sidor i {b['namn']}")
            else:
                betalda = set(b.get("foto_betalda", []))
                nya = [f for f in b.get("barn_sidor", []) if f in b.get("sidor", []) and f not in betalda]
                if len(nya) >= meriter.FOTO_MIN_SIDOR:
                    rader.append(f"FOTON: {len(nya)} fotade sidor i {b['namn']} har inte fått lön än (ingen förälder har godkänt dem ännu).")
    for u in data.get("uppdrag", []):
        if u.get("vantar") and not u.get("klart"):
            vantar.append(f"{u['namn']} (läxan är gjord enligt barnet)")
        for d in u.get("dagar") or []:
            if d.get("status") == "vantar":
                vantar.append(f"högläsning {u['namn']} {d['datum']}")
            elif d.get("status") == "nej":
                rader.append(f"Högläsningen {u['namn']} {d['datum']} blev INTE godkänd av en förälder.")
    if vantar:
        rader.append("VÄNTAR PÅ ATT MAMMA ELLER PAPPA GODKÄNNER (stjärnorna kommer då): " + "; ".join(vantar[:8]) + ".")
    sk = (data.get("skrivkrav") or {}).get("vantar") or []
    if sk:
        rader.append(f"SKRIVKRAVET: {sum(x['p'] for x in sk)} ⭐ väntar ({', '.join(x['orsak'] for x in sk[:4])}). Barnet får dem när hen gör ett Pennuppdrag eller en övning i Skrivverkstaden.")
    h = m.get("hjalp") or {}
    if h.get("dag") == idag.isoformat() and h.get("ratt", 0) % 5:
        rader.append(f"PLUGGA MED HUSDJURET idag: {h.get('ratt', 0)} rätt. Var 5:e rätt ger +8 ⭐ och svitdag, så {5 - h.get('ratt', 0) % 5} rätt till behövs för nästa.")
    g = m.get("gator") or {}
    igar = (idag - timedelta(days=1)).isoformat()
    if igar in g and not g[igar].get("gissning"):
        rader.append("GÅTAN IGÅR: ingen gissning sparades, så den kunde inte ge stjärnor.")
    elif g.get(igar, {}).get("gissning") and not g[igar].get("visad"):
        rader.append("GÅTAN IGÅR: barnet har gissat men inte öppnat svaret än (stjärnorna kommer när svaret öppnas).")
    return "\n".join(rader)


def alder(data: dict) -> int | None:
    f = str(data.get("fodelsedag") or "")
    try:
        y, m, d = (int(x) for x in f[:10].split("-"))
    except ValueError:
        return None
    nu = dt_util.now().date()
    return nu.year - y - ((nu.month, nu.day) < (m, d))


def studiematerial(data: dict, amne: dict, u: dict | None, ebocker: dict, max_tecken: int = 7000) -> str:
    """Det barnet pluggar på, i korta rader: uppgiften, anteckningar, glosor och e-bokens sammanfattningar.
    ebocker: bok-id -> e-bokens cache (fil -> {"sidor": [...]})."""
    rader = [f"Ämne: {amne.get('namn')}."]
    if u:
        r = f"{UPPDRAG_TYP.get(u.get('typ'), 'Läxa')}: {u.get('namn')}"
        if u.get("datum"):
            r += f", datum {u['datum']}"
        if u.get("kapitel"):
            r += f", kapitel/område: {u['kapitel']}"
        if u.get("fran") or u.get("till"):
            r += f", sidor {u.get('fran') or '?'}–{u.get('till') or '?'}"
        rader.append(r + ".")
        sid = [f"s. {x.get('sidnr') or '?'}: {x.get('sammanfattning')}" for x in u.get("sidor") or [] if x.get("sammanfattning")]
        if sid:
            rader.append("Sidorna i läxan (sammanfattning): " + " | ".join(sid))
    upg = [x for x in amne.get("uppgifter") or [] if not x.get("klar")][-8:]
    if upg:
        rader.append("Uppgifter i ämnet: " + "; ".join(x["text"] + (f" (till {x['datum']})" if x.get("datum") else "") for x in upg))
    if (amne.get("anteckningar") or "").strip():
        rader.append("Anteckningar: " + amne["anteckningar"].strip()[:1500])
    glos = amne.get("glosor") or []
    if u and u.get("glosor"):
        glos = [g for g in glos if g.get("id") in u["glosor"]] or glos
    for g in glos[-3:]:
        par = [p for p in g.get("par") or [] if len(p) > 1 and str(p[0]).strip()][:40]
        if par:
            rader.append(f"Lista \"{g.get('namn')}\" ({g.get('typ') or 'glosor'}): " + "; ".join(f"{p[0]} = {p[1]}" for p in par))
    if not (u and u.get("sidor")):
        for b in amne.get("bocker") or []:
            cache = ebocker.get(b.get("id")) or {}
            sidor = [s for f in b.get("sidor", []) for s in cache.get(f, {}).get("sidor", [])]
            if u and (u.get("fran") or u.get("kapitel")):
                fran, till = str(u.get("fran") or ""), str(u.get("till") or "")
                if fran.isdigit():
                    sidor = [s for s in sidor if str(s.get("sidnummer") or "").isdigit() and int(fran) <= int(s["sidnummer"]) <= int(till or fran)] or sidor
            kap, ut = None, []
            for s in sidor:
                if s.get("kapitel"):
                    kap = s["kapitel"]
                    ut.append(f"[{kap}]")
                if s.get("sammanfattning"):
                    ut.append(f"s. {s.get('sidnummer') or '?'}: {s['sammanfattning']}")
            if ut:
                rader.append(f"Boken \"{b.get('namn')}\" (sammanfattningar, inte bokens text): " + " ".join(ut))
    text = "\n".join(rader)
    return text[:max_tecken] + (" …" if len(text) > max_tecken else "")


def svit_forslag(data: dict) -> list[str]:
    """Konkreta, snabba saker som räknas för sviten idag (snabbaste först). Tom lista om sviten redan är klar idag."""
    from . import hjarngympa, plugg, skrivkrav  # noqa: PLC0415
    s = meriter.sammanfattning(data)
    if s["streak_idag"] and not s.get("ikapp"):
        return []
    ut = []
    m = meriter._m(data)
    idag = dt_util.now().date().isoformat()
    skriv_ok = skrivkrav.ok(data)
    vantar = sum(x["p"] for x in (data.get("skrivkrav") or {}).get("vantar") or [])
    if not skriv_ok:
        ut.append("✍️ Skrivverkstaden: Punkt & tecken (ca 3 min, +3 ⭐). Måste göras först, annars räknas varken Hjärngympan eller Det jag gillar"
                  + (f", och då betalas också {vantar} väntande ⭐ ut" if vantar else ""))
    for r in [r for r in plugg.dagens_lista(data)["rader"] if not r["text"].startswith("Gör en pluggplan")][:3]:  # att göra planen räknas inte
        ut.append(f"{r['ikon']} {r['text']} (ca {r['min']} min)")
    glosor = [g for a in data.get("amnen", []) for g in a.get("glosor", []) if len(g.get("par", [])) >= 4]
    if glosor:
        ut.append(f"⚡ Glosrekord i {glosor[-1].get('namn', 'en glosläxa')} med minst 5 rätt (1 min)")
        ut.append(f"✏️ Öva hela glosläxan {glosor[-1].get('namn', '')} (ca 5 min, +5 ⭐, alla rätt +5 extra)".replace("  ", " "))
    h = m.get("hjalp") or {}
    ratt = h.get("ratt", 0) if h.get("dag") == idag else 0
    ut.append(f"📚 Plugga med husdjuret, Förhör mig: 5 rätt svar (ca 5 min, +8 ⭐)" + (f", du har redan {ratt % 5} rätt" if ratt % 5 else ""))
    if skriv_ok and not hjarngympa.status(data, "").get("klar"):
        ut.append("🧠 Dagens hjärngympa, alla tre spelen (ca 5 min, +10 ⭐)")
    if skriv_ok:
        ut.append("✍️ Skrivverkstaden: Punkt & tecken (ca 3 min, +3 ⭐)")
    if (data.get("penna") or {}) is not None:
        ut.append("🖊️ Pennuppdrag: skriv för hand och fota (ca 10 min, 14–34 ⭐, ger mest)")
    if s.get("ikapp"):
        ik = s["ikapp"]
        ut.insert(0, f"För att jobba ikapp behövs {ik['mal'] - ik['p']} ⭐ till idag. Bäst: 🖊️ Pennuppdrag (14–34 ⭐) eller flera övningar efter varandra")
    seen, rena = set(), []
    for x in ut:
        if x not in seen:
            seen.add(x)
            rena.append(x)
    return rena[:7]
