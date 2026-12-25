"""LianChat. One process and one data directory per origin."""
import argparse
import base64
import hashlib
import gzip
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from http import HTTPStatus
from urllib.parse import parse_qs, urlsplit

WEB = Path(__file__).resolve().parent / 'web'
LIMIT = 12 * 1024 * 1024
MAX_FILE = 8 * 1024 * 1024 + 16
TYPES = {'.html':'text/html; charset=utf-8', '.css':'text/css', '.mjs':'text/javascript',
         '.webmanifest':'application/manifest+json', '.png':'image/png', '.svg':'image/svg+xml'}
STATIC = {"/"+f.relative_to(WEB).as_posix():f for f in WEB.rglob('*') if f.suffix in TYPES}
STATIC['/'] = WEB / 'index.html'
PACKED = {f:gzip.compress(f.read_bytes(),mtime=0) for f in set(STATIC.values())
          if f.suffix!='.png' and f.stat().st_size>500}
SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS config(server TEXT, origin TEXT);
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, name TEXT UNIQUE, pub TEXT, auth TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS rooms(id TEXT PRIMARY KEY, kind TEXT, title TEXT, pair TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS links(room TEXT, user TEXT, PRIMARY KEY(room,user));
CREATE INDEX IF NOT EXISTS memberships ON links(user,room);
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,id TEXT UNIQUE,
 room TEXT,sender TEXT,ts INTEGER,box TEXT,signal INTEGER,hasFile INTEGER);
CREATE INDEX IF NOT EXISTS byroom ON events(room,signal,seq);
CREATE INDEX IF NOT EXISTS expiry ON events(signal,ts);
CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, body BLOB);
"""
def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()

def uid():
    return secrets.token_hex(16)

def now():
    return int(time.time()*1000)

class Problem(Exception):
    def __init__(self, code, name):
        self.code, self.name = code, name

def check(ok, code=400, name="invalid_request"):
    if not ok:
        raise Problem(code,name)

def string(x, pattern):
    return isinstance(x,str) and re.fullmatch(pattern,x) is not None

def ident(x):
    check(string(x,r'[a-f0-9]{32}'))
    return x

def label(x, maximum):
    check(isinstance(x,str) and 1<=len(x)<=maximum and x.strip()==x and
          not re.search(r'[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff]',x))
    return x

def public_info(origin):
    return dict(version=1,client=origin+'/',features=['dm','group','assistant','file','call'],
                privateAI=False,moderation=False,maxFileBytes=MAX_FILE-16)

def services(title,url):
    if not title and not url:
        return {"items":[]}
    check(string(url,r'https://[a-zA-Z0-9.-]+(/[a-zA-Z0-9_./~-]*)?'))
    return {"items":[{"title":label(title,32),"url":url}]}

def room(db, kind, members, title=''):
    key = ','.join(sorted(members)) if kind=='dm' else None
    old = db.execute('SELECT id FROM rooms WHERE pair=?',(key,)).fetchone()
    if old:
        return old[0]
    rid=uid()
    db.execute("INSERT INTO rooms VALUES(?,?,?,?)",(rid,kind,title,key))
    db.executemany("INSERT INTO links VALUES(?,?)",[(rid,m) for m in members])
    return rid

class App:
    def __init__(self,folder,origin,invite,demo=False,cards=None,turn=None):
        url=urlsplit(origin)
        local=bool(re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}',origin))
        if not (local or (not demo and re.fullmatch(r'https://[a-z0-9.-]+(:[0-9]+)?',origin))):
            raise ValueError('Use an HTTPS origin or http://127.0.0.1:PORT')
        if not demo and len(invite)<20:
            raise ValueError('Set LIAN_INVITE to at least 20 random characters')
        self.origin,self.host,self.invite,self.demo=origin,url.netloc,invite,demo
        self.cards=cards or {"items":[]}
        self.turn=turn
        folder=Path(folder)
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.path=folder/'relay.sqlite'
        self.lock=threading.Lock()
        self.rates={}
        self.cleanup=0
        with closing(self.connect()) as db,db:
            db.executescript(SCHEMA)
            info=db.execute('SELECT * FROM config').fetchone()
            if not info:
                info=(uid(),origin)
                db.execute('INSERT INTO config VALUES (?,?)',info)
            if info[1]!=origin:
                raise ValueError("Use a separate data directory for each origin")
            self.server=info[0]

    def connect(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.row_factory=sqlite3.Row
        return db

    def rate(self,key,limit):
        minute=int(time.monotonic()/60)
        with self.lock:
            if self.rates.get(None)!=minute:
                self.rates={None:minute}
            self.rates[key]=self.rates.get(key,0)+1
            check(self.rates[key]<=limit,429,'rate_limited')

    def __call__(self,e,start):
        headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
            'Referrer-Policy':'no-referrer','Cross-Origin-Resource-Policy':'same-origin',
            'Permissions-Policy':'camera=(), microphone=(self), geolocation=()',
            'Content-Security-Policy':"default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'none'; connect-src 'self'; img-src 'self' blob:; media-src 'self' blob:"}
        status=200
        mime='application/json; charset=utf-8'
        try:
            path=e['PATH_INFO']
            method=e['REQUEST_METHOD']
            check(e.get('HTTP_HOST')==self.host,403,'wrong_host')
            check(method in ('GET','POST'),405,'method')
            check(e.get('HTTP_ORIGIN',self.origin)==self.origin,403,'wrong_origin')
            if path in STATIC and method=='GET':
                f=STATIC[path]
                mime=TYPES[f.suffix]
                headers['Vary']='Accept-Encoding'
                if f in PACKED and 'gzip' in e.get('HTTP_ACCEPT_ENCODING','').split(', '):
                    result=PACKED[f]
                    headers['Content-Encoding']='gzip'
                else:
                    result=f.read_bytes()
            elif path.startswith('/integration/'):
                check(method=='GET',405,'method')
                check(not e.get('QUERY_STRING') and not e.get('HTTP_AUTHORIZATION'))
                check(path in ('/integration/v1/info','/integration/v1/services'),404,'not_found')
                result=self.cards if path.endswith('services') else public_info(self.origin)
            elif path=='/v1/info' and method=='GET':
                result=dict(server=self.server,demo=self.demo,origin=self.origin)
            else:
                check(path.startswith('/v1/'),404,'not_found')
                with closing(self.connect()) as db,db:
                    result=self.api(db,e,method,path)
                if isinstance(result,bytes):
                    mime='application/octet-stream'
        except Problem as ex:
            status,result=ex.code,dict(error=ex.name)
        except (ValueError,UnicodeError,RecursionError,OverflowError):
            status,result=400,dict(error="invalid_request")
        except sqlite3.Error:
            status,result=503,dict(error='storage_unavailable')
        except Exception:
            status,result=500,dict(error='server_error')
        if not isinstance(result,bytes):
            result=json.dumps(result,separators=(',',':')).encode()
        headers.update({'Content-Type':mime,'Content-Length':str(len(result))})
        start(f'{status} {HTTPStatus(status).phrase}',list(headers.items()))
        return [result]

    def api(self,db,e,method,path):
        route=method+' '+path
        register=route=='POST /v1/register'
        if register:
            self.rate('register',60 if self.demo else 20)
        else:
            auth=e.get('HTTP_AUTHORIZATION','')
            check(string(auth,r'Bearer [a-f0-9]{64}'),401,'unauthorized')
            row=db.execute('SELECT id FROM users WHERE auth=?',(digest(auth[7:]),)).fetchone()
            check(row,401,'unauthorized')
            me=row[0]
            self.rate(me,360)
        if method=='POST':
            check(e.get('HTTP_ORIGIN')==self.origin,403,'wrong_origin')
            check(e.get('CONTENT_TYPE')=='application/json',415,'json_required')
            size=int(e.get('CONTENT_LENGTH') or 0)
            check(0<size<=(LIMIT if path=='/v1/send' else 16384),413,'too_large')
            b=json.loads(e['wsgi.input'].read(size).decode('utf8'))
            check(type(b)==dict and b.get('server')==self.server,409,'wrong_server')
            db.execute("BEGIN IMMEDIATE")
        if register:
            check(self.demo or hmac.compare_digest(digest(str(b.get("invite",""))),digest(self.invite)),403,'invalid_invite')
            user=ident(b.get('id'))
            name=label(b.get('name'),18)
            pub=b.get('pub')
            check(isinstance(pub,str) and len(pub)<9000 and pub.startswith("-----BEGIN PGP PUBLIC KEY BLOCK-----"))
            check(string(b.get('token'),r'[a-f0-9]{64}'))
            check(db.execute('SELECT count(*) FROM users').fetchone()[0]<200,409,'server_full')
            try:
                db.execute('INSERT INTO users VALUES(?,?,?,?)',(user,name,pub,digest(b['token'])))
            except sqlite3.IntegrityError:
                raise Problem(409,'account_exists')
            return dict(id=user,assistant=room(db,'assistant',[user]))
        if route=='POST /v1/rooms':
            members=b.get('members')
            check(type(members) is list and 1<=len(members)<=11)
            members=[me]+[ident(m) for m in members]
            check(len(set(members))==len(members))
            check(all(db.execute('SELECT 1 FROM users WHERE id=?',(m,)).fetchone() for m in members),404,'unknown_member')
            self.rate('rooms'+me,20)
            group=len(members)>2
            return dict(room=room(db,'group' if group else 'dm',members,label(b.get('title'),32) if group else ''))
        if route=='POST /v1/send':
            rid=ident(b.get("room"))
            mid=ident(b.get("id"))
            check(db.execute('SELECT 1 FROM links WHERE room=? AND user=?',(rid,me)).fetchone(),403,'not_member')
            box=b.get('box')
            signal=b.get("signal",False)
            check(type(signal)==bool and isinstance(box,str) and len(box)<=64000 and
                  box.startswith('-----BEGIN PGP MESSAGE-----') and box.isascii())
            self.rate('send'+me,150)
            data=None
            if 'file' in b:
                check(not signal and isinstance(b['file'],str))
                data=base64.b64decode(b['file'],validate=True)
                check(16<=len(data)<=MAX_FILE,413,'too_large')
                used=db.execute("SELECT coalesce(sum(length(body)),0) FROM files JOIN events USING(id) WHERE sender=?",(me,)).fetchone()[0]
                check(used+len(data)<=256*1024*1024,413,'quota')
            try:
                cur=db.execute('INSERT INTO events(id,room,sender,ts,box,signal,hasFile) VALUES(?,?,?,?,?,?,?)',
                               (mid,rid,me,now(),box,int(signal),int(data is not None)))
            except sqlite3.IntegrityError:
                raise Problem(409,'duplicate')
            if data is not None:
                db.execute('INSERT INTO files VALUES(?,?)',(mid,data))
            return dict(seq=cur.lastrowid)
        if method=='GET' and path.startswith('/v1/files/'):
            row=db.execute('SELECT body FROM files JOIN events USING(id) JOIN links USING(room) WHERE id=? AND user=?',
                           (ident(path[10:]),me)).fetchone()
            check(row,404,'not_found')
            return row[0]
        if route=='GET /v1/ice':
            servers=[]
            if self.turn:
                url,secret=self.turn
                username=str(int(time.time())+3600)+':'+uid()
                cred=hmac.digest(secret.encode(),username.encode(),'sha1')
                servers.append(dict(urls=url,username=username,credential=base64.b64encode(cred).decode()))
            return dict(iceServers=servers)
        if route=='GET /v1/sync':
            p=parse_qs(e['QUERY_STRING'],max_num_fields=6)
            after=int(p.get('after',['-1'])[0])
            before=int(p.get('before',['0'])[0])
            if now()>self.cleanup:
                db.execute('DELETE FROM events WHERE signal=1 AND ts<?',(now()-60000,))
                self.cleanup=now()+15000
            if not db.in_transaction:
                db.execute("BEGIN")
            query="""SELECT seq,id,room,sender,ts,box,signal,hasFile FROM events JOIN links USING(room)
                     WHERE user=? AND (signal=0 OR ts>?) """
            args=(me,now()-60000)
            if before:
                rows=db.execute(query+'AND signal=0 AND room=? AND seq<? ORDER BY seq DESC LIMIT 30',
                                (*args,ident(p.get("room",[''])[0]),before))
                return dict(events=list(reversed([dict(r) for r in rows])))
            if after<0:
                rows=db.execute(query+'ORDER BY seq DESC LIMIT 40',args)
                events=list(reversed([dict(r) for r in rows]))
            else:
                events=[dict(r) for r in db.execute(query+'AND seq>? ORDER BY seq LIMIT 40',(*args,after))]
            rev=str(db.execute('SELECT count(*) FROM users').fetchone()[0])+'-'+str(db.execute('SELECT count(*) FROM links WHERE user=?',(me,)).fetchone()[0])
            result=dict(events=events,rev=rev)
            if p.get('rev',[''])[0]!=rev:
                result['users']=[dict(r) for r in db.execute('SELECT id,name,pub FROM users')]
                rooms=[dict(r) for r in db.execute("SELECT id,title,kind FROM rooms JOIN links ON id=room WHERE user=?",(me,))]
                for r in rooms:
                    r['members']=[u[0] for u in db.execute('SELECT user FROM links WHERE room=? ORDER BY user',(r['id'],))]
                result['rooms']=rooms
            return result
        raise Problem(404,'not_found')

if __name__=='__main__':
    from waitress import serve
    parser=argparse.ArgumentParser()
    parser.add_argument('--demo',action='store_true')
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--port',type=int)
    args=parser.parse_args()
    args.port=args.port or (8817 if args.demo else 8818)
    local=f'http://127.0.0.1:{args.port}'
    tmp=tempfile.TemporaryDirectory() if args.demo else None
    origin=local if tmp else os.getenv('LIAN_ORIGIN',local)
    invite=os.getenv('LIAN_INVITE') or secrets.token_urlsafe(24)
    if not tmp and not os.getenv('LIAN_INVITE'):
        print('Registration invitation for this run:',invite,flush=True)
    turn=None
    if not tmp and os.getenv('TURN_URL'):
        turn=(os.environ['TURN_URL'],os.environ['TURN_SECRET'])
        check(string(turn[0],r'turns?:[a-zA-Z0-9.-]+:[0-9]+(\?transport=(tcp|udp))?') and len(turn[1])>=32)
    cards=services(os.getenv('SERVICE_TITLE',''),os.getenv('SERVICE_URL','')) if not tmp else None
    application=App(tmp.name if tmp else os.getenv('LIAN_DATA','data'),origin,invite,args.demo,cards,turn)
    print('LianChat', 'DEMO' if tmp else 'PRIVATE',origin,flush=True)
    if args.open:
        import webbrowser
        threading.Timer(1,webbrowser.open,args=(origin,)).start()
    serve(application,host='127.0.0.1' if tmp else os.getenv('LIAN_BIND','127.0.0.1'),
          port=args.port,threads=6,max_request_body_size=LIMIT,max_request_header_size=16384,expose_tracebacks=False)
