import base64
from contextlib import closing
import io
import json
import secrets
import sqlite3
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from server import App, ident, uid, services, Problem

URL='http://127.0.0.1:18001'
INVITE='local-unit-test-invitation'

class TestRelay(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.app=App(self.folder,URL,INVITE)
        self.a,self.b,self.c=[self.register(x) for x in 'abc']
        self.room=self.req('/v1/rooms',self.a,{'members':[self.b['id']]})['room']

    def req(self,path,user=None,body=None,code=200,app=None,**headers):
        app=app or self.app
        name,_,query=path.partition('?')
        raw=json.dumps({'server':app.server,**body}).encode() if body is not None else b''
        env={'HTTP_HOST':app.host,'HTTP_ORIGIN':app.origin,'PATH_INFO':name,
            'QUERY_STRING':query,'REQUEST_METHOD':'POST' if raw else 'GET',
            'wsgi.input':io.BytesIO(raw),'CONTENT_LENGTH':str(len(raw)),'CONTENT_TYPE':'application/json'}
        if user:env['HTTP_AUTHORIZATION']='Bearer '+user['token']
        result=[]
        data=b''.join(app({**env,**headers},lambda s,h:result.extend([int(s.split()[0]),dict(h)])))
        self.assertEqual(result[0],code,data[:200])
        self.assertIn("frame-ancestors 'none'",result[1]['Content-Security-Policy'])
        self.assertEqual(result[1]['Cache-Control'],'no-store')
        if result[1]['Content-Type'].startswith('application/json'):return json.loads(data)
        return data

    def register(self,name):
        account=dict(id=uid(),name=name,token=secrets.token_hex(32),
            pub='-----BEGIN PGP PUBLIC KEY BLOCK-----\nsynthetic',invite=INVITE)
        account.update(self.req('/v1/register',body=account))
        return account

    def event(self,**data):
        return {'room':self.room,'id':uid(),'box':'-----BEGIN PGP MESSAGE-----\nmock',**data}

    def test_origin_headers_and_auth(self):
        self.req('/v1/sync',code=401)
        self.req('/v1/sync',dict(token='1'*64),code=401)
        self.req('/v1/sync',self.a,HTTP_HOST='wrong.invalid',code=403)
        self.req('/v1/send',self.a,self.event(),HTTP_ORIGIN='https://wrong.invalid',code=403)
        self.req('/v1/send',self.a,self.event(),CONTENT_TYPE='text/plain',code=415)
        self.req('/v1/register',body={'invite':'wrong'},code=403)
        self.req('/v1/send',self.a,self.event(server=uid()),code=409)
        self.req('/data/relay.sqlite',code=404)
        self.req('/../server.py',code=404)

    def test_account_and_server_isolation(self):
        other=App(self.folder/'second','http://127.0.0.1:18002',INVITE)
        self.req('/v1/sync',self.a,app=other,code=401)
        self.assertNotEqual(self.app.server,other.server)
        with self.assertRaises(ValueError):App(self.folder,other.origin,INVITE)
        with self.assertRaises(ValueError):App(self.folder,'http://example.org',INVITE)
        self.assertNotIn(self.a['token'].encode(),self.app.path.read_bytes())
        self.assertEqual(self.req('/v1/rooms',self.b,{'members':[self.a['id']]})['room'],self.room)

    def test_read_and_write_membership(self):
        payload=secrets.token_bytes(320)
        event=self.event(file=base64.b64encode(payload).decode())
        self.req('/v1/send',self.c,event,403)
        self.req('/v1/send',self.a,event)
        self.req('/v1/send',self.a,event,409)
        path='/v1/files/'+event['id']
        self.assertEqual(self.req(path,self.b),payload)
        self.req(path,self.c,code=404)
        self.req('/v1/send',self.b,self.event(room=self.a['assistant']),403)
        self.req('/v1/send',self.a,self.event(room=self.a['assistant']))
        self.assertEqual(self.req('/v1/sync',self.c)['events'],[])
        self.assertEqual(len(self.req('/v1/sync',self.b)['events']),1)
        self.req('/v1/rooms',self.a,{'members':[self.a['id']]},400)
        self.req('/v1/rooms',self.a,{'members':[uid()]},404)

    def test_malformed_and_limits(self):
        for e in [self.event(box='plaintext'),self.event(file=':bad!'),self.event(signal=1),self.event(id=[])]:
            self.req('/v1/send',self.a,e,400)
        self.req('/v1/send',self.a,self.event(),CONTENT_LENGTH=str(13*1024*1024),code=413)
        self.req('/v1/send',self.a,self.event(file=base64.b64encode(bytes(8388625)).decode()),413)
        self.req('/v1/send',self.a,self.event(signal=True,file=''),400)
        self.req('/v1/sync?after=notanumber',self.a,code=400)
        self.req('/v1/sync?after=999999999999999999999999',self.a,code=400)
        for i in range(20):self.app.rate('check',20)
        with self.assertRaises(Problem):self.app.rate('check',20)

    def test_integration_contract(self):
        from mock_partner import read_catalog
        self.assertEqual(read_catalog(lambda path:self.req(path)),[])
        self.app.cards=services('服务说明','https://example.org/help')
        self.assertEqual(read_catalog(lambda path:self.req(path)),self.app.cards['items'])
        self.req('/integration/v1/info?user=abc',code=400)
        self.req('/integration/v1/services',self.a,code=400)
        self.req('/integration/v1/services',body={'body':'dummy'},code=405)
        self.req('/integration/v1/messages',code=404)
        with self.assertRaises(Problem):services('广告','javascript:alert(1)')
        with self.assertRaises(Problem):services('广告','https://example.org/?track=1')
        with self.assertRaises(ValueError):read_catalog(lambda path:{"version":2})

    def test_concurrent_reconnect_history(self):
        def write(i):
            return self.req('/v1/send',self.a if i%2 else self.b,self.event())['seq']
        start=time.perf_counter()
        with ThreadPoolExecutor(max_workers=8) as pool:
            seq=list(pool.map(write,range(200)))
        print('200 mock writes in %.3fs'%(time.perf_counter()-start))
        self.assertEqual(len(set(seq)),200)
        app=App(self.folder,URL,INVITE)
        self.assertEqual(app.server,self.app.server)
        got=[]
        for _ in range(5):
            page=self.req('/v1/sync?after='+str(got[-1] if got else 0),self.a,app=app)
            got.extend(e['seq'] for e in page['events'])
        self.assertEqual(got,sorted(seq))
        older=self.req('/v1/sync?before=161&room='+self.room,self.b,app=app)
        self.assertEqual([e['seq'] for e in older['events']],list(range(131,161)))
        self.assertEqual(len(self.req('/v1/sync',self.a)['events']),40)

    def test_expired_call_cleanup(self):
        self.req('/v1/send',self.a,self.event(signal=True))
        with closing(sqlite3.connect(self.app.path)) as db,db:db.execute('UPDATE events SET ts=0')
        self.assertEqual(self.req('/v1/sync',self.b)['events'],[])
        with closing(sqlite3.connect(self.app.path)) as db,db:self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0],0)

if __name__=='__main__':unittest.main()
