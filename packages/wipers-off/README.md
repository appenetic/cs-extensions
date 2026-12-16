# Wischer bleiben aus für CoilShift

Experimentelles SDK-1.0-Paket: Startet FSD (Supervised), stellt Tesla die
Scheibenwischer von Off auf Auto. Das Paket stellt sie gleich wieder auf Off.

- Das gilt für jeden FSD-Start, auch für den direkt aus P nach dem Einsteigen.
- Wählst du selbst Auto oder eine Stufe, bleibt das. Pro FSD-Start schaltet
  das Paket höchstens einmal zurück.
- Sitzt niemand auf dem Fahrersitz (Smart Summon), tut es nichts.
- Der Status in CoilShift ist Deutsch oder Englisch, je nach Sprache des
  Autos. Im Feed heißt das Paket „Wipers Stay Off“.

**Die Kehrseite:** Während FSD bleiben die Wischer dann auch bei Regen aus,
bis du sie einschaltest, so wie bei einer Fahrt ohne FSD.

## Was das Auto macht

Gemessen am 6. Dezember 2026 an einem Model Y (Juniper) mit AMD-MCU und
Firmware 2026.32.7: eine Fahrt mit vier FSD-Starts, die DataValues alle 0,25 s
über D-Bus gelesen.

- Die Wischer-Einstellung ist `GUI_wiperRequest` (Off, Auto, SlowIntermittent,
  FastIntermittent, SlowContinuous, FastContinuous). Das Auto speichert sie
  nicht: QtCar setzt sie beim Ausschalten auf Off.
- Mit jedem FSD-Start meldet der Autopilot-Rechner `DAS_overrideWiperSetting`
  = true. Stehen die Wischer dann auf Off, stellt QtCar sie auf Auto, 0,25 bis
  0,5 s neben dem Anstieg.
- Endet FSD und hat niemand die Wischer angefasst, stellt QtCar wieder Off.
  Stellt man während FSD selbst Off, bleibt das; QtCar schaltet nicht noch
  einmal um.
- Ohne FSD, beim Einsteigen und beim Rangieren, bleiben die Wischer auf Off.
- `VAPI_wiperStalk` meldet 0,8 bis 2,1 s nach der Einstellung, was die
  Wischersteuerung des Autos übernommen hat (Off, IntAutoLow und so weiter).

## Wie es funktioniert

- Der Dienst folgt `GUI_wiperRequest` und `DAS_overrideWiperSetting` über die
  Watches des CoilShift-Daemons. Der liefert jede Änderung etwa 1,6 s
  verspätet. Einen eigenen Timer hat der Dienst nicht.
- Kommen Off→Auto und der Anstieg des Override höchstens 5 s auseinander an,
  war es FSD. Dann öffnet der Dienst den System-D-Bus und prüft, dass jemand
  auf dem Fahrersitz sitzt (`VAPI_driverPresent`) und die Wischer noch auf
  Auto stehen.
- Er liest den Wert direkt davor noch einmal und setzt ihn nur, wenn er dann
  noch Auto ist, über Teslas Diagnose-Schnittstelle auf Off
  (`com.tesla.Debug.set_data_value`, wie Teslas eigenes Werkzeug `sdv`). Eine
  Stufe, die du inzwischen gewählt hast, bleibt so stehen. Seit CoilShift
  Release 65 nimmt CoilShift nur noch Schreibaufrufe ohne Bedingung an; das
  Manifest meldet jeden D-Bus-Aufruf und das Schreibrecht für
  `GUI_wiperRequest` an.
- Danach liest er 4 s lang `VAPI_wiperStalk`. Meldet die Wischersteuerung
  Off, ist das Off angekommen. QtCarServers eigene Kopie von
  `GUI_wiperRequest` zeigt nach dem Schreiben immer Off, auch wenn es nirgends
  sonst ankam; darum zählt die Rückmeldung der Wischersteuerung.
- Pro FSD-Start schreibt der Dienst höchstens einmal. Erst wenn der Override
  fällt und wieder steigt, ist der nächste FSD-Start dran.

Nach einem FSD-Start stehen die Wischer so etwa 2 bis 3 s auf Auto. Bei
trockener Scheibe wischen sie in der Zeit nicht.

## Wenn CoilShift neu startet

Den D-Bus erreicht der Dienst über eine Datei, die CoilShift beim Start des
Dienstes in seine Sicht bindet. Startet der CoilShift-Daemon neu, legt er einen
neuen Socket an, und die alte Bindung zeigt ins Leere: Jede Verbindung wird
abgelehnt. So geschehen am 16. Dezember 2026, sechs Minuten nach dem Start des
Autos; einen anderen Dienst ließ CoilShift danach so hängen.

Seit alpha.3 hilft sich der Dienst selbst:
- Er öffnet den Bus kurz, wenn er startet und wenn die Watches des Daemons neu
  aufgehen, wie nach jedem Neustart des Daemons. Ein toter Socket fällt so
  innerhalb weniger Sekunden auf, nicht erst beim nächsten FSD-Start.
- Lehnt der Bus zweimal im Abstand von 3 s ab, während CoilShifts eigene
  Schnittstelle antwortet, beendet sich der Dienst mit Code 4. Der Supervisor
  startet ihn nach 2 s neu, und der neue Start bindet den aktuellen Socket.
- Trifft es doch einen FSD-Start, startet der Dienst sofort neu und übergibt
  ihn in `CSDK_RUN/handoff`. Der neue Start stellt die Wischer dann auf Off,
  wenn FSD sie innerhalb von 30 s noch auf Auto hält.
- Bringt der Neustart den Bus nicht zurück, versucht er es gleich noch einmal,
  dann nach 1 und 5 Minuten und danach alle 30 Minuten. Die Neustarts zählt er
  in `CSDK_RUN/restarts` (tmpfs). Antwortet auch CoilShift nicht, wartet er.
- Seinen Status meldet er erst nach dem ersten Blick auf den Bus, und einen
  unveränderten auch nach einem Neustart nicht noch einmal
  (`CSDK_RUN/status`).

## Status und Protokoll

- „ok“: Das Paket wartet auf den nächsten FSD-Start.
- „failed“: Beim letzten FSD-Start hat das Auto das Off nicht übernommen, oder
  Teslas Schnittstelle war nicht erreichbar. Die Wischer blieben auf Auto, wie
  ohne Paket. Klappt es beim nächsten FSD-Start, steht wieder „ok“ da. Ist der
  Bus länger als 15 s nicht zu öffnen, steht „failed“ schon vorher da.
- „unsupported“: Das Auto meldet `DAS_overrideWiperSetting` nicht, oder die
  MCU ist keine x86_64.
- Pro FSD-Start schreibt der Dienst eine Zeile in sein Log und dieselbe nach
  `CSDK_RUN/events.log` (tmpfs, höchstens 64 KB), etwa:
  `FSD set the wipers to Auto; back to Off: taken (request Auto→Off,
  wiper control IntAutoLow→Off after 1.2s)`.

## Sparsam mit Flash und CPU

- **Flash:** Nichts in `CSDK_STATE`. Den Status meldet der Dienst nur, wenn er
  sich ändert, auch über eigene Neustarts hinweg. Das Dienst-Log bekommt eine
  Zeile pro FSD-Start und eine pro Start des Dienstes.
- **CPU:** Ohne FSD-Start nur die zwei Watches des Daemons und alle 2 s ein
  Blick auf die Token-Datei, an der der Dienst ein Update erkennt; keine
  D-Bus-Verbindung. Pro FSD-Start gut 20 D-Bus-Aufrufe in 4 s.

## Grenzen

- Gebaut nur für Model Y (Juniper) mit AMD-MCU und Firmware 2026.32.7.
- Im Auto gesehen am 6. Dezember 2026: Bei fünf FSD-Starts kam das Off an; die
  Wischersteuerung meldete es nach höchstens 1,0 s. Kommt das Off einmal nicht an,
  meldet das Paket „failed“, und die Wischer bleiben auf Auto.
- Stellst du die Wischer in denselben 5 s, in denen FSD startet, selbst von Off
  auf Auto, hält das Paket das für das Auto von FSD und stellt einmal zurück.
- Verpasst ein Watch einen Wechsel, etwa weil der Daemon neu startet, lässt
  das Paket diesen FSD-Start aus.
