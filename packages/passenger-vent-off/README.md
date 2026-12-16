# Beifahrer-Lüftung aus für CoilShift

Experimentelles SDK-1.0-Paket: Es hält die Lüftung auf der Beifahrerseite aus,
auch wenn Tesla sie von selbst wieder einschaltet.

- Läuft die Klimaanlage, liest der Dienst die Einstellung zweimal pro Sekunde
  und schaltet die Beifahrerseite spätestens nach einer halben Sekunde wieder
  aus.
- Ist sie aus, merkt er Änderungen über einen Watch des CoilShift-Daemons,
  etwa 1,6 s verspätet, und stellt die Einstellung zurück, bevor die
  Klimaanlage wieder anläuft.
- Im Hundemodus und beim Biowaffen-Schutz bleibt die Beifahrerseite, wie
  Tesla sie stellt. Dort lässt auch Teslas eigener Schalter sie nicht
  abschalten. Im Camp-Modus schaltet das Paket sie aus.
- Bei Rechtslenkern ist die Beifahrerseite links; das Paket liest das aus
  dem Auto und schreibt nichts, solange es das nicht weiß.
- Der Status in CoilShift ist Deutsch oder Englisch, je nach Sprache des
  Autos. Im Feed heißt das Paket „Passenger Vent Off“.

## Was Tesla macht

Gelesen am 6. Dezember 2026 in QtCar (Firmware 2026.32.7) und am Auto, einem
Model Y (Juniper) mit AMD-MCU:

- Welche Seiten blasen, steht in `GUI_hvacActiveVentsRequest`: Flags `Left`,
  `Right` oder `Left|Right`. Das Auto speichert die Einstellung über die Fahrt
  hinaus.
- Was die Klimasteuerung tatsächlich tut, meldet `HVAC_activeVentsStatus`:
  `Both`, `LeftOnly`, `RightOnly` oder `Off`.
- Setzt sich ein Beifahrer hin (`VAPI_hvacPassengerPresent` wird true), nimmt
  QtCar die Beifahrerseite zur Einstellung dazu.
- Ändert sich der Status der Klimasteuerung, schreibt QtCar ihn in die
  Einstellung zurück, `Both` und `Off` als `Left|Right`. Geht die
  Klimaanlage aus, steht die Beifahrerseite deshalb bei der nächsten Fahrt
  wieder auf an.

## Wie es funktioniert

- Enthält die Einstellung die Beifahrerseite, liest der Dienst sie direkt
  davor noch einmal und setzt sie dann über Teslas Diagnose-Schnittstelle
  (`com.tesla.Debug.set_data_value`, wie Teslas eigenes Werkzeug `sdv`) auf
  die Fahrerseite allein. Seit CoilShift Release 65 nimmt CoilShift nur noch
  Schreibaufrufe ohne Bedingung an; das Manifest meldet jeden D-Bus-Aufruf und
  das Schreibrecht für `GUI_hvacActiveVentsRequest` an.
- Schaltet das Auto die Beifahrerseite gleich wieder ein, wartet der Dienst
  vor dem nächsten Mal länger: 2, 4, 8, 16, 32 s, danach einmal pro Minute.
  Hält ein Schreiben, beginnt es wieder von vorn.
- Läuft die Klimaanlage, liest der Dienst auch den Status der Klimasteuerung
  mit. So sieht er, ob sie der Einstellung folgt.

## Wenn CoilShift neu startet

Den D-Bus erreicht der Dienst über eine Datei, die CoilShift beim Start des
Dienstes in seine Sicht bindet. Startet der CoilShift-Daemon neu, legt er einen
neuen Socket an, und die alte Bindung zeigt ins Leere: Jede Verbindung wird
abgelehnt. So geschehen am 16. Dezember 2026, sechs Minuten nach dem Start des
Autos. CoilShift startete danach alle anderen Dienste neu, diesen nicht, und
das Paket blieb auf „failed“.

Seit alpha.3 hilft sich der Dienst selbst:
- Lehnt der Bus zweimal im Abstand von 3 s ab, während CoilShifts eigene
  Schnittstelle antwortet, beendet sich der Dienst mit Code 4. Der Supervisor
  startet ihn nach 2 s neu, und der neue Start bindet den aktuellen Socket.
- Bringt das den Bus nicht zurück, versucht er es gleich noch einmal, dann nach
  1 und 5 Minuten und danach alle 30 Minuten. Die Neustarts zählt er in
  `CSDK_RUN/restarts` (tmpfs).
- Antwortet auch CoilShift nicht, startet der Daemon gerade neu: Dann wartet
  der Dienst, denn ein Neustart könnte noch den alten Socket binden.
- Seinen Status meldet er erst nach der ersten Prüfung, und einen
  unveränderten auch nach einem Neustart nicht noch einmal (`CSDK_RUN/status`).
  Ein Neustart, der den Bus zurückbringt, kostet also keinen Status-Aufruf.

## Status und Protokoll

- „ok“: Die Beifahrer-Lüftung ist aus, oder der Hundemodus bzw. der
  Biowaffen-Schutz läuft.
- „failed“:
  - Das Auto schaltet die Beifahrerseite immer wieder ein, und der Dienst
    schreibt nur noch einmal pro Minute.
  - Die Einstellung steht auf aus, aber die Klimasteuerung bläst dort länger
    als 30 s weiter.
  - Teslas Schnittstelle nimmt die Einstellung nicht an oder ist länger als
    15 s nicht erreichbar.
- „unsupported“: Das Auto meldet einen der Werte nicht, oder die MCU ist
  keine x86_64.
- Jedes Ausschalten und jeder neue Status der Klimasteuerung bekommt eine
  Zeile im Dienst-Log und in `CSDK_RUN/events.log` (tmpfs, höchstens 64 KB),
  etwa: `passenger vents on (request Left|Right, climate Both); set Left:
  request Left`. Dazu kommen der Start des Dienstes, ein Bus, der nicht
  aufgeht, und ein Neustart wegen eines toten Sockets.

## Sparsam mit Flash und CPU

- **Flash:** Nichts in `CSDK_STATE`. Den Status meldet der Dienst nur, wenn er
  sich ändert, auch über eigene Neustarts hinweg. Das Dienst-Log bekommt nur
  Ereignisse, ein paar Zeilen pro Fahrt.
- **CPU:** Ist die Klimaanlage aus, hält der Dienst nur zwei Watches und
  schaut alle 2 s auf die Token-Datei, an der er ein Update erkennt; keine
  D-Bus-Verbindung. Läuft sie, liest er zweimal pro Sekunde zwei Werte über
  D-Bus.

## Grenzen

- Gebaut nur für Model Y (Juniper) mit AMD-MCU und Firmware 2026.32.7.
- Im Auto gesehen am 16. Dezember 2026: Die Klimasteuerung folgt der
  Einstellung, die der Dienst schreibt; 1,5 s nach dem Schreiben meldete sie
  `LeftOnly` statt `Both`. Folgt sie einmal nicht, meldet das Paket „failed“.
- Setzt sich ein Beifahrer hin, kann die Beifahrerseite bis zu einer halben
  Sekunde an sein, bevor der Dienst sie ausschaltet; bei ausgeschalteter
  Klimaanlage bläst dabei nichts.
- Was die Klimasteuerung selbst entscheidet, etwa beim Enteisen, kann der
  Dienst nur überstimmen, solange sie der Einstellung folgt.
