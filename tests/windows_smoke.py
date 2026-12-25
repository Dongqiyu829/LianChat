"""Exercise the exact release binary with synthetic data in an isolated WebView2 profile."""
import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import sys
from contextlib import contextmanager, ExitStack
from playwright.sync_api import sync_playwright, expect
from browser import launch, INVITE, ROOT, OUT

user32=ctypes.windll.user32
user32.FindWindowW.restype=ctypes.c_void_p
user32.FindWindowW.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p]
user32.PostMessageW.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_size_t,ctypes.c_ssize_t]
CLASS='LianChat.Desktop.v1'
PW='example-test-only-password'
errors=[]
def find():return user32.FindWindowW(CLASS,None)
def simulate_size(minimized):
    # Exercise the native minimize/restore handler while keeping the test window hidden.
    assert user32.PostMessageW(find(),5,int(minimized),0)
def wait_for(fn,timeout=15):
    start=time.monotonic()
    while time.monotonic()-start<timeout:
        result=fn()
        if result:return result
        time.sleep(.15)
    raise TimeoutError('Failed waiting for '+str(fn))

@contextmanager
def desktop(pw,folder,repeated=False,*,source=None,expect_home=True,allow_github=False):
    if find():raise RuntimeError('Close the existing Xindao window before running isolated tests.')
    profile=folder/'profile'
    for old in profile.rglob('DevToolsActivePort'):old.unlink()
    binary=folder/'单文件 启动'/'信道.exe'
    binary.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source or ROOT/'windows/bin/信道.exe',binary)
    assert len(list(binary.parent.iterdir()))==1
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','WEBVIEW2_','CONDA'))}
    env.update(PATH=os.environ['SystemRoot']+r'\System32',WEBVIEW2_USER_DATA_FOLDER=str(profile),
               WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--remote-debugging-port=0 --use-fake-device-for-media-stream --use-fake-ui-for-media-stream --disable-background-timer-throttling')
    if not allow_github:
        # Mock metadata locally, including the unreachable test server.
        env['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']+=' --no-proxy-server --host-resolver-rules="MAP primary.xindao.test ~NOTFOUND,MAP api.github.com ~NOTFOUND"'
    startup=subprocess.STARTUPINFO()
    startup.dwFlags=subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow=0
    args=dict(env=env,cwd=binary.parent,startupinfo=startup)
    start=time.monotonic()
    p=subprocess.Popen([binary],**args)
    try:
        hwnd=wait_for(find)
        try:portfile=wait_for(lambda:next((x for x in profile.rglob('DevToolsActivePort') if x.stat().st_size),None),9)
        except TimeoutError:
            title=ctypes.create_unicode_buffer(180)
            user32.GetWindowTextW(ctypes.c_void_p(hwnd),title,180)
            print('Window title',title.value,'test profile exists',profile.exists(),'exit',p.poll())
            raise
        port=portfile.read_text().splitlines()[0]
        browser=pw.chromium.connect_over_cdp('http://127.0.0.1:'+port,timeout=12000)
        page=wait_for(lambda:browser.contexts[0].pages and browser.contexts[0].pages[0])
        page.set_default_timeout(8500)
        page.on('pageerror',lambda e:(errors.append(str(e)),print('page error',e,flush=True)))
        page.on('console',lambda m:print(m.type,m.text[:200],flush=True) if m.type=='error' else None)
        try:
            if expect_home:
                page.locator('#welcome').wait_for()
                print('Home ready incl. harness',round(time.monotonic()-start,2),flush=True)
            if not repeated:
                page.screenshot(path=OUT/'windows-home.png')
                # A second launch should focus the first window and exit.
                another=subprocess.Popen([binary],**args)
                try:assert another.wait(6)==0 and p.poll() is None and find()==hwnd
                finally:
                    if another.poll() is None:another.terminate()
            yield page
        except Exception:
            if not page.is_closed():
                print('View:',page.url,page.locator('body').inner_text(timeout=2000)[:280],flush=True)
                try:page.screenshot(path=OUT/'window-error.png',timeout=3000)
                except Exception as error:print('Diagnostic screenshot unavailable',type(error).__name__)
            raise
    finally:
        hwnd=find()
        if hwnd and p.poll() is None:
            owner=ctypes.c_ulong()
            user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd),ctypes.byref(owner))
            if owner.value==p.pid:user32.PostMessageW(hwnd,0x10,0,0)
        try:assert p.wait(timeout=6)==0
        except subprocess.TimeoutExpired:p.terminate();p.wait();raise
        time.sleep(.6)

def home(p):
    p.click('#profile')
    p.get_by_text('锁定并返回首页',exact=True).click()
    p.locator('#welcome').wait_for()

def send(p,text):
    p.fill('#text',text)
    p.click('#send')
    expect(p.locator('#messages')).to_contain_text(text)

def signup(p,name,local=False):
    p.fill('#username',name)
    if not local:p.fill('#invite',INVITE)
    p.fill('#password',PW)
    p.click('#unlock')
    p.locator('main').wait_for()

def main():
    with ExitStack() as stack:
        folder=Path(stack.enter_context(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        pw=stack.enter_context(sync_playwright())
        previous=None
        if '--from-beta2' in sys.argv:
            import hashlib
            previous=ROOT/'windows/out/verified-beta2.exe'
            if hashlib.sha256(previous.read_bytes()).hexdigest()!='8373d476bfb4c34a5e8a6dca63b81fd386ecd1e9d6b4dca84fea9e49a58cc396':
                raise RuntimeError('Expected the previously verified beta.2 build')
        with desktop(pw,folder,source=previous) as p:
            expect(p.locator('h1')).to_have_text('信道')
            p.click('#about')
            expect(p.locator('#licenses')).to_contain_text('GNU LESSER GENERAL')
            p.click('#done')
            p.fill('#address','http://example.org')
            p.click('#connect .primary')
            expect(p.locator('#error')).to_be_visible()
            p.click('#sample')
            p.locator('main').wait_for()
            expect(p.locator('.item')).to_have_count(5)
            p.screenshot(path=OUT/'windows-chat.png')
            send(p,'模拟测试 123')
            p.click('#profile')
            p.get_by_text('切换为 林夏',exact=True).click()
            expect(p.locator('#messages')).to_contain_text('模拟测试 123',timeout=8000)
            home(p)
            print('PASS demo, switch, duplicate launch, license, http rejection',flush=True)
            p.click('#local')
            signup(p,'本机测试',True)
            send(p,'local-note-for-restart')
            data=bytes(range(256))*1024
            p.set_input_files('#file',{'name':'示例.bin','mimeType':'application/octet-stream','buffer':data})
            p.click('#content .primary')
            expect(p.locator('.document')).to_have_count(1)
            assert p.evaluate('!JSON.stringify(localStorage).includes("PRIVATE KEY")')
        with desktop(pw,folder,True) as p:
            p.click('#local')
            p.fill('#password','not-the-right-password')
            p.click('#unlock')
            expect(p.locator('#toast')).to_contain_text('解锁失败')
            p.fill('#password',PW)
            p.click('#unlock')
            expect(p.locator('#messages')).to_contain_text('local-note-for-restart')
            assert p.evaluate("""async()=>{
              const saved=await new Promise(resolve=>{
                const original=URL.createObjectURL, click=HTMLAnchorElement.prototype.click
                const timeout=setTimeout(()=>resolve(new ArrayBuffer(0)),6000)
                URL.createObjectURL=function(blob){
                  URL.createObjectURL=original
                  clearTimeout(timeout)
                  blob.arrayBuffer().then(resolve)
                  return original(blob)
                }
                HTMLAnchorElement.prototype.click=function(){HTMLAnchorElement.prototype.click=click}
                document.querySelector('.document').click()
              })
              return saved.byteLength===262144&&new Uint8Array(saved).every((x,i)=>x===i%256)
            }""")
            target=folder/'downloads'
            target.mkdir()
            cdp=p.context.new_cdp_session(p)
            cdp.send('Page.setDownloadBehavior',{'behavior':'allow','downloadPath':str(target)})
            p.click('.document')
            wait_for(lambda:(target/'示例.bin').exists(),8)
            assert (target/'示例.bin').read_bytes()==data
            home(p)
            print('PASS password, persistent encrypted note and file round trip',flush=True)
            if previous:print('PASS beta.2 profile after replacing only the EXE',flush=True)
            p.click('#sample')
            p.locator('main').wait_for()
            expect(p.locator('#messages')).not_to_contain_text('模拟测试 123')
            home(p)
            if '--offline-only' not in sys.argv:
                url=launch(stack,8818)
                p.fill('#address',url)
                p.click('#connect .primary')
                signup(p,'桌面甲')
                edge=pw.chromium.launch(channel='msedge',headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
                stack.callback(edge.close)
                b=edge.new_page()
                b.goto(url)
                signup(b,'网页乙')
                p.wait_for_timeout(2500)
                p.click('#newChat')
                p.locator('.contact').first.click()
                p.click('#content .primary')
                expect(p.locator('#modal')).not_to_be_visible()
                expect(p.locator('#title')).to_have_text('网页乙')
                send(p,'EXE to web')
                b.locator('.item').filter(has_text='桌面甲').click()
                expect(b.locator('#messages')).to_contain_text('EXE to web')
                send(b,'web to EXE')
                expect(p.locator('#messages')).to_contain_text('web to EXE',timeout=12000)
                print('PASS standalone Windows to web encrypted DM both directions',flush=True)
                p.set_input_files('#file',{'name':'sample.bin','mimeType':'application/octet-stream','buffer':data})
                p.click('#content .primary')
                with b.expect_download(timeout=15000) as got:b.locator('.document').click()
                assert got.value.path().read_bytes()==data
                print('PASS standalone Windows to browser file',flush=True)
                p.click('#dial')
                b.click('#accept',timeout=16000)
                for peer in (p,b):
                    expect(peer.locator('#phone p')).to_contain_text('通话中',timeout=20000)
                    peer.wait_for_function("() => document.querySelector('audio')?.currentTime > .1",timeout=12000)
                old=p.evaluate("document.querySelector('audio').currentTime")
                simulate_size(True)
                time.sleep(2)
                simulate_size(False)
                p.wait_for_function("t=>document.querySelector('audio').currentTime>t+1",arg=old,timeout=6500)
                expect(p.locator('#phone p')).to_contain_text('通话中')
                b.click('#hangup')
                expect(p.locator('#phone')).not_to_be_visible(timeout=12000)
                print('PASS Windows and browser simulated WebRTC voice',flush=True)
        assert not errors,errors

if __name__=='__main__':main()
