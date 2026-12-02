const fs=require('fs'),vm=require('vm'),assert=require('assert/strict'),crypto=require('crypto');
const html=fs.readFileSync('app/index.html','utf8'),layout=fs.readFileSync('app/layout-r3.js','utf8');
const records=new Map(JSON.parse(html.match(/const RECIPES=(\[.*?\]);/s)[1]).map(r=>[r.id,r]));
for(const name of ['approved-r4-1.json','published-r15.json'])for(const r of JSON.parse(fs.readFileSync('app/data/'+name)).recipes)records.set(r.id,r);
const sandbox={window:{},DRIVE_PHOTOS:{},photoBundles:new Map(),loadDrivePhoto(){},esc:s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))};vm.createContext(sandbox);
vm.runInContext(fs.readFileSync('app/data/recovered-photos.js','utf8'),sandbox);
vm.runInContext(layout.slice(layout.indexOf('function saporeRecoveredPhoto'),layout.indexOf('// Shared R3 layout')),sandbox);
vm.runInContext(html.slice(html.indexOf('function photoMarkup(r){'),html.indexOf('const image=photoMarkup(r);')),sandbox);
const before=JSON.stringify([...records]),assets=new Set(),photos=sandbox.window.SAPORE_RECOVERED_PHOTOS.photos;
for(const [id,entry]of Object.entries(photos)){
 const r=records.get(id);assert.ok(r,id);assert.ok(sandbox.saporeRecoveredPhoto(r),id+' source');
 const markup=sandbox.photoMarkup(r);assert.ok(markup.includes('src="'+entry.src+'"'),id+' markup');assert.ok(markup.includes('onerror='),id+' fallback');
 const bytes=fs.readFileSync('app/'+entry.src);assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),entry.sha256,id+' bytes');assets.add(entry.src);
 assert.equal(sandbox.saporeRecoveredPhoto({...r,source:'https://example.invalid/another-recipe'}),null);
 const original=entry.src;entry.src='https://example.invalid/wrong.jpg';assert.equal(sandbox.saporeRecoveredPhoto(r),null);entry.src=original;
}
const helper=sandbox.saporeRecoveredPhoto;delete sandbox.saporeRecoveredPhoto;assert.doesNotThrow(()=>sandbox.photoMarkup(records.values().next().value),'mixed cache must not break recipe opening');sandbox.saporeRecoveredPhoto=helper;
assert.equal(JSON.stringify([...records]),before,'recipe contents unchanged');
console.log(JSON.stringify({status:'PASS',bindings:Object.keys(photos).length,assetHashes:assets.size,recordsUnchanged:true,sourceAndPathGuards:true}));
