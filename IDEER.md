# Repovakten – 50 förslag som gör den bättre än konkurrenterna

Konkurrenterna (Winget, Scoop, Chocolatey, GitHub Desktop m.fl.) installerar
*pålitligt* men visar aldrig *vad som faktiskt händer med filerna*. Repovaktens
kärna – filjämförelse med SHA-256, adminspärr per repo-ID och backup före varje
ändring – är redan annorlunda. Förslagen nedan bygger vidare på just det.
Varje förslag anger **vad**, **varför det slår konkurrenterna** och en grov
**insats** (S = liten, M = medel, L = stor).

---

## Säkerhet & förtroende

### 1. Verifiera nedladdningen mot GitHubs digest
GitHubs API returnerar SHA-256 för varje release-tillgång. Jämför den
nedladdade filens hash mot API:ts värde *innan* uppackning – en korrupt eller
manipulerad nedladdning avvisas direkt.
**Varför:** Winget/Scoop kontrollerar hash mot sitt eget index, inte mot
källan. Repovakten verifierar mot GitHub själv – noll förtroende behövs för
tredjepartsindex. **Insats: S** (API-fältet finns redan i `ReleaseAsset`).

### 2. Proveniensmärkning (SLSA/attestations)
Visa om releasen byggdes av GitHub Actions med build-attestation, och varna
om den laddades upp manuellt. En liten ikon i katalogen räcker.
**Varför:** Ingen konsumenthanterare visar detta i dag. Det gör "var kom
den här binären ifrån?" till en en-sekundersfråga. **Insats: M**.

### 3. Permanent installationslogg (audit trail)
Varje installation, uppdatering, spärr och avspärrning loggas med tidpunkt,
version, filantal och backup-sökväg – sökbart i en egen vy.
**Varför:** När något går fel kan användaren svara på "vad hände i tisdags?"
utan att gräva i mappar. **Insats: S** (loggfil + enkel tabell).

### 4. Skadad-installation-detektor
Bakgrundskontroll som hash:ar installerade filer och flaggar saknade/ändrade
filer med förslaget "Reparera" (installera om samma version).
**Varför:** Konkurrenterna upptäcker aldrig att en app tyst korrumperats.
Repovakten kan, eftersom manifestet redan finns. **Insats: M**.

### 5. Spärrhistorik med orsak
Visa vem som spärrade vad, när och varför (orsaken finns redan i `BlockRule`).
**Varför:** Adminspärren blir granskningsbar – viktigt i familje- och
företagsmiljöer där flera personer delar datorn. **Insats: S**.

---

## Uppdateringar

### 6. Systemtray + notiser
Tray-ikon med antal väntande uppdateringar och valfria inbyggda notiser när
en ny stabil release dyker upp.
**Varför:** Användaren behöver aldrig öppna appen för att veta att något
hänt. **Insats: M**.

### 7. "Uppdatera allt"
En knapp som uppdaterar alla installerade appar med nya stabila releaser –
med samma filrapport och backup per app.
**Varför:** Det är den enskilt mest efterfrågade funktionen i alla
pakethanterare, men här med full transparens per app. **Insats: M**.

### 8. Pinnade versioner
Lås en app till en specifik version ("installera aldrig nyare än v1.2.0").
**Varför:** Skyddar mot en dålig release utan att behöva spärra hela appen.
**Insats: S**.

### 9. Beta-kanal per app
Valfri per-repo inställning att också räkna pre-releaser som uppdateringar.
**Varför:** Utvecklare och testare slipper hämta pre-releaser manuellt.
**Insats: S** (`select_latest_any` finns redan).

### 10. Återställ-knapp per version
Från uppdateringshistoriken: "Återställ till v1.2.0" – installerar om den
tidigare releasen från GitHub (inte bara från lokal backup).
**Varför:** "Uppdateringen pajade något" blir en 30-sekundersåtgärd i stället
för en supportärende. **Insats: M**.

---

## Installation & format

### 11. Fler paketformat
Utöver ZIP: `.tar.gz`, `.7z`, enskilda körbara filer samt – med tydlig
användarbekräftelse – MSI/EXE-installerare (Windows) och dmg/pkg (macOS).
**Varför:** Många projekt distribuerar bara så. Repovakten blir den enda
hanteraren som hanterar *alla* GitHub-utgåvor, inte bara de som råkar vara ZIP.
**Insats: L** (format för format).

### 12. Återställ från lokal backup
Backup-katalogen får en vy: välj en backup och återställ den direkt, även om
repot försvunnit från GitHub.
**Varför:** Backupen är värdelös om den inte går att använda. **Insats: M**.

### 13. Portabelt läge
Kör helt från en mapp (USB-minne): tillstånd, appar och backuppar på samma
ställe. Miljövariablerna `REPOVAKTEN_HOME`/`REPOVAKTEN_APPS` finns redan.
**Varför:** Fungerar på lånedatorer och i klassrum utan installation.
**Insats: S**.

### 14. Exportera/importera konfiguration
JSON-export av konton, spärrar och bevarade sökvägar – import på en annan
dator återställer allt.
**Varför:** Nya datorn = tio minuters klickande i dag. Med export: en fil.
**Insats: S**.

### 15. Kommandoradsläge (CLI)
`repovakten sync`, `repovakten install Tokke2/Appen`, `repovakten block …` –
samma kärna, inget GUI. Möjliggör skript och SSH-fjärradministration.
**Varför:** Konkurrenterna har CLI men inget av dem visar filrapporter.
**Insats: M** (kärnan är redan GUI-fri).

---

## Katalog & upptäckt

### 16. Sök och filter
Söktext plus filter: språk, status (klar/spärrad/saknar release), installerad
eller ej.
**Varför:** Med 20+ repon per konto blir listan ohanterlig utan filter.
**Insats: S**.

### 17. Favoriter och grupper
Stjärnmärk appar och gruppera dem ("Jobb", "Spel", "Verktyg").
**Varför:** Personlig katalog i stället för en platt lista. **Insats: S**.

### 18. Repo-detaljvy med README
Klicka en app för att se beskrivning, licens, senaste commit och README
renderad (markdown) innan du bestämmer dig.
**Varför:** Man installerar inte blint – man läser först. **Insats: M**.

### 19. Release notes i filrapporten
Visa GitHub-releasens anteckningar i godkännandedialogen, ovanför filistan.
**Varför:** "Vad ändrades i v1.3.0?" besvaras där beslutet fattas.
**Insats: S** (fältet finns i API-svaret).

### 20. Organisationer och privata repon
Bevaka hela GitHub-organisationer, inte bara användare. Privata repon via
token (se #21).
**Varför:** Företag och skolor har sina appar i organisationer.
**Insats: M**.

---

## Autentisering & API

### 21. Personlig access-token (PAT)
Valfri token med enbart läsrättigheter: högre API-kvot (5 000 anrop/timme)
och privata repon. Lagras i OS:ets nyckelring, aldrig i `state.json`.
**Varför:** Utan token tar synken slut på kvoten vid många konton.
**Insats: M**.

### 22. API-kvot i gränssnittet
Visa återstående GitHub-kvot och pausa synk elegant vid slut (med
återupptagningsbar tid).
**Varför:** Användaren ser *varför* synken väntar i stället för ett fel.
**Insats: S**.

---

## Användbarhet

### 23. Mörkt läge
Följ systemets tema automatiskt (Qt stöder detta inbyggt).
**Varför:** Förväntat av varje modern desktopapp. **Insats: S**.

### 24. Svenska + engelska
Språkval i inställningar, svenska som standard. All text är redan centraliserad
i `ui/status.py` och dialogerna.
**Varför:** Öppnar upp för internationella användare utan att tappa svenskan.
**Insats: M** (översättningsarbete, inte kod).

### 25. Genvägar till installerade appar
Skapa genvägar i Windows Startmeny, macOS Program-mapp och Linux
`.desktop`-filer – med val per app.
**Varför:** En installerad app som inte syns i menyn känns inte installerad.
Det är steget från "hanterare" till "ersätter appbutiken". **Insats: M**.

---

## Rekommenderad ordning

Först de billiga förtroendeförbättringarna (**1, 3, 5, 8, 19, 22**), sedan
det som märks varje dag (**6, 7, 16, 23, 25**), och sist de stora
format- och integrationslyften (**11, 18, 20, 21**). Varje steg är
oberoende och kan levereras för sig.

---

# Del 2 – 25 nya förslag: efterfrågade av användare, saknas hos konkurrenterna

Winget, Scoop, Chocolatey och AppInstaller gör sitt jobb – men fråga en
riktig användare vad de saknar, och svaren handlar om *trygghet*, *kontroll*
och *förståelse*. De 25 förslagen nedan bygger på sådana efterfrågningar och
är saker konkurrenterna antingen saknar helt eller gömt i kommandorader.
Formatet är detsamma: **vad**, **varför det efterfrågas och saknas** och en
grov **insats** (S = liten, M = medel, L = stor).

## Trygghet & transparens (forts.)

### 26. Kvitto per installation
Varje installation och uppdatering kan exporteras som ett **kvitto**:
app, version, tid, källa (repo + release), SHA-256 per fil och
installationsmapp – som text eller PDF.
**Varför:** Företag och föräldrar efterfrågar "vad har jag installerat, från
var, och när?" Winget loggar – men inget kvitto går att skriva ut och lämna
till IT. **Insats: S** (all data finns i manifestet).

### 27. Granskningsläge (torrkörning)
En knapp "Vad skulle hända?" som visar filrapporten, backupplatsen och
spärrstatusen **utan att installera** – för den som vill kolla en gång till.
**Varför:** Användare är rädda för "svart låda"-uppdateringar. Ingen
konkurrent låter dig förhandstitta exakt. **Insats: S** (samma kod vänder på
ett flagg).

### 28. Manipulationslarm
Vid appstart jämförs installerade appar mot sitt manifest – filer som ändrats
eller tagits bort *efter* installationen lyfts fram ("2 filer ändrade sedan
installationen – kan vara skadlig kod eller din egen ändring").
**Varför:** Det är precis så här man upptäcker att något hackat en fil.
Ingen konkurrent kollar filerna efteråt. **Insats: M** (hash finns redan).

### 29. Säkerhetspoäng per app
Ett litet betyg per repo: verifierad nedladdning (digest), HTTPS, aktiva
releaser, signat källkod, när senaste releasen kom. Visas i katalogen som
en enkel skala.
**Varför:** "Kan jag lita på den här appen?" är användares vanligaste fråga.
Store-konkurrenter visar betyg från främlingar – här blir det mätbara fakta.
**Insats: M**.

### 30. Ångra senaste ändring med ett klick
Direkt efter en installation visas "Ångra" – en klick återställer den gamla
kopian (eller tar bort appen om den var ny). Backupen finns redan.
**Varför:** "Ojdå, fel version"-känslan är vardag hos konkurrenterna. Här blir
det en knapp. **Insats: S** (rollback-pipelinen finns).

## Uppdateringar som passar livet

### 31. Schemalagda uppdateringar
Välj "Uppdatera inatt kl 03" eller "varje söndag morgon" per app eller
globalt – Repovakten jobbar när datorn inte gör det.
**Varför:** Kontor och familjer efterfrågar "inte mitt i arbetet". Winget har
en schemaläggare bakom PowerShell-gränssnittet – ingen GUI-konkurrent har det
öppet. **Insats: M**.

### 32. Patch-policy
Regel per app: "små uppdateringar (1.2.3 → 1.2.4) godkänns automatiskt,
större frågar alltid". Tydligt markerat i katalogen vilket läge varje app har.
**Varför:** Användare vill ha automatik *med* kontroll. Konkurrenterna är
antingen alltid-manuellt eller alltid-automatiskt. **Insats: S**.

### 33. Vad ändrades? – diff av textfiler
För textfiler i filrapporten: klicka på en ändrad fil och se skillnaden
rader för rader (konfigurationer, skript, README).
**Varför:** "Vad uppdaterades egentligen?" är den vanligaste klagomålstexten
i forumen. Inget paketverktyg visar innehållet. **Insats: M**.

### 34. Förfallolarm och underhållssignal
Katalogen markerar appar som saknar nya releaser på länge ("senast för 120
dagar sedan") och appar vars releasrytm dött – så du vet vilka som riskerar
att bli otrygga.
**Varför:** Användare efterfrågar "är appen fortfarande levande?".
Konkurrenterna bryr sig inte om *underhåll*, bara om versioner. **Insats: S**.

### 35. Varningsflagga när appen körs
Innan filer ersätts kontrolleras om appen körs (öppen process mot
installationsmappen) – i så fall frågas det eller skjuts uppdateringen upp.
**Varför:** "Uppdateringen söndrade appen för den kördes" är ett klassiskt
supportärende. Ingen konkurrent kollar. **Insats: M**.

## Installation & format (forts.)

### 36. Installera från lokal ZIP (dra-och-släpp)
Dra in en valfri ZIP-fil i fönstret – samma filrapport, backup och
manifestregistrering som för releaser från GitHub.
**Varför:** Användare har ZIP:ar från mejl, USB-minnen och interna servrar.
Konkurrenternas GUI:er tar bara emot sina egna paketformat. **Insats: S**
(pipelinen är byggd för exakt detta).

### 37. Egna appar utanför GitHub
Registrera en app manuellt: namn + valfri HTTPS-länk till ett ZIP-paket.
Appen får samma uppdaterings- och säkerhetsflöde som GitHub-apparna.
**Varför:** Mycket bra program finns bara på hemsidor. Winget/Scoop kräver att
någon paketerat dem – här gör du det själv på en minut. **Insats: M**.

### 38. Beroenden och systemkrav per app
Märk appen med "kräver Windows 11", "bäst med Python 3.11+", "fungerar
tillsammans med X". Visas i filrapporten innan du installerar.
**Varför:** Användare efterfrågar "kommer det här att fungera på min dator?".
Konkurrenterna antar att du redan vet. **Insats: S** (fält i katalogen).

### 39. Avinstallera med transparens
Högerklicka en app → "Avinstallera". Filrapport visar vad som tas bort,
vad som sparas (`storage/` alltid), och en backup skapas först – allt
återbart.
**Varför:** Efterfrågan finns redan i Repovakten själv: appen kan installera
och uppdatera men inte ta bort. Konkurrenternas avinstallationer raderar
i smyg. **Insats: M** (backup/rollback finns – logiken vänder på installation).

### 40. Per-app regel: portabel eller fast installation
Vissa appar hör hemma i appmappen, andra vill ligga i `AppData` eller i
`Program`. Välj placering per app – med samma transparens oavsett.
**Varför:** "Vissa appar måste vara portabla" är en återkommande efterfrågan.
Konkurrenterna väljer åt dig. **Insats: S** (installationsroten är redan
flexibel per app).

## Katalog & översikt (forts.)

### 41. Aktivitetsflöde – vad har hänt?
Ett flöde överst i katalogen: "Idag 09:12 uppdaterades FotoFix till 2.4.1",
"igår spärrades X". Loggen finns redan – här blir den läsbar.
**Varför:** Användare vill se *händelser*, inte rader i en loggfil.
Konkurrenterna har inget liknande i GUI:t. **Insats: S** (apploggen finns).

### 42. App-ikoner från GitHub
Hämta repots profilbild och visa den i katalogen – igenkänning på en blick.
**Varför:** "Allt ser ut som en Excel-tabell" är ett återkommande klagomål på
CLI-hanterare. Visuell igenkänning efterfrågas alltid. **Insats: S**
(API:t returnerar avatar-URL).

### 43. Disköversikt och backupstädning
Vy som visar hur mycket disk varje app och varje backup tar – och en
"städning"-knapp som behåller de N senaste backuperna och raderar resten
(alltid med förhandsvisning).
**Varför:** "Varför är hårddisken full?" hittar man i backupmapparna.
Konkurrenterna låter skräpet växa. **Insats: S**.

### 44. Inventeringsrapport (CSV/PDF)
Exportera hela beståndet: app, version, källa, SHA-256-manifest, mapp,
installationsdatum – till CSV eller PDF.
**Varför:** IT-avdelningar och småföretag efterfrågar "en lista på allt som
installerats". Winget kan dumpa JSON – ingen gör ett kvitto man kan lämna
vidare. **Insats: S**.

### 45. Starta appen från Repovakten
Knapp "Starta" på installerade appar (hittar startfilen/exe:en i appmappen).
Ingen uppdatering körs automatiskt – bara en genväg in i appen.
**Varför:** Användare vill ha *en* startpunkt för sina appar. Snabbvägen
efterfrågas i varje GUI-tråd om konkurrenterna. **Insats: S**.

## Robusthet & flöden

### 46. GitHub Enterprise och proxy
Stöd för anpassad API-ändpunkt (GitHub Enterprise, Gitea) och HTTP-proxy –
med token enligt samma miljövariabelsmodell som idag.
**Varför:** Företagsanvändare sitter bakom proxy och egna servrar. Det är
den vanligaste blockeraren för att införa paketverktyg på jobbet.
**Insats: M**.

### 47. Återuppta avbrutna nedladdningar
Bryts en stor nedladdning fortsätter den där den slutade i stället för att
börja om – med hash-koll på helheten i slutändan.
**Varför:** "99 % – nätverket föll" är den mest hatade upplevelsen.
De flesta konkurrenter börjar om från noll. **Insats: M**.

### 48. Fullt offline-läge för lokala åtgärder
Allt lokalt – backup, återställ, avinstallera, spärr, filrapporter mot
befintliga installationer – fungerar utan internet. Katalogen visar
"senast synkad" i stället för att klaga.
**Varför:** Resande, stängda nät och driftstörningar är vardag. Användare
efterfrågar "appen ska fungera även utan nät". **Insats: M**.

### 49. Felrapport med en knapp
Vid fel: "Skicka felrapport" samlar ihop felkoden, loggutdraget och
miljöinfo (utan persondata) och öppnar ett färdigifyllt issue på GitHub.
**Varför:** Användare orkar inte skriva felrapporter – och gör de det saknas
alltid loggarna. Med felkoderna som redan finns blir det en knapp.
**Insats: S**.

### 50. Förstakörningsguide
Vid första starten: lägg till konto → välj installationsmapp → första synken
→ "klart!". Tre steg med förklaringar i stället för ett tomt fönster.
**Varför:** "Jag förstod inte vad jag skulle göra" tappar användare direkt.
Winget/Scoop har ingen ensam startpunkt – här blir det en guidad start.
**Insats: S**.

## Rekommenderad ordning – del 2

Börja med det som ger trygghet direkt (**26, 27, 30, 49**) och det som syns
i katalogen (**34, 41, 42**), därefter vardagsflödena (**36, 39, 45**), och
sist de stora lyften (**37, 46, 48**). Precis som i del 1 är varje förslag
oberoende och kan levereras för sig.
