import unittest, json, subprocess, sys, pathlib
from test_planner import fixture
from engine import dispatch

class BridgeTests(unittest.TestCase):
    def test_defaults(self):
        r=dispatch({'action':'defaults'});self.assertTrue(any('available' in e for e in r['report']['errors']))
    def test_preview(self):
        r=dispatch({'action':'preview','config':fixture()});self.assertEqual(r['report']['errors'],[])
    def test_export(self):
        r=dispatch({'action':'export','config':fixture()});compile(r['protocol'],'protocol.py','exec')
    def test_blocked_export(self):
        g=dispatch({'action':'defaults'})['config']
        with self.assertRaises(ValueError):dispatch({'action':'export','config':g})
    def test_subprocess(self):
        p=subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name('engine.py'))],input=json.dumps({'action':'defaults'}),capture_output=True,text=True,encoding='utf-8',check=True)
        self.assertTrue(json.loads(p.stdout)['ok'])
    def test_bad_action(self):
        with self.assertRaises(ValueError):dispatch({'action':'unknown'})
if __name__=='__main__':unittest.main()
