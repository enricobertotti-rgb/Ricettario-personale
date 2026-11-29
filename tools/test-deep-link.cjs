const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync('app/index.html','utf8');
const match=source.match(/function openRecipeDeepLink\(\)\{.*?\}(?=function pdfLink)/);
assert(match,'actual deep-link function not found');
for(const [hash,expected] of [
 ['#recipe=gz:en:brioche-swirls','gz:en:brioche-swirls'],
 ['#recipe=gz%3Aen%3Abrioche-swirls','gz:en:brioche-swirls'],
 ['#recipe=GZ-00610','GZ-00610'],['#recipe=SAP_A-1','SAP_A-1'],
 ['#recipe=%',null],['#recipe=a%2Fb',null],['#recipe=a%20b',null],
 ['#recipe=%253A',null],['#recipe=',null],['#other=GZ-00610',null],
 ['#recipe=a&x=b',null],['#recipe=%3Cscript%3E',null]]){
 let opened=null;const context={window:{location:{hash}},searchNavIds:['x'],openRecipeById:id=>opened=id};
 vm.runInNewContext(match[0]+';openRecipeDeepLink();',context);
 assert.strictEqual(opened,expected,hash);
 assert.deepStrictEqual(context.searchNavIds,expected===null?['x']:null,hash+' navigation state');
}
console.log('12 deep-link regressions PASS');
