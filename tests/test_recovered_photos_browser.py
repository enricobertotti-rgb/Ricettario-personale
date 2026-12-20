"""Verify photo/recipe identity, decoded images, unchanged recipes and mobile layout."""
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import threading
import shutil
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'photo-qa-artifacts'; OUT.mkdir(exist_ok=True)
class QuietHandler(http.server.SimpleHTTPRequestHandler):
 def log_message(self, *args): pass
server=None
url=os.environ.get('SAPORE_PHOTO_TEST_URL')
if not url:
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=str(ROOT)))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 url=f'http://127.0.0.1:{server.server_port}/app/'
report={'url':url,'viewports':[],'asset_hashes':{}}
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('google-chrome') or shutil.which('chromium'),headless=True,args=['--no-sandbox'])
  for width,height in [(1440,900),(390,844),(768,1024)]:
   page=browser.new_page(viewport={'width':width,'height':height});errors=[]
   page.on('pageerror',lambda e: errors.append(str(e)))
   page.goto(url,wait_until='domcontentloaded');page.wait_for_function("window.__saporePublicationImport?.status === 'loaded'")
   before=page.evaluate('JSON.stringify(RECIPES)')
   if width==1440:
    for asset in ['app/index.html','app/layout-r3.js','app/data/recovered-photos.js']:
     response=page.request.get(url+asset.removeprefix('app/'))
     assert response.ok,asset
     actual=hashlib.sha256(response.body()).hexdigest()
     assert actual==hashlib.sha256((ROOT/asset).read_bytes()).hexdigest(),asset
     report['asset_hashes'][asset]=actual
   coverage=page.evaluate('''() => {
    const photos=window.SAPORE_RECOVERED_PHOTOS.photos;const ids=Object.keys(photos);const problems=[];const heldPhotoIds=[];
    for(const id of ids){
     const r=RECIPES.find(r=>r.id===id);
     if(!r){problems.push([id,'missing recipe']);continue;}
     if(!saporeRecoveredPhoto(r)){problems.push([id,'source mismatch']);continue;}
     selected=r;category=r.category;pantry=false;story=false;categoryIndex=false;drawStage();
     const img=document.querySelector('.photo img.recoveredPhoto');
     if(SAPORE_ORIGINAL_RECORDS.get(id)?.publicSafetyHold===true){
      heldPhotoIds.push(id);
      const hold=document.querySelector('article.r3Hold');
      const notice=hold?.querySelector('#safetyHoldTitle');
      if(!notice?.getClientRects().length || hold.querySelector('#recipeTitle')?.textContent!==r.name ||
         hold.querySelector('img,.photo,.ing,.step,#preparationRows')){
       problems.push([id,'protected card must show its notice without photo or method']);
      }
     }else if(!img||img.getAttribute('src')!==photos[id].src||document.querySelector('.photo.noPhoto')){
      problems.push([id,'wrong rendered image']);
     }
     if(document.documentElement.scrollWidth>innerWidth+2)problems.push([id,'overflow']);
     if(document.querySelector('.photo a,.photo figcaption'))problems.push([id,'unwanted photo caption or link']);
    }
    return {recipes:RECIPES.length,ids:ids.length,heldPhotoIds,problems};
   }''')
   assert not coverage['problems'],coverage
   assert {'GZ-03640', 'GZ-03623'} <= set(coverage['heldPhotoIds']), 'missing protected photo binding'
   # Decoding verifies every unique bitmap; source URLs alone are insufficient.
   decoded={'passed':0,'failures':[]}
   if width==1440: decoded=page.evaluate('''async () => {
    const entries=Object.values(window.SAPORE_RECOVERED_PHOTOS.photos);const srcs=[...new Set(entries.map(x=>x.src))];const hashes=new Map(entries.map(x=>[x.src,x.sha256]));
    let next=0,passed=0;const failures=[];
    await Promise.all(Array.from({length:8},async()=>{while(next<srcs.length){const src=srcs[next++];let blobURL;try{const response=await fetch(src);if(!response.ok)throw Error('HTTP '+response.status);const bytes=await response.arrayBuffer();const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');if(actual!==hashes.get(src))throw Error('hash mismatch');blobURL=URL.createObjectURL(new Blob([bytes]));const img=new Image();img.src=blobURL;await img.decode();if(!img.naturalWidth)throw Error('empty');passed++;}catch(e){failures.push([src,String(e)]);}finally{if(blobURL)URL.revokeObjectURL(blobURL);}}}));
    return {passed,failures};
   }''')
   assert not decoded['failures'],decoded
   # Wrong-source and hostile paths cannot be assigned to an existing identity.
   assert page.evaluate('''() => {const id=Object.keys(window.SAPORE_RECOVERED_PHOTOS.photos)[0];const r=RECIPES.find(x=>x.id===id);const entry=window.SAPORE_RECOVERED_PHOTOS.photos[id];const original=entry.src;const sourceTest=saporeRecoveredPhoto({...r,source:'https://example.invalid/another-recipe'})===null;entry.src='https://example.invalid/untrusted.jpg';const pathTest=saporeRecoveredPhoto(r)===null;entry.src=original;return sourceTest&&pathTest;}''')
   assert page.evaluate('JSON.stringify(RECIPES)')==before
   first=page.evaluate('Object.keys(window.SAPORE_RECOVERED_PHOTOS.photos)[0]');page.evaluate('(id)=>openRecipeById(id)',first)
   page.wait_for_function("document.querySelector('.photo img').complete && document.querySelector('.photo img').naturalWidth>0")
   page.screenshot(path=str(OUT/f'photo-{width}.png'),full_page=True)
   assert not errors,errors
   report['viewports'].append({'width':width,'height':height,**coverage,'decoded':decoded['passed'],'records_unchanged':True,'console_errors':errors})
   page.close()
  browser.close()
 report['status']='PASS'
finally:
 if server:server.shutdown()
 (OUT/('live-report.json' if os.environ.get('SAPORE_PHOTO_TEST_URL') else 'local-report.json')).write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
