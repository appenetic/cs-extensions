# Welcome-Animation Launch Series für CoilShift

Das Launch-Series-Gegenstück zu „Welcome-Animation Performance“. Hooks und
`lib/intro.sh` sind byte-gleich mit `packages/welcome-performance`; ein Test
prüft das. Ändern also immer in beiden. Beschreibung und Grenzen stehen in
[packages/welcome-performance/README.md](../welcome-performance/README.md).

## CoilShift ab Release 65

Seit Release 65 (Dezember 2026) sperrt CoilShift Pakete ein: Sie dürfen nur noch
Medien- und JSON-Dateien unter `/usr/tesla/UI/assets` überlagern, und nur mit
Dateien aus dem Paket selbst. Die Intro-Skripte und Teslas eigene Videos und
Lichtanimationen sind damit für dieses Paket tabu; es meldet dann „unsupported“
und lässt alles ab Werk. Sein Hook läuft seit alpha.3 spät und endet immer
erfolgreich, denn ein fehlschlagender früher Hook hielt unter Release 65 die
Aktivierung aller Patches im Auto auf.
