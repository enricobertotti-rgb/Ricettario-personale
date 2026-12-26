"""Offline R28. Exercise the workflow's own Python, conditions and bash entry guard."""
import io
import json
import os
import pathlib
import subprocess
import textwrap
import unittest
import urllib.request
from contextlib import nullcontext
from types import SimpleNamespace as NS
from unittest.mock import patch

WF = '.github/workflows/sapore-private-writer-public-runner.yml'
ROOT = pathlib.Path(__file__).resolve().parents[2]
REPO = 'enricobertotti-rgb/Ricettario-personale'
SHA = 'a'*40
PARENT = 'b'*40
MSG = 'ops(sapore): process private inbox R28'
NONCE = 'studio-v1-'+'f'*64
MID = 'stand-aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
URL = 'https://raw.githubusercontent.com/'+REPO+'/'
def payload(nonce):
    return json.dumps(dict(schema='sapore.r28.run-signal.v1',nonce=nonce)).encode()

def inline(step):
    return textwrap.dedent(step.split("<<'PY'\n",1)[1].split('\n          PY',1)[0])

def cond(step, **values):
    # Only the conditions in the checked-in steps, using equality, &&, ||.
    expr=step.split('        if: ',1)[1].split('\n        ',1)
    if expr[0]=='>-':
        s=step.split('        if: >-\n',1)[1].split('\n        shell:',1)[0]
    else:
        s=expr[0]
    ctx=NS(**{k:NS(outputs=NS(**v)) for k,v in values.items()})
    return eval(' '.join(s.split()).replace('&&',' and ').replace('||',' or '),
                {'__builtins__':{}},{'steps':ctx})

class Sink(io.StringIO):
    def close(self): pass

class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yml=(ROOT/WF).read_text()
        cls.steps=cls.yml.split('\n    steps:',1)[1].split('\n      - ')[1:]
        cls.route,cls.admit,cls.upload=cls.steps[:3]
        cls.guard=next(s for s in cls.steps if 'id: execute\n' in s)
        cls.pin=next(s for s in cls.steps if s.startswith('name: Verify R28 code'))
    def setUp(self):
        self.env=dict(GITHUB_EVENT_NAME='push',GITHUB_EVENT_PATH='event',GITHUB_RUN_ATTEMPT='1',
          GITHUB_ACTOR='example',GITHUB_TRIGGERING_ACTOR='example',GITHUB_ACTOR_ID='341165230',
          GITHUB_REPOSITORY_ID='1442857182',GITHUB_REPOSITORY=REPO,GITHUB_RUN_ID='123',
          GITHUB_SHA=SHA,GITHUB_REF='refs/heads/main',GITHUB_WORKFLOW_REF=REPO+'/'+WF+'@refs/heads/main',
          R28_MANDATE_ID=MID,R28_VERIFY_KEY='x'*43,R28_REF_PROTECTED='true',SAPORE_MODE='apply',
          STUDIO_ACTIVE='1',SAPORE_R28_ENABLED='true',GITHUB_OUTPUT='outputs',
          GITHUB_STEP_SUMMARY='summary',RUNNER_ADMISSION_PATH='meta')
        self.ev=dict(head_commit=dict(id=SHA,message=MSG),after=SHA,before=PARENT,forced=False)
        self.old=payload('curator-20261226-17H')
        self.raw=payload(NONCE)
        self.http=200
        self.redirect=False
        self.calls=[]
    def opener(self,*handlers):
        self.assertEqual(len(handlers),1)
        self.assertIsNone(handlers[0].redirect_request(None,None,None,None,None,None))
        def read(url,timeout):
            self.assertIn(url,[URL+x+'/config/sapore-r28-run.json' for x in (SHA,PARENT)])
            self.calls.append(url)
            if self.http==0:raise TimeoutError()
            body=self.raw if SHA in url else self.old
            return nullcontext(NS(status=self.http,headers={},geturl=lambda:'https://example.invalid' if self.redirect else url,
                                  read=lambda n:body[:n]))
        return NS(open=read)
    def run_step(self,source):
        sinks={k:Sink() for k in ('outputs','summary','meta')}
        with patch.dict(os.environ,self.env,clear=True), \
             patch.object(urllib.request,'build_opener',self.opener), \
             patch.object(pathlib.Path,'read_bytes',lambda p:json.dumps(self.ev).encode()), \
             patch.object(pathlib.Path,'write_text',lambda p,s:sinks[str(p)].write(s)), \
             patch('builtins.open',lambda k,mode:sinks[k]):
            exec(inline(source),{})
        return {k:s.getvalue() for k,s in sinks.items()}
    def decision(self,kind,execute,artifact):
        res=self.run_step(self.route)
        out=dict(line.split('=',1) for line in res['outputs'].splitlines())
        self.assertEqual(out['kind'],kind)
        self.assertTrue(cond(self.admit,route=out))
        self.env['R28_ROUTE_REASON']=out['reason']
        obs=self.run_step(self.admit)
        self.assertEqual(json.loads(obs['meta'])['writer_admitted'],execute and self.env['SAPORE_MODE']!='audit')
        self.assertEqual(obs['outputs'],'execute='+str(execute).lower()+'\n')
        self.assertEqual(cond(self.upload,route=out),artifact)
        self.assertEqual(cond(self.steps[3],route=out),kind!='ordinary' and not execute)
        for step in (self.steps[4],self.steps[5],self.guard):
            self.assertEqual(cond(step,admission={'execute':str(execute).lower()}),execute)
        self.assertNotIn(NONCE,res['summary']+obs['summary'])
        return out
    def test_disabled_or_empty(self):
        for gate in (None,'false','true'):
            for active in (None,'0','','false','1'):
                if (gate,active)==('true','1'):continue
                with self.subTest(gate=gate,active=active):
                    for k,v in [('SAPORE_R28_ENABLED',gate),('STUDIO_ACTIVE',active)]:
                        if v is None:self.env.pop(k,None)
                        else:self.env[k]=v
                    out=self.decision('standing',False,False)
                    self.assertEqual(out['nonce'],'')
                    self.assertEqual(out['reason'],'studio_off' if gate=='true' else 'gate_closed')
    def test_legacy(self):
        self.env['R28_MANDATE_ID']='d12v2-example'
        self.assertEqual(self.decision('studio',True,True)['nonce'],NONCE)
        self.env['STUDIO_ACTIVE']='0'
        self.decision('studio',False,True)
    def test_good_standing(self):
        self.assertEqual(self.decision('standing',True,False)['nonce'],NONCE)
    def test_ordinary(self):
        self.raw=self.old
        for active in ('','0','1'):
            self.env['STUDIO_ACTIVE']=active
            for gate in ('true','false'):
                self.env['SAPORE_R28_ENABLED']=gate
                self.decision('ordinary',gate=='true',True)
    def test_other_modes_no_read(self):
        for event,mode,go in [('schedule','apply',True),('workflow_dispatch','status',False),
                             ('workflow_dispatch','audit',True),('workflow_dispatch','finalize',True)]:
            self.env.update(GITHUB_EVENT_NAME=event,SAPORE_MODE=mode)
            self.decision('ordinary',go,True)
        self.assertEqual(self.calls,[])
    def test_workflow_only_vs_mislabeled(self):
        self.ev['head_commit']['message']='workflow audit'
        self.env['SAPORE_MODE']='audit'
        with self.assertRaises(SystemExit):self.run_step(self.route)
        self.old=self.raw
        self.decision('ordinary',True,True)
    def test_failed_public_read(self):
        for status,redirect in [(403,False),(0,False),(302,False),(200,True)]:
            self.http=status;self.redirect=redirect
            with self.assertRaises(SystemExit):self.run_step(self.route)
    def test_malformed(self):
        for raw in (b'{}',b'?'*4097,payload('Studio-v1-'+'f'*64),payload('studio-v1-'),payload(' studio-v1'),
                    payload('studio-unknown'),payload('studio-v1-x\n'),self.raw[:-1]+b',"nonce":"other"}'):
            self.raw=raw
            with self.assertRaises(SystemExit):self.run_step(self.route)
    def test_metadata(self):
        for k,v in dict(GITHUB_RUN_ATTEMPT='2',GITHUB_ACTOR_ID='42',GITHUB_TRIGGERING_ACTOR='other',
                         R28_REF_PROTECTED='false',GITHUB_REPOSITORY_ID='7',GITHUB_REF='refs/heads/other',
                         R28_VERIFY_KEY='',R28_MANDATE_ID='stand-wrong',GITHUB_WORKFLOW_REF='other').items():
            with self.subTest(k=k),patch.dict(self.env,{k:v}),self.assertRaises(SystemExit):
                self.run_step(self.route)
        self.ev['forced']=True
        with self.assertRaises(SystemExit):self.run_step(self.route)
    def test_final_shell_guard(self):
        code=textwrap.dedent(self.guard.split('        run: |\n',1)[1].split('          LOG=',1)[0])
        self.assertIn('case "$ROUTE_KIND"',code)
        for kind,expected,signal,active,accepted in [
            ('standing',NONCE,NONCE,'1',True),('studio',NONCE,'','1',False),
            ('standing',NONCE,NONCE,'',False),('standing',NONCE,NONCE[:-1]+'0','1',False),
            ('standing','','','',False),('ordinary','','','',True),('ordinary','',NONCE,'1',False),
            ('','','','',False)]:
            env=dict(self.env,ROUTE_KIND=kind,ROUTE_NONCE=expected,R28_SIGNAL=signal,R28_LEASE_ACTIVE=active)
            result=subprocess.run(['bash','-c',code+'\necho passed'],env=env,capture_output=True,check=False)
            self.assertEqual(result.returncode==0 and result.stdout==b'passed\n',accepted)
    def test_order_and_bindings(self):
        self.assertNotIn('secrets.',self.route+self.admit+self.upload)
        self.assertNotIn('github.token',self.route)
        self.assertIn('STUDIO_ACTIVE: '+chr(36)+'{{ vars.R28_STUDIO_V1 }}',self.route)
        self.assertIn('R28_ROUTE_REASON: '+chr(36)+'{{ steps.route.outputs.reason }}',self.admit)
        self.assertIn("== E['EXPECTED_SIGNAL']",self.pin)
        for step in (self.pin,self.guard):
            self.assertIn('steps.route.outputs.nonce',step)
        self.assertIn('steps.route.outputs.kind',self.guard)
        self.assertEqual(self.yml.count('actions/upload-artifact@'),1)
        self.assertFalse(cond(self.admit,route={'kind':'','reason':''}))
        for step in self.steps:
            if 'secrets.' in step or 'actions/checkout@' in step:
                rule=step.split('        if:',1)[1].strip().removeprefix('>-').lstrip()
                self.assertTrue(rule.startswith("steps.admission.outputs.execute == 'true'"))
                self.assertNotIn('||',rule.split('        uses:',1)[0].split('        shell:',1)[0])

if __name__=='__main__':unittest.main()
