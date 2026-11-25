"""Browser acceptance, optional QA dependency: Playwright + Chromium."""
import os,subprocess,tempfile,sys,hashlib,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
PYTHON=os.environ.get('RENDER_PYTHON',sys.executable)
with tempfile.TemporaryDirectory() as td:
    s=subprocess.Popen([PYTHON,'-B',str(ROOT/'playground.py'),'--workspace',td,'--port','0'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        origin=s.stdout.readline().strip().split()[-1];assert origin.startswith('http://127.0.0.1:')
        path=Path(td)/'current.json';initial=path.read_bytes();seen=[];errors=[]
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-background-networking'])
            page=browser.new_page(viewport={'width':1440,'height':1250},device_scale_factor=1,accept_downloads=True)
            page.on('request',lambda r:seen.append(r.url));page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
            page.goto(origin);expect(page.locator('#status')).to_have_text('Stato confermato pronto',timeout=30000)
            expect(page.locator('#nuclei tr')).to_have_count(8);expect(page.locator('#apply')).to_be_disabled();expect(page.get_by_role('spinbutton',name='PROJECTS')).to_have_attribute('readonly','')
            page.locator('[data-fixture=advance]').click();expect(page.locator('#status')).to_contain_text('Scenario caricato');page.locator('#preview').click();expect(page.locator('#mode')).to_have_text('ANTEPRIMA / NON SALVATA',timeout=30000);assert path.read_bytes()==initial
            expect(page.locator('#hash')).to_have_text('SVG 447355059b18');expect(page.locator('#maturity-1 span')).to_have_text('100%');expect(page.locator('#apply')).to_be_enabled()
            page.locator('#apply').click();expect(page.locator('#status')).to_have_text('Crescita confermata',timeout=30000);advanced=path.read_bytes();assert advanced!=initial
            page.locator('#save').click();expect(page.locator('#status')).to_contain_text('Checkpoint dello stato');assert (Path(td)/'checkpoint.json').read_bytes()==advanced
            page.locator('[data-fixture=regression]').click();expect(page.locator('#status')).to_contain_text('Scenario caricato');page.locator('#preview').click();expect(page.locator('#mode')).to_have_text('ANTEPRIMA / NON SALVATA',timeout=30000);expect(page.locator('#maturity-1 span')).to_have_text('100%');expect(page.locator('#hash')).to_have_text('SVG 447355059b18')
            page.locator('#apply').click();expect(page.locator('#status')).to_have_text('Crescita confermata',timeout=30000)
            page.get_by_role('spinbutton',name='cycles nucleo 1',exact=True).fill('999');expect(page.locator('#apply')).to_be_disabled();before=path.read_bytes();page.locator('#preview').click();expect(page.locator('#status')).to_contain_text('Invalid nucleus fields',timeout=30000);assert path.read_bytes()==before
            page.locator('#discard').click();page.locator('#reset').click();expect(page.locator('#status')).to_have_text('Reset alla fixture iniziale',timeout=30000);assert path.read_bytes()==initial
            page.locator('#restore').click();expect(page.locator('#status')).to_have_text('Checkpoint ripristinato',timeout=30000);assert path.read_bytes()==advanced
            page.locator('#replay').click();expect(page.locator('#status')).to_contain_text('Replay identico',timeout=30000);assert path.read_bytes()==advanced
            with page.expect_download() as info:page.locator('[data-export=svg]').click()
            data=info.value.path().read_bytes();assert hashlib.sha256(data).hexdigest()=='447355059b1862db614829b5a74b6d95dcd5dcb6637a8d21412ac73e19b50220'
            page.reload();expect(page.locator('#status')).to_have_text('Stato confermato pronto');expect(page.locator('#hash')).to_have_text('SVG 447355059b18')
            page.locator('#garden').evaluate('(im) => im.decode()');page.screenshot(path=str(ROOT/'evidence'/'playground-desktop.png'),full_page=True)
            page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(ROOT/'evidence'/'playground-mobile.png'),full_page=True);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors,errors;assert all(x.startswith(origin+'/') or x.startswith('blob:'+origin+'/') for x in seen),seen
            print(json.dumps({'browser':browser.version,'requests':len(seen),'external_page_requests':0,'page_errors':errors,'desktop':'PASS','mobile_layout':'PASS','ui_flow':'PASS','svg_export_sha256':hashlib.sha256(data).hexdigest()},indent=2));browser.close()
    finally:s.terminate();s.wait(timeout=10)
