"""ISA Chime Off's hooks against a fake CoilShift daemon (Bash 3.2 on the car).

The fake curl answers the car API the way the hooks call it and logs each call.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / 'packages/isa-chime-off/hooks'
NAME = '/v1/dv/GUI_ISASpeedingChimeMuted'

# FAKE_DV is the HTTP code for the DataValue route, or "down" for no daemon.
FAKE_CURL = '''#!{python} -I
import json, os, sys
args, method, url, body, out = sys.argv[1:], 'GET', '', '', ''
i = 0
while i < len(args):
    a = args[i]
    if a == '-X':
        method = args[i + 1]
    elif a == '--data-binary':
        body = args[i + 1]
    elif a == '-w':
        out = args[i + 1]
    elif a in ('-H', '--unix-socket', '--max-time', '-o'):
        pass
    else:
        if a.startswith('http://csdk'):
            url = a
        i += 1
        continue
    i += 2
path = url[len('http://csdk'):]
with open(os.environ['FAKE_LOG'], 'a') as f:
    f.write(json.dumps([method, path, body]) + '\\n')
answer = os.environ['FAKE_DV'] if path.startswith('/v1/dv/') else '200'
if answer == 'down':
    sys.stdout.write(out.replace('%{{http_code}}', '000'))
    sys.exit(7)
sys.stdout.write(out.replace('%{{http_code}}', answer))
'''


class IsaChimeOff(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        bin_dir = self.tmp / 'bin'
        bin_dir.mkdir()
        curl = bin_dir / 'curl'
        curl.write_text(FAKE_CURL.format(python=sys.executable))
        curl.chmod(0o755)
        self.log = self.tmp / 'calls'
        self.env = {'PATH': f'{bin_dir}:/usr/bin:/bin', 'FAKE_LOG': str(self.log), 'CSDK_API_SOCKET': '/nonexistent',
                    'CSDK_TOKEN': 'token', 'CSDK_RUN': str(self.tmp)}

    def run_hook(self, name, dv='200'):
        result = subprocess.run(['bash', str(HOOKS / name)], env=dict(self.env, FAKE_DV=dv), capture_output=True,
                                text=True, timeout=20)
        calls = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        return result.returncode, calls

    def test_apply_holds_the_mute_and_sends_no_status(self):
        code, calls = self.run_hook('apply.sh')
        self.assertEqual(code, 0)
        # One call: every status would rewrite CoilShift's state file on flash.
        self.assertEqual(len(calls), 1)
        method, path, body = calls[0]
        self.assertEqual((method, path), ('PUT', NAME))
        self.assertEqual(json.loads(body), {'value': 'true', 'hold': True})

    def test_a_car_without_the_value_is_unsupported(self):
        code, calls = self.run_hook('apply.sh', dv='404')
        self.assertEqual(code, 0)
        self.assertEqual([c[:2] for c in calls], [['PUT', NAME], ['PUT', '/v1/status']])
        self.assertEqual(json.loads(calls[1][2])['state'], 'unsupported')

    def test_a_refusal_or_no_daemon_fails_without_blocking_the_activation(self):
        for dv in ['403', 'down']:
            code, calls = self.run_hook('apply.sh', dv=dv)
            self.assertEqual(code, 0, dv)
            self.assertEqual(json.loads(calls[-1][2])['state'], 'failed', dv)

    def test_remove_drops_the_hold(self):
        for dv in ['204', 'down']:
            code, calls = self.run_hook('remove.sh', dv=dv)
            self.assertEqual(code, 0, dv)
            self.assertEqual([c[:2] for c in calls], [['DELETE', NAME]])


if __name__ == '__main__':
    unittest.main()
