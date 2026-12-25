"""Check the default-site flow with local and reserved mock hosts only."""
import tempfile
from pathlib import Path
from contextlib import ExitStack
from playwright.sync_api import sync_playwright, expect
from browser import launch, OUT
from windows_smoke import desktop, signup, home, PW

FIXTURE='https://primary.xindao.test'
def test_defaults(pw,folder):
    exe=OUT/'preset'/'信道.exe'
    if not exe.exists():raise RuntimeError('Build the isolated preset fixture first')
    def app(auto=True):
        return desktop(pw,folder,True,source=exe,expect_home=not auto)
    with app() as p:
        p.locator('#retry').wait_for(timeout=19000)
        assert p.url==FIXTURE+'/'
        expect(p.locator('#login')).not_to_be_visible()
        # Reject a different origin and a demo site before accepting a private one.
        records=[]
        def serve(route):
            request=route.request
            assert request.method=='GET' and not request.headers.get('authorization')
            records.append(request.url)
            body={'server':'a'*32,'demo':len(records)==2,'origin':FIXTURE if len(records)>1 else 'https://other.xindao.test'}
            route.fulfill(status=200,json=body)
        p.route(FIXTURE+'/v1/info',serve)
        for count in (1,2):
            with p.expect_response(FIXTURE+'/v1/info'):
                p.click('#retry')
            expect(p.locator('#retry')).to_be_visible()
            expect(p.locator('#login')).not_to_be_visible()
            assert len(records)==count
        p.click('#retry')
        p.locator('#login').wait_for()
        assert len(records)==3
        expect(p.locator('#username')).to_have_value('')
        expect(p.locator('#invite')).to_have_value('')
        expect(p.locator('#password')).to_have_value('')
        p.click('.switch')
        expect(p.locator('#address')).to_have_value(FIXTURE)
        expect(p.locator('#auto')).to_be_checked()
        p.fill('#address','https://second.xindao.test')
        expect(p.locator('#auto')).not_to_be_checked()
        p.click('#restore')
        expect(p.locator('#address')).to_have_value(FIXTURE)
        p.uncheck('#auto')
    with app(False) as p:
        expect(p.locator('#address')).to_have_value(FIXTURE)
        expect(p.locator('#auto')).not_to_be_checked()
    print('PASS preset first launch, outage, mismatched origin, demo rejection, anonymous retry, return and opt-out')

def test_generic(pw,folder,server):
    def app(auto=False):return desktop(pw,folder,True,expect_home=not auto)
    with app() as p:
        expect(p.locator('#address')).to_have_value('')
        expect(p.locator('#auto')).not_to_be_checked()
        for bad in ['http://unsafe.test','https://id:token@unsafe.test','https://x.test/?key=x','https://demo.lianchat.invalid','https://x.test:65536']:
            p.fill('#address',bad)
            p.click('#auto')
            expect(p.locator('#auto')).not_to_be_checked()
        p.fill('#address',server)
        p.check('#auto')
        def check_inbox(route):
            assert route.request.all_headers().get('origin')=='https://notices.lianchat.invalid'
            assert 'referer' not in route.request.all_headers()
            route.fulfill(status=200,json=[{'tag_name':'v0.1.0-beta.9','draft':False,'prerelease':True,
                'published_at':'2026-12-25'}],headers={'Access-Control-Allow-Origin':'*'})
        p.context.route('https://api.github.com/repos/Dongqiyu829/LianChat/releases?per_page=15',check_inbox)
        p.click('#connect .primary')
        signup(p,'模拟主站')
        expect(p.locator('#inbox #release-note')).to_contain_text('v0.1.0-beta.9',timeout=12500)
        expect(p.locator('#thread #release-note')).to_have_count(0)
        p.screenshot(path=OUT/'windows-notice-inbox.png')
        p.click('#release-note button')
        home(p)
        expect(p.locator('#auto')).to_be_checked()
    with app(True) as p:
        expect(p.locator('#unlock')).to_have_text('解锁信道')
        expect(p.locator('#password')).to_have_value('')
        expect(p.locator('main')).not_to_be_visible()
        p.fill('#password',PW)
        p.click('#unlock')
        p.locator('main').wait_for()
        home(p)
        p.uncheck('#auto')
    with app() as p:
        expect(p.locator('#address')).to_have_value(server)
        expect(p.locator('#auto')).not_to_be_checked()
    print('PASS generic selection, safe roots, cold start to locked account and manual switch')

if __name__=='__main__':
    with ExitStack() as stack:
        root=Path(stack.enter_context(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        pw=stack.enter_context(sync_playwright())
        test_defaults(pw,root/'main')
        test_generic(pw,root/'generic',launch(stack,8818))
