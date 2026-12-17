# Welcome-Animation für CoilShift (zurückgezogen)

Zwei experimentelle SDK-1.0-Pakete, je eins pro Animation. Beim Einsteigen
spielten sie die Animation einer anderen Ausstattung mit deren Ambientelicht.
Unter CoilShift ab Release 65 bewirken sie nichts mehr (siehe unten). Deshalb
sind beide seit dem 17.12.2026 zurückgezogen: Ihre letzte Fassung, je alpha.3,
steht nur noch mit `"withdrawn": true` und ihrem veröffentlichten Archiv im
Feed (`repository/withdrawn.json`). Ihre Verzeichnisse unter `packages/` und
ihre Tests sind gelöscht. Der Quelltext steht in den Archiven im Pool und in
der Git-Historie: Performance zuletzt in `53d6483`, Launch Series in `a2b7335`.

| Paket | Video | Ambientelicht |
| --- | --- | --- |
| `com.appenetic.welcome-performance` „Welcome-Animation Performance“ | `vehicle-intro-perf.mp4` (+ `-perf-1` auf dem zweiten Display) | `welcomePerf`: blaues Pulsieren mit hellen Blitzen, danach deine Farbe |
| `com.appenetic.welcome-launch` „Welcome-Animation Launch Series“ | `vehicle-intro-launch.mp4`, nichts auf dem zweiten Display | `welcomeLS`: eine rot-weiß-orange Welle von hinten nach vorn |

Installieren schaltete die Animation ein, Deinstallieren stellte den
Werkszustand her. Einstellungen gab es nicht: CoilShift bietet Paketen aus
eigenen Repositories keine an. Am Auto blieben alle Einstellungsordner der
Fremdpakete leer. Die erste Fassung mit Auswahl (`com.appenetic.welcome-animation`)
war deshalb nicht bedienbar und wurde schon am 23.11.2026 zurückgezogen.

Es konnte nur eins der beiden Pakete wirken. War das andere schon aktiv,
änderte das zweite nichts und meldete „Eine andere Welcome-Animation ist
aktiv. Deinstalliere sie zuerst.“ Am Fahrzeug wurde kein Wert geschrieben:
Auto, App und Tesla sahen weiter die echte Ausstattung.

- **Video:** wechselte ab dem nächsten Intro, also wenn der Bildschirm beim
  Einsteigen angeht.
- **Licht:** QtCar liest die Lichtanimationen nur beim Start. Das Paket bat
  CoilShift deshalb um einen Neustart des Touchscreens. CoilShift wartet damit,
  bis du in P bist und aussteigst; „Apply now“ startet ihn sofort. Dasselbe
  galt beim Deinstallieren.

## So funktionierte es

Beide Pakete hatten byte-gleiche Hooks und `lib/intro.sh`. Welche Animation
galt, folgte aus der Paket-ID (`CSDK_PKG`).

**Video.** Die Dienste `vehicle-intro` und `vehicle-intro-1` (zweites Display)
lesen beim Start `/etc/tvideo.env`. Darin wählt die Firmware selbst:

```sh
if [[ "$(lv VAPI_vehicleBadging | tr -d '"')" =~ LaunchSeries$ ]]; then
	FILE_SUFFIX="-launch"   # 2026.32.7: Video 1920×1200, eigene Skalierung
elif [[ "$(lv VAPI_performancePackage | tr -d '"')" = Performance ]]; then
    FILE_SUFFIX="-perf"
fi
```

Das Paket legte per CoilShift-`overlay` eine Kopie über
`/etc/sv/vehicle-intro*/run`. Die Kopie war das Original plus drei Zeilen
rund um `. /etc/tvideo.env`: eine Markierung mit der Paket-ID, eine Funktion
`lv`, die genau diese beiden DataValues wie bei einem Auto der gewählten Art
beantwortete, und `unset -f lv`. Alle anderen `lv`-Aufrufe gingen weiter ans
Auto. So entschied die Firmware selbst über Video, Skalierung und zweites
Display:

| Paket | `VAPI_vehicleBadging` | `VAPI_performancePackage` | Video (2026.32.7) |
| --- | --- | --- | --- |
| Performance | `Base` | `Performance` | 2560×1600, ×0,75, ohne Ton |
| Launch Series | `LaunchSeries` | `Base` | 1920×1200, ×1,0, ohne Ton |

Ab Werk läuft `vehicle-intro.mp4` (2560×1600, ×0,75, mit Ton).
`/etc/tvideo.env` selbst blieb unberührt. Sie wird auch von Camp-, Dog-,
Sentry-, Kamin- und Tron-Modus gelesen.

**Licht.** QtCar (`AmbientLightsManager::updateAnimation`) nimmt während des
Intro-Videos (`GUI_splashVideoActivelyPlaying`) die Animation `welcomePerf`
nur bei `VehicleUtils::isBayberryPerf()`. Bayberry ist das Model Y ab 2025.
`welcomeLS` gilt nur bei Launch-Series-Badging, sonst `welcome`. Die Frames
stehen in `/usr/tesla/UI/assets/AmbientLightsAnimation.json`. Das Paket legte
eine Kopie darüber, in der `welcome`, `welcomePerf` und `welcomeLS` alle die
Frames seiner Animation trugen. Die übrigen Animationen (Sentry, Alarm, Light
Show …) blieben, wie sie sind.

**Sicherungen.**
- **Andere Firmware:** Prüfte `tvideo.env` anders oder fehlte das Video,
  änderte das Paket nichts und meldete „unsupported“.
- **Startskript:** Es brauchte genau eine Zeile `. /etc/tvideo.env` und musste
  `bash -n` bestehen.
- **Licht fehlt:** Hatte die Firmware keine passende Lichtanimation, wechselte
  nur das Video.
- **Fehler:** Jeder Fehler stellte den Werkszustand her.
- **Originale:** Kopien entstanden immer aus den Originalen. Dafür diente die
  Sicherung, die CoilShift beim Overlay anlegt, oder die Zieldatei, wenn kein
  Overlay lag.

Was am Auto geprüft wurde und was offen blieb, steht in der
[Validierung](welcome-animation-validation.md).

## CoilShift ab Release 65

Seit Release 65 (Dezember 2026) sperrt CoilShift Pakete ein: Sie dürfen nur noch
Medien- und JSON-Dateien unter `/usr/tesla/UI/assets` überlagern, und nur mit
Dateien aus dem Paket selbst. Die Intro-Skripte und Teslas eigene Videos und
Lichtanimationen sind damit für diese Pakete tabu; sie meldeten dann
„unsupported“ und ließen alles ab Werk. Ihr Hook lief seit alpha.3 spät und
endete immer erfolgreich, denn ein fehlschlagender früher Hook hielt unter
Release 65 die Aktivierung aller Patches im Auto auf.
