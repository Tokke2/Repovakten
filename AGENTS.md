# AGENTS.md – hårda regler för Repovakten

Reglerna nedan är **hårda** och gäller alltid – i varje chatt och session,
även efter byte av chatt. När användaren skriver `hård regel` eller `regel`
skrivs regeln in här omedelbart.

## Utvecklingsflöde

1. **En enda branch.** Repot ska ha exakt en branch (standardbranchen).
   Allt arbete sker där – även efter byte av chatt.
2. **Aldrig mot `main`.** Jobba aldrig mot `main` – endast mot
   standardbranchen, särskilt vid appuppdateringar. `main` får inte
   användas, slås ihop med eller pushas till.
3. **Aldrig merge eller PR.** Inga pull requests, inga merge-operationer.
4. **Releasen uppdateras alltid vid kodförändring** och markeras som
   **Latest**. Appen jämför filer via uppdateringen (filrapport med
   SHA-256 per fil före varje ändring).
5. **Ingen versionshöjning** – inte förrän användaren uttryckligen säger
   till. Releasen ligger kvar på v0.0.1 tills dess.

## Kommunikation

6. **Förslag skrivs alltid i chatten.** Listor med förslag (t.ex.
   "förslag som konkurrenterna saknar") presenteras direkt i chattsvar –
   aldrig bara i en fil.
7. **10-meddelanderegeln.** Efter 10 chatmeddelanden visas en ny lista med
   10 **nya** förslag (aldrig återbrukade) – alltid i chatten.
8. **Nya regler skrivs till GitHub.** Skriver användaren `hård regel`
   eller `regel` läggs regeln till i den här filen och pushas.

## Produktregler

- **Svenskt gränssnitt** i hela appen.
- **Platta, rena appmappar**: `<rot>/<Appnamn>/` – inga onödiga
  undermappar, inga versionsnummer i mappnamn.
- **Loggmappen** är en undermapp till appmappen (aldrig global
  konfigkatalog). Loggningen är avancerad med stabila felkoder.
- **Release-arkiv**: endast aktiva filer (rena `.py`-filer +
  startskript) – aldrig cachar, loggar eller dokumentation.
- **Nedladdad kod körs aldrig automatiskt.** Allt förklaras i
  filrapporten före varje ändring.
- **Swish-numret aldrig i klartext** (bara QR). Inga påhittade siffror
  eller statistik. Ingen `confirm()`/`alert()` i webbinnehåll.
- **Skarp gränssnitt – aldrig grumlig.** DPI-medveten start, ikoner i
  flera upplösningar, tydlig text/font/bild/kolumner.
- **Allt anpassar sig efter skärmen** – fönster, dialoger, layout.
  Fönstret startar i **maxhöjd** med anpassad bredd; minst möjlig scroll,
  allt synligt.
- **Backup efter uppdatering:** gamla appkopior tas bort när
  uppdateringen lyckats (verifierad). Användardata (`storage/`, extra
  filer) bevaras **alltid**.
- **Loggar:** gårdagens loggar arkiveras, arkiv raderas efter **7
  dagar**. Det finns en komplett app-logg (`repovakten.log`) och en
  fel-logg (`fel.log`) som bara innehåller **aktiva fel** – när ett fel
  är åtgärdat tas det bort ur fel-loggen (automatiskt eller via
  Inställningar → Loggar).
- **Auto-uppdatering 00:00** varje dag om det finns någon uppdatering –
  följt av **automatisk omstart och start** efter alla uppdateringar.
- **Inga terminalfönster** – varken vid start eller skanning. Processer
  startas alltid dolda/minimerade (pythonw, CREATE_NO_WINDOW).
- **Profilflik i inställningar** för att skapa profiler – endast för
  appar som använder profiler. Valet "ruta" (från ttk-versionens
  projektskapare) visas endast för appar som hade det.
- **Sortera och flytta kolumner** ska gå i tabellen.
- **Uppdateringar ska vara säkra:** hash-verifiering av paket och
  installerade filer, backup/rollback vid fel, och backupen städas först
  när allt är verifierat.
- **Logotypen används överallt** och ska vara skarp. Vektorn för tryck
  (`assets/logo.svg`) ska vara **redigerbar**. Nya, bättre ikoner i samma
  formspråk.
- **Minne, hastighet, energi:** städa temporära filer, släpp
  bakgrundsarbetare, batcha omritningar, energisnåla timers.
