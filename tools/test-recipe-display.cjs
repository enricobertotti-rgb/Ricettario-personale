const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const layout=fs.readFileSync(process.env.SAPORE_TEST_LAYOUT_FILE||'app/layout-r3.js','utf8');
const sandbox={preparationSteps:x=>x,esc:s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))};
vm.createContext(sandbox);
vm.runInContext(layout.slice(layout.indexOf('// Shared R3 layout'),layout.indexOf('// One initial load')),sandbox);
const feed=JSON.parse(fs.readFileSync('app/data/published-r15.json','utf8')).recipes;
const actual=feed.find(r=>r.id==='SAP-GZ-EN-SAVORY_OLIVE_MADELEINES');
const before=JSON.stringify(actual),rendered=sandbox.recipeMethod(actual)+sandbox.recipeMetrics(actual);
for(const key of ['safety_notes','variants','originalTimes','notes']){
 assert.ok(rendered.includes(sandbox.esc(actual[key])),'missing approved text '+key);
 assert.ok(rendered.includes('data-recipe-field="'+key+'"'),'missing visible field '+key);
}
assert.equal(JSON.stringify(actual),before,'recipe must remain unchanged');
const array={steps:['Step'],notes:['First paragraph','Second paragraph'],safety_notes:['Safety A','Safety B'],variants:['Variant A','Variant B']};
const arrayHtml=sandbox.recipeMethod(array);
for(const value of [...array.notes,...array.safety_notes,...array.variants])assert.ok(arrayHtml.includes('<p>'+value+'</p>'));
assert.ok(!arrayHtml.includes('First paragraph,Second paragraph'),'array must not become comma-joined prose');
const escaped=sandbox.recipeMethod({steps:['Step'],notes:'<img onerror="bad">',safety_notes:'<script>bad</script>',variants:['<b>variant</b>']});
assert.ok(!escaped.includes('<script>')&&!escaped.includes('<img')&&!escaped.includes('<b>'));
assert.ok(escaped.includes('&lt;script&gt;bad&lt;/script&gt;'));
const absent=sandbox.recipeMethod({steps:['Step'],notes:[],safety_notes:' ',variants:null});
for(const key of ['notes','safety_notes','variants'])assert.ok(!absent.includes('data-recipe-field="'+key+'"'));
const legacy=sandbox.recipeMetrics({serves:4,prep:'10 min',originalTimes:{prep:'8 min',cook:'20 min',rest:'1 ora'}});
assert.ok(legacy.includes('10 min')&&!legacy.includes('8 min'));
assert.ok(legacy.includes('20 min')&&legacy.includes('1 ora')&&legacy.includes('<dd>4</dd>'));
// TEMPI06: preserve the source's full total, including qualifications.
const totalText='Riferimento parziale: circa 5 ore; totale esatto non calcolabile.';
const structuredTime={prep:'10 min',originalTimes:{total:totalText,rest:'1 ora'}};
const totalBefore=JSON.stringify(structuredTime), totalHtml=sandbox.recipeMetrics(structuredTime);
assert.ok(totalHtml.includes('data-recipe-field="total"')&&totalHtml.includes('<dt>Tempo totale</dt>')&&totalHtml.includes('<dd>'+sandbox.esc(totalText)+'</dd>'));
assert.equal(JSON.stringify(structuredTime),totalBefore);
for(const missing of [null,' ',{},42])assert.ok(!sandbox.recipeMetrics({originalTimes:{total:missing}}).includes('data-recipe-field="total"'));
assert.ok(!sandbox.recipeMetrics({originalTimes:'Tempo testuale precedente'}).includes('data-recipe-field="total"'));
assert.ok(sandbox.recipeMetrics({originalTimes:{total:'<em>Testo letterale</em>'}}).includes('&lt;em&gt;Testo letterale&lt;/em&gt;'));
const pinza=feed.find(r=>r.id==='SRC-5cae725092afd0bc');
assert.ok(pinza&&typeof pinza.originalTimes?.total==='string'&&pinza.originalTimes.total.trim(),'Pinza regression fixture missing');
assert.ok(sandbox.recipeMetrics(pinza).includes('<dd>'+sandbox.esc(pinza.originalTimes.total)+'</dd>'));
// Every supported field in the current public feed must survive display escaping.
for(const r of feed){
 const html=sandbox.recipeMethod(r)+sandbox.recipeMetrics(r);
 for(const field of ['notes','safety_notes','variants'])for(const text of (Array.isArray(r[field])?r[field]:[r[field]])){
  if(typeof text==='string'&&text.trim())assert.ok(html.includes(sandbox.esc(text)),r.id+' '+field);
 }
 if(typeof r.originalTimes==='string'&&r.originalTimes.trim())assert.ok(html.includes(sandbox.esc(r.originalTimes)),r.id+' originalTimes');
 if(typeof r.originalTimes?.total==='string'&&r.originalTimes.total.trim())assert.ok(html.includes('<dd>'+sandbox.esc(r.originalTimes.total)+'</dd>'),r.id+' total');
}
console.log(JSON.stringify({ok:true,feed_recipes:feed.length,groups:7,recipe_unchanged:true}));
