// No network or publication. Exercise the production loader on isolated records.
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict'),{webcrypto}=require('crypto');
const layout=fs.readFileSync(process.argv[2]||'app/layout-r3.js','utf8');
function canonical(v){if(Array.isArray(v))return '['+v.map(canonical).join(',')+']';if(v!==null&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}';return JSON.stringify(v)}
const fixtures=process.argv[3]?JSON.parse(fs.readFileSync(process.argv[3],'utf8')):[...JSON.parse(fs.readFileSync('app/index.html','utf8').match(/const RECIPES=(\[.*?\]);/s)[1]),...JSON.parse(fs.readFileSync('app/data/approved-r4-1.json','utf8')).recipes].map(row=>({row,sha256:require('crypto').createHash('sha256').update(canonical(row)).digest('hex')}));
const code=layout;
const baseline=fixtures.map(x=>x.row),first=baseline[0];
const correction={...first,name:'Synthetic isolated correction',ingredients:['1 g test ingredient'],steps:['Synthetic test only'],photo:null,reviewedRecordSha256:'a'.repeat(64),publicationUpdate:{baseAppSha256:fixtures[0].sha256,previousAppSha256:fixtures[0].sha256,reviewedDigest:'a'.repeat(64)}};
async function run(feed,enrich=false,base=baseline){
 const sandbox={RECIPES:structuredClone(base),CATEGORIES:[],recipeSearchCache:null,pantryIndexCache:null,draw(){},openRecipeDeepLink(){},window:{addEventListener(){}},crypto:webcrypto,TextEncoder,URL,AbortController,setTimeout,clearTimeout,console:{warn(){},error(...args){throw Error(args.join(' '))}},fetch:async()=>({ok:true,json:async()=>({schema:'sapore.app.published.v1',recipes:feed})})};
 vm.createContext(sandbox);
 if(enrich){const html=fs.readFileSync('app/index.html','utf8');const start=html.indexOf('const SAPORE_ORIGINAL_RECORDS=');const end=html.indexOf('const CATEGORIES=',start);assert.ok(start>=0&&end>start);sandbox.EDITORIAL_ENRICHMENT={[first.id]:{description:'Display-only text',story:'Display story',history_status:'display'}};vm.runInContext(html.slice(start,end),sandbox);}
 vm.runInContext(code,sandbox);await sandbox.loadPublishedRecipesR15();return sandbox;
}
(async()=>{
 const env=await run([correction]);assert.equal(env.RECIPES.length,baseline.length);assert.equal(env.RECIPES[0].name,correction.name);assert.equal(env.window.__saporePublicationImport.updated,1);
 for(const fixture of fixtures)assert.equal(await env.saporeRecordSha256(fixture.row),fixture.sha256,'Python/browser hash parity '+fixture.row.id);
 const enriched=await run([correction],true);assert.equal(enriched.RECIPES[0].reviewedRecordSha256,correction.reviewedRecordSha256);assert.equal(enriched.window.__saporePublicationImport.updated,1);
 const enrichedRejected=await run([{...correction,publicationUpdate:{...correction.publicationUpdate,baseAppSha256:'0'.repeat(64)}}],true);assert.equal(enrichedRejected.window.__saporePublicationImport.updated,0);assert.equal(enrichedRejected.RECIPES[0].description,'Display-only text');
 const rejected=await run([{...correction,publicationUpdate:{...correction.publicationUpdate,baseAppSha256:'0'.repeat(64)}}]);assert.equal(rejected.RECIPES[0].name,first.name);assert.equal(rejected.window.__saporePublicationImport.updated,0);
 const second={...correction,ingredients:['2 g test ingredient'],reviewedRecordSha256:'b'.repeat(64),publicationUpdate:{...correction.publicationUpdate,previousAppSha256:await env.saporeRecordSha256(correction),reviewedDigest:'b'.repeat(64)}};
 const updated=await run([second]);assert.equal(updated.RECIPES[0].ingredients[0],'2 g test ingredient');assert.equal(updated.RECIPES.length,baseline.length);
 const notice={...first,ingredients:[],steps:[],publicSafetyHold:true};
 const noticeHash=await env.saporeRecordSha256(notice);
 const protectedRun=await run([{...correction,publicationUpdate:{...correction.publicationUpdate,baseAppSha256:noticeHash,previousAppSha256:noticeHash}}],false,[notice]);
 assert.equal(protectedRun.window.__saporePublicationImport.updated,0);
 assert.deepEqual(protectedRun.RECIPES[0],notice);
 const corrupt=await run([{...correction,ingredients:[]}]);assert.equal(corrupt.RECIPES[0].name,first.name);
 require('child_process').execFileSync(process.execPath,[require('path').join(__dirname,'test-catalog-loading.cjs'),process.argv[2]||'app/layout-r3.js'],{stdio:'inherit'});
 console.log(JSON.stringify({status:'PASS',hashParity:fixtures.length,checks:['display enrichment preserves original hash','invalid enriched update rejected','stable ID update','stale hash rejected','second revision baseline preserved','incomplete update rejected']}));
})().catch(e=>{console.error(e);process.exit(1)});
