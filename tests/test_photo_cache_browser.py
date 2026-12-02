"""An already-open client must fetch the new version of the photo renderer."""
import functools
import http.server
import json
import os
from pathlib import Path
import shutil
import threading
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
state={'warm':True,'paths':[]}
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  state['paths'].append(self.path)
  if self.path=='/warm':
   body=b'<html><script src="/app/layout-r3.js"></script></html>'
   self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(body);return
  if self.path=='/app/layout-r3.js' and state['warm']:
   body=b'window.__oldPhotoBundle=true;'
   self.send_response(200);self.send_header('Content-Type','text/javascript');self.send_header('Cache-Control','public, max-age=3600');self.end_headers();self.wfile.write(body);return
  super().do_GET()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('google-chrome') or shutil.which('chromium'),headless=True,args=['--no-sandbox'])
  page=browser.new_page(viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  base=f'http://127.0.0.1:{server.server_port}'
  page.goto(base+'/warm');assert page.evaluate('window.__oldPhotoBundle===true')
  state['warm']=False
  page.goto(base+'/app/');page.wait_for_function("window.__saporePublicationImport?.status==='loaded'")
  identity='SAP-GZ-EN-SAVORY_OLIVE_MADELEINES';page.evaluate('(id)=>openRecipeById(id)',identity)
  page.wait_for_function("document.querySelector('.photo img.recoveredPhoto')?.naturalWidth>0")
  assert page.evaluate("typeof saporeRecoveredPhoto==='function'")
  assert page.locator('.photo a,.photo figcaption').count()==0
  assert not errors,errors
  assert any(path.startswith('/app/layout-r3.js?v=')for path in state['paths'])
  report={'status':'PASS','warm_cache':True,'recipe':identity,'natural_width':page.locator('.photo img').evaluate('(img)=>img.naturalWidth'),'errors':errors}
  out=ROOT/'photo-qa-artifacts';out.mkdir(exist_ok=True);(out/'warm-cache.json').write_text(json.dumps(report,indent=2));page.screenshot(path=str(out/'madeleine-mobile.png'),full_page=True)
  print(json.dumps(report));browser.close()
finally:server.shutdown()
