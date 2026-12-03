# Silent Reentry für CoilShift

Experimentelles SDK-1.0-Paket: ein Shellskript, das als CoilShift-Dienst im
Auto läuft. Im Feed heißt es „Silent Reentry“
(`com.appenetic.silent-reentry`). alpha.1 ist nur der Rahmen: Der Dienst
meldet „No script yet“ und endet, am Auto ändert sich nichts.

## Wo das Skript hinkommt

1. **`hooks/reentry.sh`**, zwischen `SILENT_REENTRY_SCRIPT ANFANG` und
   `SILENT_REENTRY_SCRIPT ENDE`. Dein Skript ersetzt dort die
   Platzhalterzeile mit `csdk_status`. Die Zeilen davor und danach bleiben.
2. **`hooks/remove.sh`**, zwischen `SILENT_REENTRY_CLEANUP ANFANG` und
   `SILENT_REENTRY_CLEANUP ENDE`, nur wenn das Skript am Auto etwas
   verändert: Das Deinstallieren nimmt es dort zurück. Jeder Schritt endet mit
   `|| :`, damit das Deinstallieren durchgeht.
3. **`coilshift.json`**:
   - `version`: eine höhere Alpha, also `0.1.0-alpha.2`. Das Auto bietet nur
     eine höhere Version an.
   - `capabilities`: was das Skript darf. `service` steht schon drin. Liest
     es DataValues über die API (`GET /v1/dv/…`), kommt `dv.read` dazu;
     schreibt es einen, `dv.write:<Name>`.
   - `summary`: was das Paket tut, auf Englisch, höchstens 279 Bytes. Sonst
     lehnt CoilShift den ganzen Feed ab.

## Was das Skript beachten muss

- Bash 3.2 und BusyBox: kein `declare -A`, kein `date +%N`.
- Umgebung: `CSDK_PACKAGE_DIR` ist das Paket (nicht ausführbar; Programme
  vorher nach `CSDK_RUN` kopieren), `CSDK_RUN` ist tmpfs, `CSDK_STATE` liegt
  auf dem Flash und übersteht einen Neustart. `CSDK_API_SOCKET` und
  `CSDK_TOKEN` gehören zur API.
- Hilfen aus `lib/reentry.sh`:
  - `csdk_api METHODE PFAD [JSON]`: ein Aufruf an die API.
  - `csdk_status ZUSTAND TEXT`: der Status in der CoilShift-App. Er geht nur
    raus, wenn er sich ändert, denn jeder Aufruf schreibt die ganze
    Zustandsdatei des Daemons neu.
  - `csdk_outdated`: Ein Update hat eine neue Version gebracht.
- In einer Schleife: pro Durchlauf `csdk_outdated && exit 3`, und im
  Leerlauf mindestens 1 s schlafen.
- Den Flash schonen ([AGENTS.md](../../AGENTS.md)): nach `CSDK_STATE` nur
  schreiben, wenn sich die Bytes ändern; Caches und Logs nach `CSDK_RUN`. Was
  das Skript ausgibt, landet im Log des Dienstes auf dem Flash: Ereignisse
  ausgeben, keine Takte.

## Wie der Dienst läuft

CoilShift startet `hooks/reentry.sh` mit jedem Start des Autos und nach
jedem Update. Endet das Skript mit 0, bleibt der Dienst bis zum nächsten
Start aus. Mit jedem anderen Code startet CoilShift ihn nach 2 bis 60 s neu.

## Veröffentlichen

Version erhöhen, dann:

```
python3 tools/build.py
python3 -m unittest discover -s tests
```

`packages/silent-reentry/`, `repository/index.json` und das neue Archiv in
`repository/pool/` committen und nach `main` pushen. Der Feed
`https://appenetic.github.io/cs-extensions/index.json` zeigt die neue
Version nach wenigen Minuten, `https://cs.appenetic.de/index.json` bis zu
5 Minuten später.
