"""Check the Windows-only notice with fake metadata. No download or external browser launch."""
import tempfile
import sys
import re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from windows_smoke import desktop, OUT

API='https://api.github.com/repos/Dongqiyu829/LianChat/releases?per_page=15'
PAGE='https://github.com/Dongqiyu829/LianChat/releases'
def release(tag):
    return {'tag_name':tag,'published_at':'2026-12-25T00:00:00Z','prerelease':True,
            'draft':False,'html_url':'https://not-trusted.test/wrong','body':'<img onerror=alert(1)>'}

def main():
    live='--live-public-info' in sys.argv
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, sync_playwright() as pw:
        folder=Path(tmp)
        with desktop(pw,folder,True,allow_github=live) as p:
            metadata=[]
            downloads=[]
            p.on('download',lambda item:downloads.append(item.suggested_filename))
            data=[release('v0.1.0-beta.12'),release('v0.1.0-beta.4')]
            def serve(route):
                req=route.request
                headers=req.all_headers()
                assert (req.url,req.method)==(API,'GET') and req.post_data is None
                assert headers.get('origin')=='https://notices.lianchat.invalid'
                assert not any(k in headers for k in ['authorization','cookie','referer'])
                metadata.append(req.url)
                if data:
                    route.fulfill(status=200,json=data,headers={'Access-Control-Allow-Origin':'*'})
                else:
                    route.fulfill(status=503,body='unavailable',headers={'Access-Control-Allow-Origin':'*'})
            if not live:p.context.route('https://api.github.com/**',serve)
            p.on('response',lambda r:print('response',r.status,r.url,flush=True) if 'github.com' in r.url else None)
            p.on('requestfailed',lambda r:print('failed',r.url,r.failure,flush=True))
            if not live:
                # Playwright forces the main frame into focus. Simulate the Page
                # Visibility API here. The native window is tested separately.
                p.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true})")
                try:
                    p.wait_for_timeout(2800)
                    assert not metadata
                finally:
                    p.evaluate("()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))}")
            p.click('#about')
            expect(p.locator('.release-actions a')).to_have_attribute('href',PAGE)
            if live:
                p.click('#check-version')
                expect(p.locator('#version-status')).to_have_text(re.compile('没有检测到更新版本|可前往 GitHub'),timeout=13000)
                print('PASS live public metadata',p.locator('#version-status').inner_text())
                return
            expect(p.locator('#version-status')).to_contain_text('v0.1.0-beta.12',timeout=14000)
            assert len(metadata)==1
            p.click('#done')
            expect(p.locator('#release-note a')).to_have_attribute('href',PAGE)
            expect(p.locator('#release-note a')).to_have_attribute('target','_blank')
            expect(p.locator('#release-note a')).to_have_attribute('rel','noopener noreferrer')
            expect(p.locator('#release-note')).not_to_contain_text('not-trusted')
            expect(p.locator('#release-note img')).to_have_count(0)
            p.screenshot(path=OUT/'windows-notice.png')
            p.reload()
            expect(p.locator('#release-note')).to_contain_text('v0.1.0-beta.12')
            assert len(metadata)==1
            p.click('#release-note button')
            p.reload()
            p.wait_for_timeout(3200)
            assert len(metadata)==1
            expect(p.locator('#release-note')).not_to_be_visible()
            p.click('#about')
            data.clear()
            p.click('#check-version')
            expect(p.locator('#version-status')).to_contain_text('暂时无法')
            p.reload()
            p.wait_for_timeout(2900)
            assert len(metadata)==2
            expect(p.locator('#release-note')).not_to_be_visible()
            p.click('#about')
            data.append(dict(release('v9.0.0-beta.1'),body='X'*1048576))
            p.click('#check-version')
            expect(p.locator('#version-status')).to_contain_text('暂时无法')
            expect(p.locator('#release-note')).not_to_be_visible()
            data[:]=[release('v0.1.0-beta.2')]
            p.click('#check-version')
            expect(p.locator('#version-status')).to_contain_text('没有检测到')
            data.append(release('v0.1.0-beta.13'))
            p.click('#check-version')
            expect(p.locator('#version-status')).to_contain_text('v0.1.0-beta.13')
            p.click('#done')
            expect(p.locator('#release-note')).to_contain_text('v0.1.0-beta.13')
            p.click('#sample')
            p.locator('main').wait_for()
            p.wait_for_timeout(2800)
            assert len(metadata)==5 and not downloads
            expect(p.locator('#release-note')).not_to_be_visible()
            print('PASS fixed GitHub link, anonymous query, dismiss, cache, outage, oversized response, retry, new tag, offline demo')

if __name__=='__main__':main()
