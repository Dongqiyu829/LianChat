"""End-to-end smoke tests, no external hosts, fake audio only."""
from pathlib import Path
import os
import sys
import tempfile
from threading import Thread
from contextlib import ExitStack
from playwright.sync_api import sync_playwright, expect
from waitress import create_server

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from server import App

OUT=ROOT/'test-output'
OUT.mkdir(exist_ok=True)
INVITE='example-invite-for-testing-only'

def launch(stack,port,demo=False):
    url=f'http://127.0.0.1:{port}'
    app=App(stack.enter_context(tempfile.TemporaryDirectory()),url,INVITE,demo)
    server=create_server(app,host='127.0.0.1',port=port)
    stack.callback(server.close)
    Thread(target=server.run,daemon=True).start()
    return url

def run():
    errors=[]
    with ExitStack() as stack:
        demo=launch(stack,18971,True)
        base=launch(stack,18972)
        other=launch(stack,18973)
        pw=stack.enter_context(sync_playwright())
        browser=pw.chromium.launch(channel=os.getenv('BROWSER','msedge') or None,headless=True,
          args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--disable-background-timer-throttling'])
        stack.callback(browser.close)
        def page(mobile=False):
            p=browser.new_page(viewport=({'width':390,'height':844} if mobile else {'width':1340,'height':850}))
            p.set_default_timeout(10000)
            p.on('pageerror',lambda e: (errors.append(str(e)),print('ERROR',e,flush=True)))
            p.on('console',lambda m:print(m.type,m.text[:240],flush=True) if m.type in ('error','warning') else None)
            return p
        d=page()
        d.goto(demo)
        d.locator('main').wait_for()
        expect(d.locator('.item')).to_have_count(5)
        expect(d.locator('.document')).to_have_count(1)
        d.screenshot(path=OUT/'desktop.png')
        if os.getenv('ICONS'):
            for size in (192,512):
                d.evaluate("""async n=>{let im=new Image();im.src='/logo.svg';await im.decode()
                  const canvas=document.createElement('canvas');canvas.width=canvas.height=n
                  canvas.getContext('2d').drawImage(im,0,0,n,n);window.png=canvas.toDataURL()}""",size)
                import base64
                (ROOT/'web'/f'icon{size}.png').write_bytes(base64.b64decode(d.evaluate('png').split(',')[1]))
        d.fill('#text','未发送的草稿')
        d.get_by_text('文件传输助手',exact=True).first.click()
        d.locator('.item').filter(has_text='周末漫游计划').click()
        expect(d.locator('#text')).to_have_value('未发送的草稿')
        d.fill('#filter','灯塔')
        expect(d.locator('.item')).to_have_count(1)
        with d.expect_download() as got:
            d.locator('.document').click()
        assert '地铁站' in got.value.path().read_text(encoding='utf8')
        print('PASS demo, drafts, search, decrypt seeded file',flush=True)
        d.set_viewport_size({'width':390,'height':844})
        d.click('#back')
        d.locator('.item').filter(has_text='周末漫游计划').click()
        d.fill('#text','')
        d.screenshot(path=OUT/'phone-demo.png')
        d.close()
        def signup(name,mobile=False):
            p=page(mobile)
            p.goto(base)
            p.fill('#username',name)
            p.fill('#password','testing-only-password')
            p.fill('#invite',INVITE)
            p.click('#unlock')
            p.locator('main').wait_for()
            return p
        alice=signup('小舟')
        bob=signup('云朵',True)
        cat=signup('测试员')
        def create(names):
            alice.click('#newChat')
            for n in names:
                alice.locator('.contact').filter(has_text=n).click()
            if len(names)>1:
                alice.locator('#content>input').fill('模拟测试群')
            alice.click('#content .primary')
            expect(alice.locator('#modal')).not_to_be_visible()
        def send(p,text):
            p.fill('#text',text)
            p.click('#send')
            expect(p.locator('#text')).to_have_value('')
        def choose(p,n):p.locator('.item').filter(has_text=n).first.click()
        alice.wait_for_timeout(2500)
        create(['云朵'])
        marker='你好，收到了吗？<img src=x onerror=alert(1)>'
        send(alice,marker)
        choose(bob,'小舟')
        expect(bob.locator('#messages')).to_contain_text(marker)
        assert bob.locator('img[src=x]').count()==0
        send(bob,'已收到！')
        expect(alice.locator('#messages')).to_contain_text('已收到！')
        bob.screenshot(path=OUT/'mobile.png')
        assert bob.evaluate('document.body.scrollWidth<=innerWidth')
        payload=bytes(range(256))*1024
        bob.set_input_files('#file',{'name':'测试文件.bin','mimeType':'application/octet-stream','buffer':payload})
        bob.click('#content .primary')
        with alice.expect_download() as got:
            alice.locator('.document').click()
        assert got.value.path().read_bytes()==payload
        print('PASS registration, mobile DM, literal HTML, 256 KiB encrypted file',flush=True)
        bob.context.set_offline(True)
        send(alice,'重连后可见')
        bob.context.set_offline(False)
        expect(bob.locator('#messages')).to_contain_text('重连后可见',timeout=14000)
        print('PASS disconnect and resume',flush=True)
        alice.click('#dial')
        bob.click('#accept',timeout=15000)
        for p in (alice,bob):
            expect(p.locator('#phone p')).to_contain_text('通话中',timeout=20000)
            p.wait_for_function("""() => document.querySelector('audio')?.currentTime > .1""")
        bob.click('#mute')
        expect(bob.locator('#mute')).to_have_text('取消静音')
        alice.click('#hangup')
        expect(bob.locator('#phone')).not_to_be_visible(timeout=10000)
        print('PASS WebRTC voice in both directions, mute, hang up',flush=True)
        bob.click('#back')
        create(['云朵','测试员'])
        send(alice,'群测试')
        choose(bob,'模拟测试群')
        choose(cat,'模拟测试群')
        for p in (bob,cat):expect(p.locator('#messages')).to_contain_text('群测试')
        alice.click('#dial')
        bob.click('#accept')
        expect(alice.locator('#phone p')).to_contain_text('通话中',timeout=20000)
        cat.click('#accept')
        for p in (alice,bob,cat):
            expect(p.locator('#phone p')).to_contain_text('3 人',timeout=20000)
            p.wait_for_function("""() => [...document.querySelectorAll('audio')].filter(x=>x.currentTime>.1).length===2""")
        cat.click('#hangup')
        bob.click('#hangup')
        expect(alice.locator('#phone')).not_to_be_visible(timeout=12000)
        print('PASS group text and 3-person mesh voice',flush=True)
        choose(alice,'文件传输助手')
        send(alice,'自己的笔记')
        alice.click('#profile')
        with alice.expect_download() as got:alice.click('#content .primary')
        backup=got.value.path().read_bytes()
        assert b'PRIVATE KEY' not in backup
        alice.reload()
        alice.fill('#password','testing-only-password')
        alice.click('#unlock')
        alice.locator('main').wait_for()
        expect(alice.locator('#phone')).not_to_be_visible()
        copy=page()
        def restore(url):
            copy.goto(url)
            copy.set_input_files('#backupFile',{'name':'backup.lian','mimeType':'application/octet-stream','buffer':backup})
        restore(other)
        expect(copy.locator('#toast')).to_contain_text('原服务器')
        restore(base)
        copy.fill('#password','incorrect-passphrase')
        copy.click('#unlock')
        expect(copy.locator('#toast')).to_contain_text('解锁失败')
        copy.fill('#password','testing-only-password')
        copy.click('#unlock')
        copy.locator('main').wait_for()
        choose(copy,'文件传输助手')
        expect(copy.locator('#messages')).to_contain_text('自己的笔记')
        print('PASS backup password, isolation, multi-device assistant',flush=True)
        assert not errors,errors

if __name__=='__main__':run()
