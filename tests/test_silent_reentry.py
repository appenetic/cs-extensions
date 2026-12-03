"""The helpers Silent Reentry gives its script, against a fake curl (Bash 3.2).

The service itself is not run: whatever script goes between its markers may
loop for good.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'packages/silent-reentry/lib/reentry.sh'

# Records each call's arguments; the first FAKE_FAILS calls fail as curl --fail does.
FAKE_CURL = '''#!/bin/bash
n=$(cat "$FAKE_DIR/n" 2>/dev/null || echo 0)
echo $((n + 1)) > "$FAKE_DIR/n"
printf '%s\\n' "$@" > "$FAKE_DIR/call.$n"
[ "$n" -ge "${FAKE_FAILS:-0}" ] || exit 22
'''


class Helpers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / 'bin').mkdir()
        (self.dir / 'run').mkdir()
        curl = self.dir / 'bin/curl'
        curl.write_text(FAKE_CURL)
        curl.chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def bash(self, commands, fails=0):
        env = dict(os.environ, PATH=str(self.dir / 'bin') + ':' + os.environ['PATH'], FAKE_DIR=self.tmp.name,
                   FAKE_FAILS=str(fails), CSDK_API_SOCKET=str(self.dir / 'api.sock'), CSDK_TOKEN='old-token',
                   CSDK_RUN=str(self.dir / 'run'))
        return subprocess.run(['/bin/bash', '-c', '. "$1"; ' + commands, 'test', str(LIB)],
                              env=env, capture_output=True, text=True, timeout=10)

    def calls(self):
        calls = []
        for path in sorted(self.dir.glob('call.*'), key=lambda p: int(p.suffix[1:])):
            args = path.read_text().split('\n')[:-1]
            method = args[args.index('-X') + 1]
            url = next(a for a in args if a.startswith('http://csdk/'))
            body = args[args.index('--data-binary') + 1] if '--data-binary' in args else None
            calls.append((method, url, body))
        return calls

    def test_api_call(self):
        result = self.bash('csdk_api GET /dv/VAPI_isLocked; csdk_api PUT /kv/a \'{"value":"a b"}\'')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [('GET', 'http://csdk/v1/dv/VAPI_isLocked', None),
                                        ('PUT', 'http://csdk/v1/kv/a', '{"value":"a b"}')])
        args = (self.dir / 'call.0').read_text().split('\n')
        self.assertEqual(args[args.index('--unix-socket') + 1], str(self.dir / 'api.sock'))
        self.assertIn('Authorization: Bearer old-token', args)

    def test_status_goes_out_only_when_it_changes(self):
        result = self.bash("csdk_status ok 'a'; csdk_status ok 'a'; csdk_status ok 'b'; csdk_status ok 'b';"
                           " csdk_status failed 'b'")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [('PUT', 'http://csdk/v1/status', '{"state":"ok","reason":"a"}'),
                                        ('PUT', 'http://csdk/v1/status', '{"state":"ok","reason":"b"}'),
                                        ('PUT', 'http://csdk/v1/status', '{"state":"failed","reason":"b"}')])

    def test_failed_status_goes_out_again(self):
        # A failed call neither stops a `set -e` script nor counts as sent.
        result = self.bash("set -e; csdk_status ok 'a'; csdk_status ok 'a'; csdk_status ok 'a'", fails=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.calls()), 2)

    def test_outdated_only_with_a_new_token(self):
        token = self.dir / 'run/token'
        for content, outdated in [(None, False), ('', False), ('old-token', False), ('old-token\n', False),
                                  ('new-token', True), ('new-token\n', True)]:
            with self.subTest(content=content):
                if content is None:
                    token.unlink(missing_ok=True)
                else:
                    token.write_text(content)
                result = self.bash('csdk_outdated')
                self.assertEqual(result.returncode == 0, outdated)
                self.assertEqual(result.stderr, '')
        self.assertEqual(self.calls(), [])


if __name__ == '__main__':
    unittest.main()
