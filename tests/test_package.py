import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import tarfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]


def png_rgba(path):
    """Width, height and the RGBA rows of an 8-bit RGBA PNG without interlacing."""
    data = Path(path).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not a PNG')
    i, idat = 8, b''
    while i < len(data):
        n, kind = struct.unpack('>I4s', data[i:i + 8])
        body = data[i + 8:i + 8 + n]
        if kind == b'IHDR':
            width, height, depth, colour, _, _, interlace = struct.unpack('>IIBBBBB', body)
        elif kind == b'IDAT':
            idat += body
        i += 12 + n
    if (depth, colour, interlace) != (8, 6, 0):
        raise ValueError('not 8-bit RGBA without interlacing')
    raw, stride = zlib.decompress(idat), width * 4
    rows, prev = [], bytearray(stride)
    for y in range(height):
        kind = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a, b = line[x - 4] if x >= 4 else 0, prev[x]
            c = prev[x - 4] if x >= 4 else 0
            if kind == 1:
                line[x] = (line[x] + a) & 255
            elif kind == 2:
                line[x] = (line[x] + b) & 255
            elif kind == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line))
        prev = line
    return width, height, rows


class Package(unittest.TestCase):
    def test_archive_index_and_deterministic_build(self):
        def build():
            subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
            index = (ROOT / 'repository/index.json').read_bytes()
            entry = json.loads(index)['packages'][0]
            archive = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
            return index, entry, archive
        index, entry, archive = build()
        self.assertEqual(hashlib.sha256(archive).hexdigest(), entry['archive']['sha256'])
        self.assertEqual(len(archive), entry['archive']['bytes'])
        manifest = entry['manifest']
        compact = json.dumps(manifest, separators=(',', ':'), ensure_ascii=False).encode()
        self.assertEqual(hashlib.sha256(compact).hexdigest(), entry['manifest_sha256'])
        self.assertFalse(next(s for s in manifest['settings'] if s['id'] == 'enabled')['default'])
        self.assertNotIn('dv.write.any', manifest['capabilities'])
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            names = tar.getnames()
            self.assertEqual(names, sorted(names))
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(json.load(tar.extractfile('coilshift.json')), manifest)
            for member in tar:
                self.assertTrue(member.isfile() or member.isdir())
                self.assertEqual(member.mtime, 0)
                self.assertEqual((member.uid, member.gid), (0, 0))
                self.assertNotIn('..', Path(member.name).parts)
            for hook in [manifest['hooks']['apply'], manifest['hooks']['remove']] + manifest['hooks']['service']:
                self.assertEqual(tar.getmember(hook['run']).mode, 0o755)
        next_index, next_entry, next_archive = build()
        self.assertEqual(index, next_index)
        self.assertEqual(archive, next_archive)

    def test_hook_dbus_calls_are_declared(self):
        # Since release 65 CoilShift refuses every D-Bus call a package does not
        # declare as dbus.call:<destination>/<interface>.<method>.
        for manifest_path in sorted(ROOT.glob('packages/*/coilshift.json')):
            package = manifest_path.parent
            capabilities = json.loads(manifest_path.read_text())['capabilities']
            for script in sorted(package.glob('hooks/*.sh')) + sorted(package.glob('lib/*.sh')):
                text = re.sub(r'\\\n\s*', ' ', script.read_text())
                for line in text.splitlines():
                    if line.lstrip().startswith('#') or 'dbus-send' not in line:
                        continue
                    dest = re.search(r'--dest=(\S+)', line).group(1)
                    method = re.search(r'--dest=\S+\s+/\S+\s+(\S+)', line).group(1)
                    with self.subTest(script=str(script.relative_to(ROOT))):
                        self.assertIn('dbus.call:' + dest + '/' + method, capabilities)

    def test_home_assistant_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.home-assistant')
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        self.assertEqual(len(data), entry['archive']['bytes'])
        self.assertEqual({s['id'] for s in entry['manifest']['settings'] if s['type'] == 'secret'},
                         {'password', 'access_token'})
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            binary = archive.extractfile('bin/bridge-linux-amd64').read()
            self.assertEqual(binary[:4], b'\x7fELF')
            self.assertEqual(archive.getmember('hooks/service.sh').mode, 0o755)
            self.assertIn('panel/index.html', archive.getnames())
            self.assertIn('panel/app.js', archive.getnames())
            entry_html = entry['manifest']['panel']['entry']
            self.assertIn(entry_html, archive.getnames())
            self.assertIn('Oberfläche ' + entry['version'], archive.extractfile(entry_html).read().decode())
            self.assertIn('panel', entry['manifest']['capabilities'])
            self.assertFalse(any(n.endswith('.pyc') or '__pycache__' in n for n in archive.getnames()))
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), entry['manifest'])

    def test_claude_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.claude')
        manifest = entry['manifest']
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        # A tile ID on the car is the package ID with dashes plus the tile: letters and dashes only.
        self.assertRegex(manifest['id'].replace('.', '-') + '.' + manifest['tile']['id'], r'^[a-z-]+\.[a-z-]+$')
        self.assertEqual(manifest['web'][0]['service'], 'web')
        self.assertFalse(any(c.startswith('dv.write') for c in manifest['capabilities']))
        self.assertNotIn('requires', manifest, 'a missing UI host must not make the package unsupported')
        self.assertNotIn('panel', manifest, 'the app is the launcher tile; no tab in the CoilShift app')
        self.assertNotIn('panel', manifest['capabilities'])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            names = set(archive.getnames())
            binary = archive.extractfile('bin/claude-linux-amd64').read()
            self.assertEqual(binary[:4], b'\x7fELF')
            for hook in ['hooks/apply.sh', 'hooks/remove.sh', 'hooks/link.sh', 'hooks/web.sh']:
                self.assertEqual(archive.getmember(hook).mode, 0o755)
            for name in ['web/app.html', 'web/app.js', 'web/app.css', 'web/icon.png', 'ui/card.uiml', manifest['tile']['icon']]:
                self.assertIn(name, names)
            self.assertFalse(any(n.startswith('panel') for n in names))
            self.assertFalse(any(n.endswith(('.go', '.md', '.mjs', '.py')) for n in names))
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_welcome_archives(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        # Its settings were unreachable; it stays in the index as published, withdrawn.
        old = next(e for e in entries if e['id'] == 'com.appenetic.welcome-animation')
        self.assertIs(old['withdrawn'], True)
        self.assertEqual((old['version'], old['archive']['sha256'][:12]), ('0.1.0-alpha.1', '802d61188bf3'))
        self.assertEqual(hashlib.sha256((ROOT / 'repository' / old['archive']['url']).read_bytes()).hexdigest(),
                         old['archive']['sha256'])
        # Withdrawn on 2026-12-17 (CoilShift 65 left it nothing to do): its
        # last release stays in the index as published, withdrawn.
        perf = next(e for e in entries if e['id'] == 'com.appenetic.welcome-performance')
        self.assertIs(perf['withdrawn'], True)
        self.assertEqual((perf['version'], perf['archive']['sha256'][:12]), ('0.1.0-alpha.3', '6ddb7997a814'))
        self.assertIs(next(e for e in entries if e['id'] == 'com.appenetic.welcome-launch')['withdrawn'], False)
        for kind in ['performance', 'launch']:
            entry = next(e for e in entries if e['id'] == 'com.appenetic.welcome-' + kind)
            manifest = entry['manifest']
            data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
            # Overlays and a parked UI restart only: no DataValue is written.
            self.assertEqual(manifest['capabilities'], ['overlay', 'restart:ui'])
            # A failing early hook held back CoilShift 65's activation of every
            # patch on the car; this one runs late.
            self.assertEqual(manifest['hooks']['apply']['phase'], 'late')
            self.assertNotIn('service', manifest['hooks'])
            self.assertNotIn('settings', manifest)
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                self.assertEqual(sorted(archive.getnames()),
                                 ['coilshift.json', 'hooks', 'hooks/apply.sh', 'hooks/remove.sh', 'lib', 'lib/intro.sh'])
                for hook in ['hooks/apply.sh', 'hooks/remove.sh']:
                    self.assertEqual(archive.getmember(hook).mode, 0o755)
                self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_sdk_enum_tokens(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('builder', ROOT / 'tools/build.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        for path in (ROOT / 'packages').glob('*/coilshift.json'):
            builder.validate_settings(json.loads(path.read_text()))
        manifest = json.loads((ROOT / 'packages/home-assistant/coilshift.json').read_text())
        self.assertEqual(set(manifest['panel']['settings']),
                         {manifest['id'] + '.' + s['id'] for s in manifest['settings']})
        manifest['panel']['settings'].append('other.package.password')
        with self.assertRaisesRegex(ValueError, 'belong'):
            builder.validate_settings(manifest)
        with self.assertRaisesRegex(ValueError, 'speed_unit'):
            builder.validate_settings({'settings': [{'id': 'speed_unit', 'type': 'enum',
                'values': [{'value': 'km/h'}, {'value': 'm/s'}], 'default': 'km/h'}]})

    def test_quiet_view_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.quiet-view')
        manifest = entry['manifest']
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        # It reads DataValues and writes none; its tile comes from the apply hook; no
        # settings CoilShift would never show.
        self.assertFalse([c for c in manifest['capabilities'] if c.startswith('dv.write')])
        self.assertIn('tile', manifest['capabilities'])
        self.assertNotIn('tile', manifest)
        self.assertNotIn('settings', manifest)
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            self.assertEqual(sorted(archive.getnames()),
                             ['NOTICE', 'bin', 'bin/quiet-linux-amd64', 'coilshift.json', 'hooks', 'hooks/apply.sh',
                              'hooks/remove.sh', 'hooks/web.sh', 'lib', 'lib/quiet.sh', 'web', 'web/app.css',
                              'web/app.js', 'web/icon.png', 'web/index.html'])
            for hook in ['hooks/apply.sh', 'hooks/remove.sh', 'hooks/web.sh']:
                self.assertEqual(archive.getmember(hook).mode, 0o755)
            # A static x86-64 Linux binary; the Go source stays private.
            binary = archive.extractfile('bin/quiet-linux-amd64').read()
            self.assertEqual((binary[:6], binary[18:20]), (b'\x7fELF\x02\x01', b'\x3e\x00'))
            self.assertIn(b'Go license', archive.extractfile('NOTICE').read())
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_quiet_turn_signal_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.quiet-turn-signal')
        manifest = entry['manifest']
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        # It reads DataValues and writes none. Its one setting lives on its own page:
        # CoilShift shows repository packages no settings.
        self.assertFalse([c for c in manifest['capabilities'] if c.startswith('dv.write')])
        self.assertNotIn('settings', manifest)
        self.assertEqual(manifest['panel']['permissions'], ['data'])
        # CoilShift starts a service in the browser's namespace, where the
        # settings page has to be, only when the manifest's web entry names it;
        # since release 65 the hook may not enter it itself.
        self.assertEqual([s['id'] for s in manifest['hooks']['service']], ['web'])
        self.assertEqual(manifest['web'], [{'name': 'app', 'service': 'web'}])
        for capability in ['dbus.call:com.tesla.Debug/com.tesla.Debug.get_data_value',
                           'dbus.call:com.tesla.AudiodService/com.tesla.AudiodService.chime_mute']:
            self.assertIn(capability, manifest['capabilities'])
        page = manifest['panel']['entry']
        self.assertEqual(page, 'panel/settings-' + entry['version'] + '.html')
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            self.assertEqual(sorted(archive.getnames()),
                             ['NOTICE', 'bin', 'bin/quiet-turn-signal-linux-amd64', 'coilshift.json', 'hooks',
                              'hooks/apply.sh', 'hooks/quiet.sh', 'hooks/remove.sh', 'panel', page])
            for hook in ['hooks/apply.sh', 'hooks/remove.sh', 'hooks/quiet.sh']:
                self.assertEqual(archive.getmember(hook).mode, 0o755)
            html = archive.extractfile(page).read().decode()
            self.assertIn('Oberfläche ' + entry['version'], html)
            # The panel frames only the service's own page on 127.0.0.1.
            self.assertIn("url.hostname !== '127.0.0.1'", html)
            # Removing the package unmutes the amplifier's turn signal channel.
            self.assertIn(b'chime_mute int32:1 int32:0', archive.extractfile('hooks/remove.sh').read())
            self.assertNotIn(b'nsenter', archive.extractfile('hooks/quiet.sh').read())
            # A static x86-64 Linux binary; the Go source stays private.
            binary = archive.extractfile('bin/quiet-turn-signal-linux-amd64').read()
            self.assertEqual((binary[:6], binary[18:20]), (b'\x7fELF\x02\x01', b'\x3e\x00'))
            self.assertIn(b'Go license', archive.extractfile('NOTICE').read())
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_silent_reentry_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.silent-reentry')
        manifest = entry['manifest']
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        # A shell service and nothing else: no settings CoilShift would never show,
        # no panel, no binary.
        self.assertNotIn('settings', manifest)
        self.assertNotIn('panel', manifest)
        self.assertEqual(manifest['hooks']['service'],
                         [{'id': 'reentry', 'run': 'hooks/reentry.sh', 'restart': 'on-failure'}])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            self.assertEqual(sorted(archive.getnames()),
                             ['coilshift.json', 'hooks', 'hooks/apply.sh', 'hooks/reentry.sh', 'hooks/remove.sh',
                              'lib', 'lib/reentry.sh'])
            for hook in ['hooks/apply.sh', 'hooks/remove.sh', 'hooks/reentry.sh']:
                self.assertEqual(archive.getmember(hook).mode, 0o755)
            # The script goes between the markers; the frame around it stays.
            service = archive.extractfile('hooks/reentry.sh').read().decode()
            self.assertIn('. "$CSDK_PACKAGE_DIR/lib/reentry.sh"', service)
            self.assertLess(service.index('SILENT_REENTRY_SCRIPT ANFANG'), service.index('SILENT_REENTRY_SCRIPT ENDE'))
            self.assertTrue(service.rstrip().endswith('exit 0'))
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_isa_chime_off_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.isa-chime-off')
        manifest = entry['manifest']
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        # CoilShift holds the value: no service, and a write of exactly this one
        # DataValue. A failing early hook held back CoilShift 65's activation of
        # every patch on the car; this one runs late.
        self.assertEqual(manifest['capabilities'], ['dv.write:GUI_ISASpeedingChimeMuted'])
        self.assertNotIn('service', manifest['hooks'])
        self.assertNotIn('settings', manifest)
        self.assertEqual(manifest['hooks']['apply']['phase'], 'late')
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            self.assertEqual(sorted(archive.getnames()), ['coilshift.json', 'hooks', 'hooks/apply.sh', 'hooks/remove.sh'])
            for hook in ['hooks/apply.sh', 'hooks/remove.sh']:
                self.assertEqual(archive.getmember(hook).mode, 0o755)
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_seat_massage_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.seat-massage')
        manifest = entry['manifest']
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        # Its own tile and page; no settings CoilShift would never show. Since
        # CoilShift release 65 a write over D-Bus needs dv.write for exactly
        # that value: the two lumbar requests and nothing else.
        self.assertNotIn('settings', manifest)
        self.assertEqual([c for c in manifest['capabilities'] if c.startswith('dv.write')],
                         ['dv.write:GUI_frontLeftSeatLumbarSupportRequest',
                          'dv.write:GUI_frontLeftSeatLumbarHeightRequest'])
        self.assertEqual(manifest['tile'], {'id': 'app', 'title': 'Massage', 'icon': 'web/icon.png', 'url': 'web:app'})
        self.assertEqual(manifest['hooks']['service'], [{'id': 'web', 'run': 'hooks/web.sh', 'restart': 'on-failure'}])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            self.assertEqual(sorted(archive.getnames()),
                             ['NOTICE', 'bin', 'bin/seat-massage-linux-amd64', 'coilshift.json', 'hooks',
                              'hooks/apply.sh', 'hooks/remove.sh', 'hooks/web.sh', 'web', 'web/app.css',
                              'web/app.js', 'web/icon.png', 'web/index.html'])
            for hook in ['hooks/apply.sh', 'hooks/remove.sh', 'hooks/web.sh']:
                self.assertEqual(archive.getmember(hook).mode, 0o755)
            # Removing the package releases both lumbar requests, whatever a
            # killed service left standing.
            remove = archive.extractfile('hooks/remove.sh').read()
            for name in [b'GUI_frontLeftSeatLumbarSupportRequest', b'GUI_frontLeftSeatLumbarHeightRequest']:
                self.assertIn(name, remove)
            self.assertIn(b'string:None', remove)
            # The page loads no inline script or style, which its CSP forbids.
            html = archive.extractfile('web/index.html').read().decode()
            self.assertNotIn('<script>', html)
            self.assertNotIn('style=', html)
            self.assertNotIn('<style', html)
            # A static x86-64 Linux binary; the Go source stays private.
            binary = archive.extractfile('bin/seat-massage-linux-amd64').read()
            self.assertEqual((binary[:6], binary[18:20]), (b'\x7fELF\x02\x01', b'\x3e\x00'))
            self.assertIn(b'Go license', archive.extractfile('NOTICE').read())
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_wipers_off_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.wipers-off')
        manifest = entry['manifest']
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        # A service and nothing else: no settings CoilShift would never show, no
        # page. The service reads and writes over D-Bus itself; since CoilShift
        # release 65 it declares each call, and the write only for the wiper
        # request.
        self.assertNotIn('settings', manifest)
        self.assertNotIn('panel', manifest)
        self.assertNotIn('tile', manifest)
        self.assertEqual(manifest['capabilities'],
                         ['service', 'dv.read', 'dbus.call:com.tesla.Debug/com.tesla.Debug.get_data_value',
                          'dbus.call:com.tesla.Debug/com.tesla.Debug.set_data_value', 'dv.write:GUI_wiperRequest'])
        self.assertEqual(manifest['hooks']['service'],
                         [{'id': 'wipers', 'run': 'hooks/wipers.sh', 'restart': 'on-failure'}])
        # The listing has to say what the package costs: no wipers in rain.
        self.assertIn('In rain the wipers then stay off during FSD', manifest['summary'])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            self.assertEqual(sorted(archive.getnames()),
                             ['NOTICE', 'bin', 'bin/wipers-off-linux-amd64', 'coilshift.json', 'hooks',
                              'hooks/apply.sh', 'hooks/remove.sh', 'hooks/wipers.sh'])
            for hook in ['hooks/apply.sh', 'hooks/remove.sh', 'hooks/wipers.sh']:
                self.assertEqual(archive.getmember(hook).mode, 0o755)
            # The binary runs from the executable tmpfs, never from package storage.
            service = archive.extractfile('hooks/wipers.sh').read()
            self.assertIn(b'exec "$CSDK_RUN/wipers-off"', service)
            # A static x86-64 Linux binary; the Go source stays private.
            binary = archive.extractfile('bin/wipers-off-linux-amd64').read()
            self.assertEqual((binary[:6], binary[18:20]), (b'\x7fELF\x02\x01', b'\x3e\x00'))
            self.assertIn(b'Go license', archive.extractfile('NOTICE').read())
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_passenger_vent_off_archive(self):
        subprocess.run(['python3', 'tools/build.py'], cwd=ROOT, check=True, capture_output=True)
        entries = json.loads((ROOT / 'repository/index.json').read_text())['packages']
        entry = next(e for e in entries if e['id'] == 'com.appenetic.passenger-vent-off')
        manifest = entry['manifest']
        data = (ROOT / 'repository' / entry['archive']['url']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry['archive']['sha256'])
        # A service and nothing else: no settings CoilShift would never show, no
        # page. The service reads and writes over D-Bus itself; since CoilShift
        # release 65 it declares each call, and the write only for the vents.
        self.assertNotIn('settings', manifest)
        self.assertNotIn('panel', manifest)
        self.assertNotIn('tile', manifest)
        self.assertEqual(manifest['capabilities'],
                         ['service', 'dv.read', 'dbus.call:com.tesla.Debug/com.tesla.Debug.get_data_value',
                          'dbus.call:com.tesla.Debug/com.tesla.Debug.set_data_value',
                          'dv.write:GUI_hvacActiveVentsRequest'])
        self.assertEqual(manifest['hooks']['service'],
                         [{'id': 'vents', 'run': 'hooks/vents.sh', 'restart': 'on-failure'}])
        # The listing names the modes the package leaves alone.
        self.assertIn('Dog Mode and Bioweapon Defense stay as Tesla sets them', manifest['summary'])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            self.assertEqual(sorted(archive.getnames()),
                             ['NOTICE', 'bin', 'bin/passenger-vent-off-linux-amd64', 'coilshift.json', 'hooks',
                              'hooks/apply.sh', 'hooks/remove.sh', 'hooks/vents.sh'])
            for hook in ['hooks/apply.sh', 'hooks/remove.sh', 'hooks/vents.sh']:
                self.assertEqual(archive.getmember(hook).mode, 0o755)
            # The binary runs from the executable tmpfs, never from package storage.
            service = archive.extractfile('hooks/vents.sh').read()
            self.assertIn(b'exec "$CSDK_RUN/passenger-vent-off"', service)
            # A static x86-64 Linux binary; the Go source stays private.
            binary = archive.extractfile('bin/passenger-vent-off-linux-amd64').read()
            self.assertEqual((binary[:6], binary[18:20]), (b'\x7fELF\x02\x01', b'\x3e\x00'))
            self.assertIn(b'Go license', archive.extractfile('NOTICE').read())
            self.assertEqual(json.load(archive.extractfile('coilshift.json')), manifest)

    def test_launcher_icons_match_teslas(self):
        # Tesla's own launcher icons are 180 px files with the icon on the middle
        # 88 x 88 px (from 46 px, corners about 11 px) and the rest transparent;
        # one that fills more looks up to twice their size in the launcher.
        for package in ['claude', 'quiet-view', 'seat-massage']:
            width, height, rows = png_rgba(ROOT / 'packages' / package / 'web/icon.png')
            self.assertEqual((width, height), (180, 180), package)
            alpha = lambda x, y: rows[y][x * 4 + 3]
            outside = [(x, y) for y in range(height) for x in range(width)
                       if not (46 <= x < 134 and 46 <= y < 134) and alpha(x, y)]
            self.assertEqual(outside, [], package)
            self.assertEqual([alpha(x, y) for x, y in [(90, 90), (47, 90), (132, 90), (90, 47), (90, 132)]],
                             [255] * 5, package)

    def test_summaries_fit_the_coilshift_index(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('builder', ROOT / 'tools/build.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        for path in (ROOT / 'packages').glob('*/coilshift.json'):
            builder.validate_text(json.loads(path.read_text()))
        with self.assertRaisesRegex(ValueError, 'Summary'):
            builder.validate_text({'id': 'x', 'summary': 'ä' * 140})

    def test_shell_syntax(self):
        for path in (ROOT / 'packages').rglob('*.sh'):
            subprocess.run(['/bin/bash', '-n', str(path)], check=True)


if __name__ == '__main__':
    unittest.main()
