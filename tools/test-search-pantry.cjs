// Exercise the production search/parser functions without changing recipe data.
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const html=fs.readFileSync(process.argv[2]||'app/index.html','utf8');
const env={};vm.createContext(env);
for(const [start,end] of [
 ['function isIngredientSection','function preparationSteps'],
 ['const PANTRY_DICTIONARY=','let pantryDraft='],
 ['const RECIPE_SEARCH_STOP=','let recipeSearchCache=']
]){
 const a=html.indexOf(start),b=html.indexOf(end,a);
 assert.ok(a>=0&&b>a,'production function region exists: '+start);
 vm.runInContext(html.slice(a,b),env);
}
const baseline=JSON.parse(html.match(/const RECIPES=(\[.*?\]);/s)[1]);
const imported=JSON.parse(fs.readFileSync('app/data/approved-r4-1.json','utf8')).recipes;
const published=JSON.parse(fs.readFileSync('app/data/published-r15.json','utf8')).recipes;
env.catalog=[...new Map([...baseline,...imported,...published].map(row=>[row.id,row])).values()];
const before=JSON.stringify(env.catalog);
const evaluate=code=>JSON.parse(vm.runInContext('JSON.stringify('+code+')',env));
let checks=0;
const check=(condition,label)=>{assert.ok(condition,label);checks++;};
const search=query=>evaluate('recipeSearch(catalog.map(recipeSearchIndex),'+JSON.stringify(query)+').map(x=>x.r.id)');
check(search('curry').includes('GZ-03841'),'generic curry finds Curry verde Thai by title');
check(search('Curry verde Thai').includes('GZ-03841'),'full dish title remains searchable');
check(search('curry verde').includes('GZ-03841'),'partial dish title remains searchable');
check(!search('curry cipolla-not-present').includes('GZ-03841'),'unmatched remaining terms still reject');
const pantry=evaluate("pantryRecipeIndex(catalog.find(r=>r.id==='SRC-55ba6537bbc84dd6'))");
check(pantry.required.some(x=>x.key==='pasta sfoglia'),'real recipe includes puff pastry');
check(!pantry.required.some(x=>x.key==='pasta secca'),'PASTA heading is not dry pasta');
const headings=evaluate("ingredientEntries(catalog.find(r=>r.id==='SAP-GZ-EN-CHURROS').ingredients)");
check(headings.some(x=>x.heading==='FINITURA'),'FINITURA parsed as section');
check(!headings.some(x=>x.value&&/FINITURA/i.test(x.value)),'FINITURA absent from ingredient values');
env.fixtures=[
 {id:'dry',name:'Primo al sugo',ingredients:['200 g pasta secca'],steps:['Cuocere.']},
 {id:'puff',name:'Ventagli',ingredients:['230 g pasta sfoglia'],steps:['Cuocere.']},
 {id:'riceflour',name:'Dolce',ingredients:['100 g farina di riso'],steps:['Cuocere.']},
 {id:'rice',name:'Primo',ingredients:['100 g riso carnaroli'],steps:['Cuocere.']},
 {id:'wheatflour',name:'Impasto',ingredients:['100 g farina 00'],steps:['Cuocere.']}
];
const fixtureSearch=query=>evaluate('recipeSearch(fixtures.map(recipeSearchIndex),'+JSON.stringify(query)+').map(x=>x.r.id)');
check(fixtureSearch('pasta').includes('dry')&&!fixtureSearch('pasta').includes('puff'),'ingredient pasta does not silently match puff pastry');
check(fixtureSearch('riso').includes('rice')&&!fixtureSearch('riso').includes('riceflour'),'rice ingredient distinct from rice flour');
check(fixtureSearch('farina').includes('wheatflour')&&!fixtureSearch('farina').includes('riceflour'),'wheat flour ingredient distinct from rice flour');
check(fixtureSearch('farina di riso').includes('riceflour')&&!fixtureSearch('farina di riso').includes('rice'),'specific rice flour remains searchable');
check(JSON.stringify(env.catalog)===before,'search and parser preserve all catalog data');
console.log(JSON.stringify({status:'PASS',checks,catalog:env.catalog.length}));
