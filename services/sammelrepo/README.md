# Sammel-Repo

Ein CoilShift-Repository, das die Pakete mehrerer Repositories bündelt. Im Auto
steht nur noch eine Adresse, neue Quellen kommen über die Admin-Seite dazu.

| | |
|---|---|
| Adresse fürs Auto | `https://cs.appenetic.de/index.json` |
| Öffentliche Seite (Pakete, zuletzt geändert), Deutsch und Englisch | `https://cs.appenetic.de` |
| Admin (Quellen, Statistik), nur aus dem Tailnet | `https://cs.appenetic.de/admin` |

## Was der Dienst tut

- Er ruft alle Quellen alle 5 Minuten ab. Mit einem Cache-Brecher in der URL
  kommt der frische Index, auch wenn GitHub Pages noch eine bis zu 10 Minuten
  alte Kopie ausliefert.
- Er spiegelt jedes Archiv in seinen eigenen Pool (`pool/<sha256>`). Ein Archiv
  kommt erst hinein, wenn Größe und SHA-256 zum Eintrag passen. Die Einträge
  gehen Byte für Byte durch. Damit bleiben `manifest_sha256` und der
  Eintrags-Hash, den das Auto als `entry_sha256` zeigt, dieselben wie in der
  Quelle.
- Ein Eintrag, der eine bekannte Regel bricht, wird nicht übernommen: falscher
  Manifest-Hash, Zusammenfassung über 279 Bytes, ein Archiv, das sich nicht
  laden lässt oder nicht passt. Dann bleibt die vorige Version im Feed, und die
  Admin-Seite zeigt den Grund. CoilShift lehnt sonst den ganzen Feed ab
  (`bad_index`), mit allen Paketen aller Quellen.
- Aus dem Feed verschwindet nie ein Paket. Nimmt eine Quelle ein Paket heraus
  oder wird eine Quelle entfernt, bleibt es mit `"withdrawn": true` stehen,
  samt Archiv. Ist eine Quelle nicht erreichbar, bleiben ihre zuletzt geladenen
  Pakete unverändert.
- Steht dieselbe Paket-ID in mehreren Quellen, gilt die Quelle weiter oben. Die
  Reihenfolge lässt sich im Admin ändern.
- `/` liefert Browsern die öffentliche Seite und allen anderen den Index.
- Die öffentliche Seite spricht Deutsch und Englisch. Deutsch bekommt, wessen
  Browser Deutsch vor Englisch nennt, alle anderen Englisch. Oben rechts lässt
  sich umschalten; die Wahl hält ein Cookie (`__Host-sprache`) ein Jahr. Die
  Admin-Seiten bleiben deutsch.
- Auf der öffentlichen Seite klappt jedes Paket auf: Beschreibung (`summary`),
  die Rechte aus dem Manifest (`capabilities`), Autor und Lizenz, so wie die
  Quelle sie liefert.

## Admin nur aus dem Tailnet

`/admin` antwortet nur Absendern aus dem Tailnet (`100.64.0.0/10`,
`fd7a:115c:a1e0::/48`), allen anderen mit 404 wie jede unbekannte Seite. Die
öffentliche Seite verlinkt den Admin nicht. Den Absender prüft der Dienst an
`X-Echte-IP`, die nur Caddy setzt.

Damit Anfragen aus dem Tailnet auch über Tailscale kommen, löst Split-DNS den
Namen dort auf die Tailscale-Adresse des Servers auf:
- dnsmasq lauscht auf der Tailscale-Adresse des Servers, der Eintrag steht in
  `/etc/dnsmasq.d/cs-sammelrepo.conf`.
- In der Tailscale-Konsole steht unter DNS → Nameservers diese Adresse als
  Nameserver, beschränkt auf die Domain `cs.appenetic.de`.

Caddy bedient den Namen auf allen Adressen mit demselben Zertifikat. Feed und
Startseite kommen im Tailnet genauso, nur eben über Tailscale.

## Statistik

Die Autos rufen den Feed nicht selbst ab. Index und Archive holt ein Server
von CoilShift (Kennung `coilshift-repository-fetcher`) und verteilt sie an die
Autos. Er schickt keine Kennung des Autos mit. Wie viele Autos das Sammel-Repo
nutzen und wo sie sind, lässt sich also nicht messen.

Admin → Statistik zeigt deshalb nur, was sich messen lässt:
- die Index-Abrufe pro Tag, aufgeteilt nach Software
- die Archiv-Downloads je Paket (CoilShift lädt jedes Archiv meist nur einmal)
- die Aufrufe der öffentlichen Seite

Gespeichert werden nur Tageszähler. Besucher der öffentlichen Seite werden mit
einem Tagesschlüssel gezählt, der um Mitternacht verfällt. Eine Adresse wird
nie gespeichert.

## Betrieb

- Server `root@159.69.252.1`, Dienst `cs-sammelrepo.service` (systemd,
  `DynamicUser`, lauscht nur auf `127.0.0.1:7356`).
  Protokoll: `journalctl -u cs-sammelrepo`.
- Binary und Benutzerdatei liegen in `/srv/sammelrepo/`, Zustand, Pool und
  Statistik in `/var/lib/cs-sammelrepo/`.
  `indexe/` hält die letzten 30 veröffentlichten Indexe. Meldet das Auto
  `bad_index`, zeigt ein Diff gegen den letzten angenommenen Index, was sich
  geändert hat.
- TLS und Weiterleitung macht der Caddy im Container `dachterrasse`. Der Block
  steht in `/srv/dachterrasse/Caddyfile` (Vorlage: `deploy/Caddyfile.block`),
  das Zertifikat kommt per TLS-ALPN. Nach einer Änderung am Caddyfile:
  `docker restart dachterrasse`. Das kostet alle Seiten dort ein paar Sekunden.
- DNS: A- und AAAA-Record `cs.appenetic.de` bei INWX.

### Update einspielen

```
GO=/pfad/zu/go services/sammelrepo/deploy.sh
```

Das Skript führt vet und die Tests aus, baut für linux/amd64, kopiert Binary
und Unit und startet den Dienst neu.

### Passwort ändern oder Benutzer anlegen

```
ssh -t root@159.69.252.1 '/srv/sammelrepo/cs-sammelrepo passwort sascha && systemctl restart cs-sammelrepo'
```

Nach einer Passwortänderung gelten alte Anmeldungen nicht mehr.

### Ersteinrichtung auf einem neuen Server

1. `install -d -m 0755 /srv/sammelrepo` und das Binary dorthin kopieren.
2. `/srv/sammelrepo/cs-sammelrepo passwort sascha` legt `/srv/sammelrepo/benutzer` an.
3. `deploy.sh` ausführen. Es installiert die Unit, aktiviert den Dienst und startet ihn.
4. `deploy/Caddyfile.block` an das Caddyfile hängen, mit einem
   `caddy:2`-Wegwerfcontainer prüfen (`caddy validate`) und Caddy neu starten.
5. Für den Admin: Split-DNS wie oben unter „Admin nur aus dem Tailnet“.

## Entwicklung

```
go test ./...
```

Nur Standardbibliothek, Go 1.25 oder neuer. Die Tests spielen Quellen mit
`httptest` nach. Sie prüfen das byte-genaue Durchreichen (auch mit `<`, `&`,
U+2028 und Escape-Folgen), das Zurückziehen, Fehler einer Quelle, kaputte
Einträge, die Reihenfolge, das Aufräumen des Pools, die Sperre gegen eigene
und private Netze, Login, CSRF, den Admin nur aus dem Tailnet, die Seiten und
ihre Sprachen.
