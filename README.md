# Appenetic CS Extensions

Experimental SDK packages for Tesla MCU.

## Public feed without application source

Publish only the output of `python3 tools/export-public-feed.py --output dist/public-feed`
into a separate artifacts repository. The export follows the private-source/public-feed
pattern and includes only the compiled Home Assistant and Claude Code packages. Their
Go source stays local/private and is ignored by this public checkout. See
[release separation and publishing](docs/private-source-public-feed.md).

## Claude Code (neu, experimentell)

Zeigt die Claude-Code-Sitzungen des Macs als eigene App-Kachel auf der MCU. Du
kannst sie verfolgen und vom Auto aus weiterarbeiten lassen. Fragen erscheinen
als Karte über der Navi, beantwortet werden sie per Touch, Diktat oder Sprachtaste.
Gekoppelt wird per QR-Code. Dazu gehört das Claude-Code-Plugin `coilshift` auf
dem Mac. Es ist öffentlich, auch für Kollegen:
`claude plugin marketplace add appenetic/cs-extensions`, dann
`claude plugin install coilshift@appenetic`.
[Einrichtung und Grenzen](packages/claude/README.md) ·
[Validierung](docs/claude-validation.md). Läuft seit alpha.8 am Auto
(Model Y, Firmware 2026.32.7). Seit alpha.24 und Plugin 0.2.11 auf Deutsch
oder Englisch: im Auto nach der Sprache des Autos, auf dem Mac nach der des
Macs. Seit alpha.26 und Plugin 0.2.12 zeigt der Verlauf auch Claudes
Zwischenstände, Sub-Agents mit ihrem Bericht und Hintergrund-Befehle. Seit
Plugin 0.2.15 läuft das Plugin auch unter Windows, und eine Freigabe im Auto
zeigt den ganzen Befehl; was nicht ganz ins Auto passt, lässt sich dort nur
ablehnen (Windows-Port und Freigabe-Fix von iulianfsdro).

## Welcome-Animation (zurückgezogen)

Zwei Pakete, „Welcome-Animation Performance“ und „Welcome-Animation Launch
Series“, spielten beim Einsteigen die Animation dieser Ausstattung mit ihrem
Ambientelicht. Unter CoilShift ab Release 65 bewirken sie nichts mehr; seit
dem 17.12.2026 sind beide zurückgezogen.
[Funktionsweise](docs/welcome-animation.md) ·
[Validierung](docs/welcome-animation-validation.md).

## Quiet-Ansicht (neu, experimentell)

Nach dem „Quiet Mode“ von FSD v15: eine App mit eigener Kachel im Launcher. Sie
öffnet sich direkt maximiert, auch in D, und zeigt die Straßen und Häuser rund
um das Auto aus OpenStreetMap aus der Höhe eines Fahrers. Die eigene Straße
leuchtet in der Farbe des Ambientelichts voraus, an der nächsten Abbiegung in
deren Richtung; im Profil Mad Max gleiten weiche Pfeile darauf. Darüber ruhig
Tacho, Self-Driving-Profil, Ankunft, nächste Abbiegung und Fortschritt, am Ziel
ein eigener Ankunftsbildschirm. Verlangt FSD Aufmerksamkeit, mahnt sie selbst
mit, blau pulsierend und mit jedem Ton dringlicher, und schließt sich erst,
wenn die Mahnung eskaliert; bei anderen Warnungen schließt sie sich sofort. Fest
nach unten wischen schließt sie, lange drücken öffnet die Optionen. Sie spricht
Deutsch oder Englisch, je nach Sprache des Autos, und nimmt wie das Auto die
Schrift des Cybertrucks, wenn in CoilShift „Cybertruck UI“ an ist; im Feed
heißt sie „Quiet View“. [Funktionsweise](packages/quiet-view/README.md) ·
[Validierung](docs/quiet-view-validation.md).

## Leiser Blinker (neu, experimentell)

Wie in FSD v15: Der Blinker tickt ein paarmal normal und dann leiser weiter;
mit dem nächsten Blinken tickt er wieder normal. Auf der Einstellungsseite des
Pakets in CoilShift wählst du, wie oft er normal tickt (1 bis 10 Blinkzyklen,
Standard 3, oder nie leiser) und wie leise danach: etwas leiser (−15 dB),
leise (−20 dB, Standard), sehr leise (−30 dB) oder stumm. Im Joe-Modus tickt
er seit alpha.6 schon am Anfang 10 dB leiser, wie Teslas andere Töne, und die
Stufen gehen von dort aus weiter hinunter; auf der Seite abwählbar. Warnblinker
ticken immer normal. Wirkt in D, R und N. Den Tick erzeugt der Verstärker
selbst; das Paket senkt über Teslas `audiod` den Pegel von dessen Blinker-Kanal oder
schaltet ihn stumm und stellt ihn danach zurück. Deutsch oder Englisch nach
der Sprache des Autos; im Feed heißt es „Quiet Turn Signal“.
[Funktionsweise](packages/quiet-turn-signal/README.md). Gebaut für Model Y
(Juniper) mit AMD-MCU, Firmware 2026.32.7.

## Silent Reentry (neu, experimentell)

Ein Shellskript als CoilShift-Dienst: Es startet mit jedem Start des Autos und
nach einem Absturz neu. alpha.1 ist nur der Rahmen, noch ohne Skript, und
ändert am Auto nichts. [Wo das Skript hinkommt](packages/silent-reentry/README.md).

## Sitzmassage (neu, experimentell)

Eine Massage über die Lordosenstütze des Fahrersitzes, mit eigener Kachel
„Massage“ im Launcher, auch in D. Modi Welle, Rollen und Kneten, drei
Stärken, drei Tempi und ein 15-Minuten-Timer. Danach steht die Lordose
wieder, wo sie vorher war. Der Dienst setzt dieselben Lordosen-Anfragen wie
der Schalter am Sitz, misst die Lordose zu Beginn ein und hält sie in einem
Band um ihre Startlage. Greift der Fahrer am Sitz ein, hört er auf. Im Feed
heißt das Paket „Seat Massage“.
[Funktionsweise und Grenzen](packages/seat-massage/README.md). Gebaut für
Model Y (Juniper) mit AMD-MCU, Firmware 2026.32.7. Mit jemandem im Sitz ist
es noch nicht gelaufen.

## Wischer bleiben aus (neu, experimentell)

Startet FSD, stellt Tesla die Scheibenwischer von Off auf Auto, bei jedem
FSD-Start, auch direkt nach dem Einsteigen. Das Paket stellt sie gleich wieder
auf Off, einmal pro FSD-Start. Wählst du selbst Auto oder eine Stufe, bleibt
das. Sitzt niemand auf dem Fahrersitz, tut es nichts. Die Kehrseite: Während
FSD bleiben die Wischer auch bei Regen aus, bis du sie einschaltest. Im Feed
heißt das Paket „Wipers Stay Off“.
[Funktionsweise und Grenzen](packages/wipers-off/README.md). Gebaut für
Model Y (Juniper) mit AMD-MCU, Firmware 2026.32.7. Ob das Off bis zum
Bildschirm durchkommt, zeigt erst die erste FSD-Fahrt mit dem Paket.

## Beifahrer-Lüftung aus (neu, experimentell)

Hält die Lüftung auf der Beifahrerseite aus. Tesla schaltet sie wieder ein,
sobald sich ein Beifahrer hinsetzt, und nach jedem Ausschalten der
Klimaanlage; das Paket schaltet sie wieder aus, bei laufender Klimaanlage
spätestens nach einer halben Sekunde. Im Hundemodus und beim
Biowaffen-Schutz bleibt sie, wie Tesla sie stellt. Im Feed heißt das Paket
„Passenger Vent Off“. [Funktionsweise und Grenzen](packages/passenger-vent-off/README.md).
Gebaut für Model Y (Juniper) mit AMD-MCU, Firmware 2026.32.7. Ob die
Klimasteuerung der geschriebenen Einstellung folgt, zeigt die erste Fahrt mit
dem Paket.

## Home Assistant Bridge

New experimental package: [setup and limitations](packages/home-assistant/README.md).
Publishes GPS coordinates, speed, battery state of charge and driver-door state to Home Assistant over HTTPS.
Includes Cloud URL, username, secret password and optional API-token settings.
Includes a static x86_64 Linux service, verified in the firmware userland under
QEMU with local HTTPS/SDK test servers. Requires verified vehicle DataValue names;
live vehicle telemetry and a real HA instance remain untested. Disabled by default.


**Welcome Light is an unverified prototype, not a validated approach-light feature.**
It is disabled by default. Its current trigger is a locked-to-unlocked transition;
this can include remote unlock and does not detect your phone before unlocking.
Physical DRL and tail-light operation has not been verified.

The supplied 2026.38.5.12 firmware was inspected as data. It contains a temporary
`GUI_halloweenLightSwitchRequest` override with a `ParkingLights` enum. The SDK
writes through QtCarServer's Debug interface. It has not been established that
writing that listener copy reaches QtCarVehicle, so a successful API response
must not be interpreted as working exterior lights. See [validation](docs/validation.md).

## Package behavior

The experimental service requests `ParkingLights` for 5–30 seconds after unlock,
only with a confirmed `P` gear and `VAPI_driverPresent=false`. It requires a locked
baseline after startup, prevents repeated triggers with a cooldown, and releases
its SDK ledger entry on timeout, re-lock, occupancy, leaving Park, missing data,
disable, service restart, termination, and package removal. A failed release
remains pending and is retried on service restart. The SDK restores the previous
value; the package does not force the car's lighting switch to Off.

There is no proximity-range measurement, MCU wake mechanism, DRL-specific request,
or proof that a parking-light request produces the requested lamp combination.
The process must already be running to see a transition; it cannot detect one
that happened while the MCU was asleep. It refuses firmware other than 2026.38.5.12.

## Repository and installation

The stable Home Assistant package repository index URL is:

```
https://appenetic.github.io/cs-extensions/index.json
```

GitHub Actions validates and publishes the current compiled Home Assistant release
after feed updates on `main`. The URL stays the same for future versions.
The original feed (including Welcome Light) remains available at
`https://raw.githubusercontent.com/appenetic/cs-extensions/main/repository/index.json`.

The index is `repository/index.json`; archives are content-addressed under
`repository/pool/`. Add the index URL in the package manager, then select
**Welcome Light (experimental)**. Leave the experimental setting disabled until
the control path has been validated. Installation does not prove physical operation.

## Development

```
python3 -m unittest discover -s tests -v
python3 tools/build.py
```

Tests exercise the Bash state machine and curl against a fake local Unix-socket
HTTP server. They do not simulate the body controller or authenticate phone keys.
When available, also use the SDK's proprietary release tools:

```
csdk lint packages/welcome-light
csdk test packages/welcome-light
csdk build packages/welcome-light -o /tmp/welcome-light.csp
```

`tools/build.py` implements the documented tar/index format with Python's standard
library; it is not a replacement for official SDK validation.

Offline QEMU smoke and full-service tests passed inside the supplied firmware
userland using its Bash and curl. A native QtCarServer test also verified
D-Bus write/readback and restoration of the candidate light override. See the validation record for the exact scope and the
`tools/test-target-vm.py` reproduction command. No SDK binaries,
Tesla binaries, firmware dumps, credentials, or vehicle identifiers are included.
