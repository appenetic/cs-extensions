# Leiser Blinker für CoilShift

Experimentelles SDK-1.0-Paket nach dem Vorbild von FSD v15: Der Blinker tickt
ein paarmal normal und dann leiser weiter. Mit dem nächsten Blinken tickt er
wieder normal.

- Auf der Einstellungsseite des Pakets in CoilShift wählst du:
  - wie oft er normal tickt: 1 bis 10 Blinkzyklen, Standard 3, oder „Nie“
    (dann tickt er immer normal);
  - wie leise danach: „Etwas leiser“ (−15 dB), „Leise“ (−20 dB, Standard),
    „Sehr leise“ (−30 dB) oder „Stumm“. Bis alpha.4 war er danach immer stumm.
- Der Warnblinker tickt immer normal.
- Wechselst du direkt auf die andere Seite, zählt das als neues Blinken.
- Das Paket wirkt in D, R und N. In P tickt der Blinker wie ab Werk.
- Seite und Status sind auf Deutsch oder Englisch, je nach Sprache des Autos.
  Im Feed heißt das Paket „Quiet Turn Signal“.

## Wie es funktioniert

Den Tick erzeugt der Verstärker selbst. Er hört das Blinken auf dem
Fahrzeugbus mit. Die MCU spielt dafür keinen Ton ab: Die Tonausgänge zum
Verstärker blieben beim Blinken still, auch der Hinweiston-Kanal `turnSignal`
in PipeWire. QtCar schickt dabei auch keine Befehle an `audiod`.

Teslas `audiod` kann einen Hinweiston-Kanal des Verstärkers stumm schalten
(`chime_mute` auf `com.tesla.AudiodService`, D-Bus) und seinen Pegel in dB
verschieben (`chime_offset`). Kanal 1 ist der Blinker. Laut Teslas
D-Bus-Richtlinie darf root beides rufen, so wie QtCarAudiod. Im Auto (Model Y,
2026.32.7) war −20 dB deutlich leiser und −30 dB sehr leise; −6 und −12 dB
fielen kaum auf. Der
Dienst geht so vor:

- In D, R und N liest er `VAPI_turnSignalActive` zehnmal pro Sekunde über den
  System-D-Bus.
- Beim Einschalten zählt er die Blinkzyklen mit dem Takt des Autos
  (`AUDIO_turnSignalPeriodMs`, 680 ms) und stellt Kanal 1 leiser oder stumm.
  Das geschieht 0,3 Zyklen vor dem nächsten Tick, also in der Pause zwischen
  zwei Ticks.
- 0,25 s nach dem Ausschalten stellt er den Kanal zurück: Pegel 0, nicht
  stumm.
- Nimmt `audiod` den Pegel nicht an, schaltet der Dienst stattdessen stumm
  und sagt das im Status.
- Beim Warnblinker meldet das Auto „Both“. Daran rührt der Dienst nicht.

Alle anderen Hinweistöne haben eigene Kanäle und bleiben unberührt.

Ein Dienst, der stoppt, stellt den Kanal zurück. Damit nach einem Absturz
nichts leise oder stumm bleibt, tut er das auch bei jedem Start, und der
`remove`-Hook tut es noch einmal.

## Wenn CoilShift neu startet

Den D-Bus erreicht der Dienst über eine Datei, die CoilShift beim Start des
Dienstes in seine Sicht bindet. Startet der CoilShift-Daemon neu, legt er einen
neuen Socket an, und die alte Bindung zeigt ins Leere: Jede Verbindung wird
abgelehnt. Am 16. Dezember 2026 blieb Passenger Vent Off daran hängen. Dieser
Dienst hätte beim nächsten Fahren nicht mehr stummschalten können, und ein
gerade stummer Kanal wäre stumm geblieben.

Seit alpha.4 hilft sich der Dienst selbst:
- Geparkt versucht er den Bus, wenn der Watch auf den Gang nach einem
  Daemon-Neustart wiederkommt; beim Fahren versucht ihn jede Sitzung.
- Lehnt der Bus zweimal im Abstand von 3 s ab, während CoilShifts eigene
  Schnittstelle antwortet, gibt der Dienst den Kanal über CoilShift frei
  (`POST /v1/dbus/call`, dieselben `dbus.call`-Freigaben; seit alpha.5 auch
  den Pegel) und beendet sich mit
  Code 4. Der Supervisor startet ihn neu, der neue Start bindet den aktuellen
  Socket und gibt den Kanal noch einmal frei.
- Bringt das den Bus nicht zurück, versucht er es gleich noch einmal, dann nach
  1 und 5 Minuten und danach alle 30 Minuten (`CSDK_RUN/restarts`, tmpfs).
- Antwortet auch CoilShift nicht, wartet er, bis der Watch wiederkommt,
  höchstens 30 s.
- Seinen Status meldet er erst, wenn der Bus versucht ist, und einen
  unveränderten auch nach einem Neustart nicht noch einmal
  (`CSDK_RUN/status`). „Nicht erreichbar“ meldet er nach 15 s; eine Sitzung,
  der der Bus einmal wegbricht, versucht er ohne Meldung noch einmal.

## Einstellungsseite

Pakete aus einem Repository bekommen in CoilShift keine Einstellungen. Das
Paket bringt deshalb eine eigene Panel-Seite mit:

- Der Dienst stellt die Seite selbst bereit. Er läuft dafür im Netz des
  Browsers (`/var/run/netns/chromium-entertainment`) auf 127.0.0.1 und
  schreibt die Adresse nach `CSDK_RUN/panel/page`.
- Die Panel-Seite holt sich die Adresse über die Bridge (`data.get`) und
  zeigt die Seite des Dienstes in einem Rahmen.
- Der Dienst nimmt eine Wahl nur mit dem Token seiner Seite an. Er antwortet
  nur auf genau seine Adresse. Andere Seiten können sie deshalb nicht über
  einen eigenen Namen erreichen.

Fehlt das Netz des Browsers, schaltet der Dienst trotzdem stumm. Nur die Seite
ist dann nicht erreichbar.

## Sparsam mit Flash und CPU

- **Flash:** Die Wahl steht in `CSDK_STATE/settings.json`. Die Datei wird nur
  geschrieben, wenn du etwas anderes wählst, über eine Temp-Datei mit Rename.
- **Status:** Den Paketstatus meldet der Dienst nur, wenn er sich ändert,
  auch über eigene Neustarts hinweg.
- **In P:** keine D-Bus-Verbindung und kein Timer, nur der Watch auf den Gang
  und die ruhende Seite. Nur wenn der Watch wiederkommt, prüft der Dienst den
  Bus einmal, und nur bei einem toten Bus läuft ein Timer.
- **„Nie“:** Der Dienst liest auch beim Fahren nichts.
- **Beim Fahren** gemessen (simulierte Fahrt, 10 Abfragen pro Sekunde):
  0,32 % eines Kerns, 0 Byte auf den Flash.

## Grenzen

- Gebaut und geprüft nur für Model Y (Juniper) mit AMD-MCU und Firmware
  2026.32.7. Nimmt `audiod` den Aufruf nicht an, meldet das Paket
  „unsupported“ und tut nichts.
- Das Leiserwerden ist ein Sprung zwischen zwei Ticks, kein langsames
  Ausblenden.
- Den Grundpegel des Kanals kann man nicht auslesen. Der Dienst stellt auf
  0 dB zurück. Dass das der Pegel ab Werk ist, wurde am 16. Dezember 2026 im
  Auto geprüft: nach einem Neustart des Bildschirms, innerhalb eines Blinkens,
  von ab Werk auf 0 dB (kein Unterschied) und dann auf −30 dB (deutlich
  leiser).
- Den Gang meldet CoilShift etwa 1,6 s verzögert. Blinkst du direkt nach dem
  Einlegen von D, kann das erste Blinken noch voll ticken.
- Startet `audiod` neu, während der Kanal stumm ist, kann der Tick bis zum
  Ende dieses Blinkens zurückkommen.
