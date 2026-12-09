# ISA-Warnton aus für CoilShift

Experimentelles SDK-1.0-Paket: Es hält den Warnton der Intelligenten
Geschwindigkeitsassistenz (ISA) auf jeder Fahrt stumm. Im Feed heißt es
„ISA Chime Off“.

- In der EU muss ISA bei jedem Start wieder aktiv sein. Das Paket lässt
  CoilShift `GUI_ISASpeedingChimeMuted` auf `true` halten: Der Dienst von
  CoilShift liest den Wert alle 5 s nach und setzt ihn wieder, wenn das Auto
  ihn zurückgestellt hat. Danach kann der Ton also bis zu 5 s lang an sein.
- Nur der Ton ist aus. Die Warnung auf dem Bildschirm bleibt, und für das
  Tempo bleibt der Fahrer verantwortlich.
- Es gilt für alle Fahrerprofile. Solange das Paket den Wert hält, setzt sich
  sein Wert gegen andere Pakete durch, die ihn schreiben, etwa michijes „ISA by
  driver profile“: Das hat daneben keine Wirkung mehr.
- Deinstallieren gibt den Wert frei; CoilShift setzt dann wieder, was das Auto
  vor dem Halten hatte.
- Kein eigener Dienst, nichts auf dem Flash: Das Paket ruft bei jeder
  Aktivierung durch CoilShift einmal die Car-API auf.

## Wie es gebaut ist

- `hooks/apply.sh`: `PUT /v1/dv/GUI_ISASpeedingChimeMuted`
  `{"value":"true","hold":true}`. Einen Status meldet es nur, wenn das Halten
  scheitert, denn jeder Status schreibt CoilShifts Zustandsdatei neu: ein Auto
  ohne diesen Wert gibt `unsupported`, jeder andere Fehler `failed`. Der Hook
  endet immer mit 0 und hält CoilShifts Aktivierung nie auf.
- `hooks/remove.sh`: `DELETE /v1/dv/GUI_ISASpeedingChimeMuted`.
- Berechtigung: nur `dv.write:GUI_ISASpeedingChimeMuted`.

Geprüft am 9. Dezember 2026 an einem Model Y (Juniper) mit Firmware 2026.32.7:
Der Wert stand auf `false` und ist keine Fahrzeugkonfiguration (nicht in
`GET /v1/dv/car-config`), sein Schreiben startet QtCar also nicht neu. Offen
ist, wann genau das Auto ihn zurücksetzt; das zeigt die erste Fahrt.
