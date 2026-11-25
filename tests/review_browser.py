"""Optional browser QA of the read-only offline review (not the runtime UI)."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-background-networking'])
    page=b.new_page(viewport={'width':1440,'height':1100},device_scale_factor=1,accept_downloads=True)
    errors=[]; requests=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url))
    page.goto((ROOT/'REVIEW.html').as_uri());expect(page.locator('#hash')).to_have_text('SVG 3d1336df0ba8');expect(page.locator('#nuclei tr')).to_have_count(8);page.locator('#garden').evaluate('(im)=>im.decode()')
    page.locator('[data-fixture=advance]').click();expect(page.locator('#hash')).to_have_text('SVG 447355059b18');page.locator('#garden').evaluate('(im)=>im.decode()');page.screenshot(path=str(ROOT/'evidence'/'review-desktop.png'),full_page=True)
    page.locator('[data-fixture=regression]').click();expect(page.locator('#hash')).to_have_text('SVG 447355059b18');expect(page.locator('#status')).to_contain_text('memoria conservata')
    page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('#garden').evaluate('(im)=>im.decode()');page.screenshot(path=str(ROOT/'evidence'/'review-mobile.png'),full_page=True)
    assert not errors,errors;assert all(x.startswith(('file:','blob:')) for x in requests),requests
    b.close();print('PASS: three recorded snapshots, real SVG decode, responsive mobile, no remote requests or JS errors')
