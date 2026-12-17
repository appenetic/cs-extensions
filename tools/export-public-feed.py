#!/usr/bin/env python3
"""Export only verified release artifacts, never the development checkout."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
HOME_ASSISTANT = 'com.appenetic.home-assistant'
CLAUDE = 'com.appenetic.claude'
WELCOME_ANIMATION = 'com.appenetic.welcome-animation'  # withdrawn
WELCOME_PERFORMANCE = 'com.appenetic.welcome-performance'  # withdrawn
WELCOME_LAUNCH = 'com.appenetic.welcome-launch'  # withdrawn
QUIET_VIEW = 'com.appenetic.quiet-view'
QUIET_TURN_SIGNAL = 'com.appenetic.quiet-turn-signal'
SILENT_REENTRY = 'com.appenetic.silent-reentry'
SEAT_MASSAGE = 'com.appenetic.seat-massage'
WIPERS_OFF = 'com.appenetic.wipers-off'
PASSENGER_VENT_OFF = 'com.appenetic.passenger-vent-off'
ISA_CHIME_OFF = 'com.appenetic.isa-chime-off'
# Shell lifecycle adapters are intentionally readable; application logic is ELF,
# except in the welcome packages and Silent Reentry, whose scripts are the whole
# package.
WELCOME = {
    'runtime': {'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'lib/intro.sh'},
    'directories': {'hooks', 'lib'},
    'assets': [],
}
RELEASES = {
    HOME_ASSISTANT: {
        'runtime': {
            'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'hooks/service.sh',
            'bin/bridge-linux-amd64', 'NOTICE', 'LICENSE-CoilShift-SDK', 'LICENSE-QR-Code',
            'panel/index.html', 'panel/app.js', 'panel/style.css', 'panel/settings-schema.js',
            'panel/csdk-panel.js', 'panel/csdk-panel.css',
        },
        'directories': {'hooks', 'bin', 'panel'},
        'entry': 'panel/settings-{version}.html',
        'assets': [('app', 'js'), ('style', 'css'), ('settings-schema', 'js')],
        'binary': 'bin/bridge-linux-amd64',
    },
    # No panel: the launcher tile is served by the package's own web service.
    CLAUDE: {
        'runtime': {
            'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'hooks/link.sh', 'hooks/web.sh',
            'bin/claude-linux-amd64', 'ui/card.uiml', 'NOTICE', 'LICENSE-CoilShift-SDK', 'LICENSE-QR-Code',
            'web/app.html', 'web/app.js', 'web/app.css', 'web/csdk-panel.css', 'web/icon.png',
        },
        'directories': {'hooks', 'bin', 'web', 'ui'},
        'assets': [],
        'binary': 'bin/claude-linux-amd64',
    },
    WELCOME_ANIMATION: WELCOME,
    WELCOME_PERFORMANCE: WELCOME,
    WELCOME_LAUNCH: WELCOME,
    QUIET_VIEW: {
        'runtime': {'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'hooks/web.sh', 'lib/quiet.sh',
                    'bin/quiet-linux-amd64', 'NOTICE', 'web/index.html', 'web/app.js', 'web/app.css',
                    'web/icon.png'},
        'directories': {'hooks', 'lib', 'bin', 'web'},
        'assets': [],
        'binary': 'bin/quiet-linux-amd64',
    },
    # The panel's host page only; the settings page comes from the service.
    QUIET_TURN_SIGNAL: {
        'runtime': {'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'hooks/quiet.sh',
                    'bin/quiet-turn-signal-linux-amd64', 'NOTICE'},
        'directories': {'hooks', 'bin', 'panel'},
        'entry': 'panel/settings-{version}.html',
        'assets': [],
        'binary': 'bin/quiet-turn-signal-linux-amd64',
    },
    # Shell hooks, the Go service and the app's page.
    SEAT_MASSAGE: {
        'runtime': {'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'hooks/web.sh',
                    'bin/seat-massage-linux-amd64', 'NOTICE', 'web/index.html', 'web/app.js', 'web/app.css',
                    'web/icon.png'},
        'directories': {'hooks', 'bin', 'web'},
        'assets': [],
        'binary': 'bin/seat-massage-linux-amd64',
    },
    # Shell hooks and the Go service; no page.
    PASSENGER_VENT_OFF: {
        'runtime': {'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'hooks/vents.sh',
                    'bin/passenger-vent-off-linux-amd64', 'NOTICE'},
        'directories': {'hooks', 'bin'},
        'assets': [],
        'binary': 'bin/passenger-vent-off-linux-amd64',
    },
    # Shell hooks and the Go service; no page.
    WIPERS_OFF: {
        'runtime': {'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'hooks/wipers.sh',
                    'bin/wipers-off-linux-amd64', 'NOTICE'},
        'directories': {'hooks', 'bin'},
        'assets': [],
        'binary': 'bin/wipers-off-linux-amd64',
    },
    # Two shell hooks around CoilShift's hold of one DataValue; no binary.
    ISA_CHIME_OFF: {
        'runtime': {'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh'},
        'directories': {'hooks'},
        'assets': [],
    },
    # A shell service and its helpers; no binary.
    SILENT_REENTRY: {
        'runtime': {'coilshift.json', 'hooks/apply.sh', 'hooks/remove.sh', 'hooks/reentry.sh', 'lib/reentry.sh'},
        'directories': {'hooks', 'lib'},
        'assets': [],
    },
}
PUBLIC_README = '''# Appenetic CS package feed

This export contains generated package artifacts only: the Home Assistant
Bridge, Claude Code for the MCU, the two welcome animations, the quiet view,
the quiet turn signal, the seat massage, Wipers Stay Off, Passenger Vent Off,
ISA Chime Off and Silent Reentry. The application source belongs in a separate private
repository and is not included here. The first two contain a compiled Linux
executable, their panel files and small, readable lifecycle scripts, as do the
quiet view and the seat massage with their web pages, the quiet turn signal
with its panel page and Wipers Stay Off and Passenger Vent Off with their hooks
alone; the welcome animations, ISA Chime Off and Silent Reentry are shell scripts only.
Compiled executables can still be reverse engineered.

Feed path: `cs-extensions/index.json`

`index.json`, `index.html` and `pool/<sha256>` are generated from the development
build. Package archives are content-addressed and verified against the index.
Publish only this directory to the public feed repository, never its parent.
'''


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_package(entry, repository):
    release = RELEASES.get(entry['id'])
    if not release:
        raise ValueError('Only the Home Assistant, Claude, welcome animation, quiet view, quiet turn signal, '
                         'seat massage, Wipers Stay Off, Passenger Vent Off, ISA Chime Off and Silent Reentry packages are '
                         'approved '
                         'for this feed')
    archive = entry['archive']
    sha = archive['sha256']
    if not re.fullmatch(r'[0-9a-f]{64}', sha) or archive['url'] != 'pool/' + sha:
        raise ValueError('Unsafe or non-content-addressed archive path')
    path = repository / 'pool' / sha
    if path.is_symlink():
        raise ValueError('Archive must not be a symlink')
    data = path.read_bytes()
    if digest(data) != sha or len(data) != archive['bytes']:
        raise ValueError('Archive checksum or length mismatch')
    manifest = entry['manifest']
    compact = json.dumps(manifest, separators=(',', ':'), ensure_ascii=False).encode()
    if digest(compact) != entry['manifest_sha256']:
        raise ValueError('Manifest checksum mismatch')
    if manifest['id'] != entry['id'] or manifest['version'] != entry['version']:
        raise ValueError('Manifest identity mismatch')
    release_entry = release['entry'].format(version=manifest['version']) if 'entry' in release else None
    if manifest.get('panel', {}).get('entry') != release_entry:
        raise ValueError('Expected versioned panel entry' if release_entry else 'Unexpected panel')
    versioned = '|'.join(re.escape(stem) + r'\.[0-9a-f]{12}\.' + suffix for stem, suffix in release['assets']) or '(?!)'
    seen = set()
    files = set()
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for member in tar:
            name = member.name
            parts = PurePosixPath(name).parts
            if (name in seen or not parts or name.startswith('/') or '..' in parts
                    or str(PurePosixPath(name)) != name):
                raise ValueError('Unsafe or duplicate archive member')
            seen.add(name)
            if member.isdir():
                if name not in release['directories']:
                    raise ValueError('Unexpected package directory: ' + name)
                continue
            if not member.isfile() or (name not in release['runtime'] and name != release_entry
                    and not re.fullmatch(r'panel/(' + versioned + ')', name)):
                raise ValueError('Source or unexpected file in public archive: ' + name)
            files.add(name)
        required = release['runtime'] | ({release_entry} if release_entry else set())
        if not required <= files:
            raise ValueError('Missing runtime artifacts')
        html = tar.extractfile(release_entry).read().decode() if release_entry else ''
        if release_entry and 'Oberfläche ' + manifest['version'] not in html:
            raise ValueError('Missing visible panel version')
        for source, suffix in release['assets']:
            pattern = re.escape(source) + r'\.([0-9a-f]{12})\.' + suffix
            references = re.findall(pattern, html)
            if len(references) != 1:
                raise ValueError('Expected exactly one versioned asset: ' + source + '.' + suffix)
            filename = 'panel/' + source + '.' + references[0] + '.' + suffix
            if filename not in files or digest(tar.extractfile(filename).read())[:12] != references[0]:
                raise ValueError('Versioned asset checksum mismatch: ' + source)
        if json.load(tar.extractfile('coilshift.json')) != manifest:
            raise ValueError('Embedded manifest mismatch')
        if 'binary' in release:
            binary = tar.extractfile(release['binary']).read()
            if binary[:6] != b'\x7fELF\x02\x01' or binary[18:20] != b'\x3e\x00':
                raise ValueError('Expected compiled Linux AMD64 executable')
    return sha, data


def export(repository, output):
    repository, output = Path(repository).resolve(), Path(output).absolute()
    # Refuse an existing directory: stale source/files must never hitch a ride.
    if output.exists() or output.is_symlink():
        raise ValueError('Output must be a new directory; do not export into an existing checkout')
    index = json.loads((repository / 'index.json').read_text())
    entries = [e for e in index['packages'] if e['id'] in RELEASES]
    if sorted(e['id'] for e in entries) != sorted(RELEASES):
        raise ValueError('Expected exactly one release of each approved package')
    blobs = [validate_package(e, repository) for e in entries]
    public_index = {'schema': index['schema'], 'repository': {
        'name': 'Appenetic CS Extensions',
    }, 'generated_unix': index['generated_unix'], 'packages': entries}
    encoded = (json.dumps(public_index, indent=2, ensure_ascii=False) + '\n').encode()
    # Validation completes before creating any output.
    output.mkdir(parents=True)
    feed = output / 'cs-extensions'
    (feed / 'pool').mkdir(parents=True)
    (output / '.nojekyll').write_bytes(b'')
    (output / 'README.md').write_text(PUBLIC_README)
    (feed / '.nojekyll').write_bytes(b'')
    for name in ['index.json', 'index.html']:
        (feed / name).write_bytes(encoded)
    for sha, data in blobs:
        (feed / 'pool' / sha).write_bytes(data)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New directory for a source-free public repository')
    parser.add_argument('--no-build', action='store_true', help='Validate and export the existing index')
    args = parser.parse_args()
    if not args.no_build:
        subprocess.run([sys.executable, str(ROOT / 'tools/build.py')], check=True)
    print(export(ROOT / 'repository', args.output))


if __name__ == '__main__':
    main()
