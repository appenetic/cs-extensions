# Sitzmassage für CoilShift

Experimentelles SDK-1.0-Paket `com.appenetic.seat-massage`, im Feed „Seat
Massage (experimental)“. Es gibt dem Fahrersitz eine Massage über seine
Lordosenstütze, mit eigener Kachel „Massage“ im Launcher, auch in D.
Deutsch oder Englisch nach der Sprache des Autos.

## Was es kann

- Modi **Welle** (die Stütze läuft den Rücken hoch und runter), **Rollen**
  (raus, hoch, rein, runter) und **Kneten** (kurz rein und raus, dazu ein
  wenig hoch und runter).
- Stärke **Leicht, Mittel, Fest** und Tempo **Langsam, Mittel, Schnell**,
  auch während die Massage läuft.
- Nach **15 Minuten** endet sie von selbst. Danach, und nach „Stopp“, stellt
  sie die Lordose wieder dahin, wo sie vorher war.
- Die Seite zeigt einen Sitz, dessen Lordosenzone im Takt der Massage
  aufleuchtet, sowie Restzeit und Ergebnis.

## Wie es funktioniert

Teslas Sitze haben keine Massagerollen. Der Dienst setzt dieselben Anfragen,
die auch der Lordosenschalter auslöst: `GUI_frontLeftSeatLumbarSupportRequest`
(`In`, `Out`) und `GUI_frontLeftSeatLumbarHeightRequest` (`Up`, `Down`).
Jede wird nur Bruchteile einer Sekunde gehalten und danach wieder auf `None`
gesetzt, auch bei jedem Fehler. Er schreibt über QtCars Debug-Schnittstelle
auf dem System-D-Bus, als root, wie es der Leise Blinker mit audiod tut.
Zurück liest er `VAPI_frontLeftSeatLumbarAPercentage` und `…BPercentage`,
die Füllung der beiden Kammern. Diese Werte kommen 1 bis 2 s verzögert an.

- **Einmessen:** Zu Beginn wird jede der vier Richtungen 0,8 s gehalten und
  nach dem Beruhigen gemessen. Wie die Lordose antwortet, hängt vom Sitz und
  davon ab, wer darin sitzt. Am leeren Sitz ließ zum Beispiel keine Richtung
  beide Kammern ab. Reagiert keine, meldet die Seite das sofort.
- **Band:** Je nach Stärke darf sich die Lordose höchstens 6, 10 oder 14
  Prozentpunkte von ihrer Startlage entfernen. Ein Hub, der das Band verlassen
  würde, entfällt. Alle 30 s beruhigt sich die Lordose, wird gemessen und
  wenn nötig zur Mitte zurückgeholt. Dabei lernt der Dienst die Wirkung jeder
  Richtung nach.
- **Zurückstellen:** Der Dienst plant mit höchstens zwei Richtungen, deren
  Wirkung zusammen genau zur Startlage führt, misst nach jedem Schritt und
  hört nach 60 s auf. Klappt es nicht ganz, sagt die Seite das.
- **Abbruch ohne Zurückstellen:** Wenn jemand den Sitz am Bildschirm verstellt
  (`GUI_seatAdjustmentSource`), ein Profil den Sitz fährt
  (`VAPI_memorySeatMoving`) oder der Fahrer aussteigt (`VAPI_driverPresent`).

Ohne laufende Massage liest der Dienst nichts und hat keinen eigenen Timer,
solange der D-Bus antwortet. Die Seite fragt nur, solange sie sichtbar ist,
einmal pro Sekunde den Stand ab; dabei prüft der Dienst höchstens einmal pro
Minute, ob der D-Bus antwortet. Auf den Flash schreibt der Dienst nur die
gewählte Einstellung, und das nur, wenn sie sich ändert.

## Wenn CoilShift neu startet

Den D-Bus erreicht der Dienst über eine Datei, die CoilShift beim Start des
Dienstes in seine Sicht bindet. Startet der CoilShift-Daemon neu, legt er einen
neuen Socket an, und die alte Bindung zeigt ins Leere: Jede Verbindung wird
abgelehnt, und keine Massage startet mehr. Am 16. Dezember 2026 geschah das
einem anderen Paket, sechs Minuten nach dem Start des Autos.

Seit alpha.3 hilft sich der Dienst selbst:
- Lehnt der Bus zweimal im Abstand von 3 s ab, während CoilShifts eigene
  Schnittstelle antwortet, beendet sich der Dienst mit Code 4. Der Supervisor
  startet ihn nach 2 s neu, und der neue Start bindet den aktuellen Socket.
  Die Seite zeigt so lange „Keine Verbindung zum Dienst“.
- Bemerkt wird das beim Start des Dienstes, beim Start einer Massage und,
  solange die Seite offen ist, nach höchstens einer Minute.
- Bringt der Neustart den Bus nicht zurück, versucht er es gleich noch einmal,
  dann nach 1 und 5 Minuten und danach alle 30 Minuten (`CSDK_RUN/restarts`,
  tmpfs). Antwortet auch CoilShift nicht, wartet er, denn ein Neustart könnte
  dann noch den alten Socket binden.
- Ist der Bus länger als 15 s weg, meldet das Paket „failed“, bis er zurück
  ist. Den Status schickt der Dienst nur, wenn er sich ändert, auch über
  einen Neustart hinweg (`CSDK_RUN/status`).
- Bricht eine Massage am Bus ab, gibt der Dienst beide Anfragen über eine neue
  Verbindung noch einmal frei, denn eine stehende Anfrage hält die Pumpe am
  Laufen. Geht das nicht, holt er es nach, sobald der Bus wieder antwortet,
  spätestens nach dem Neustart. Die Lordose stellt er dann nicht zurück, wie
  bei jedem Abbruch am Bus.
- Im Simulator getestet, im Auto noch nicht.

## Voraussetzungen und Grenzen

- Eine verstellbare Lordose (`VAPI_lumbarECUType`, am Model Y des Nutzers
  `AlfmeierDriverOnlyLHD`, also nur am Fahrersitz).
- Teslas Sitzverstellung über den Touchscreen
  (`FEATURE_enableSeatAdjustment`). Am Auto des Nutzers hat sie CoilShifts
  eigenes Paket „Seat Massage“ eingeschaltet. Ob die Lordose ohne sie auf die
  Anfragen reagiert, ist nicht geprüft.
- Geparkt und ohne Fahrer schläft die Sitzsteuerung irgendwann ein. Dann
  reagiert die Lordose nicht, und die Seite sagt das.
- Die Pumpe der Lordose ist nicht für Dauerbetrieb gebaut und läuft hier viel
  mehr als sonst. Deshalb ist nach 15 Minuten Schluss.

## Stand der Prüfung (2026-12-05)

- Die Steuerung ist in einem Simulator mit verzögerter Rückmeldung getestet:
  Band, Einmessen, Zurückstellen, Timer, Stopp mitten im Hub und Abbruch, wenn
  der Fahrer eingreift.
- Am Auto (Firmware 2026.32.7) lief der Dienst von Hand: Seite, Icon und
  Schnittstelle antworteten, die D-Bus-Schreibbefehle wurden angenommen.
- Die Lordose reagierte zu der Zeit aber nicht, weil die Sitzsteuerung
  schlief. Auch Handimpulse per `dbus-send` blieben ohne Wirkung. Eine
  Stunde vorher hatten dieselben Impulse die Lordose bewegt.
- Mit jemandem im Sitz ist die Massage noch nicht gelaufen.

## Bauen

```
GO=<go> GOTOOLCHAIN=local tools/build-seat-massage.sh
python3 tools/build.py
python3 -m unittest discover -s tests
```

Der Go-Quelltext liegt privat unter `services/seat-massage/` und ist durch
die `.gitignore` in diesem Ordner von Git ausgeschlossen.
