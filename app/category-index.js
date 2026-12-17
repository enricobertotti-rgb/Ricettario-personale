// Presentation groups only: original recipe categories and provenance stay intact.
const SAPORE_GROUPS = [
 ['basi','Preparazioni di base',['Brodi, fondi e fumetti','Impasti e sfoglie','Salse e condimenti','Creme e farciture','Glasse, bagne e altre basi dolci','Confetture e conserve','Altre preparazioni']],
 ['antipasti','Antipasti',[]],
 ['primi','Primi piatti',['Pasta','Gnocchi','Riso e risotti','Couscous e altri cereali','Zuppe e minestre','Altri primi']],
 ['secondi','Secondi piatti',['Carne','Pesce, molluschi e crostacei','Uova','Legumi, verdure e formaggi','Altri secondi']],
 ['contorni','Contorni',[]],
 ['salati','Panificati salati',['Pane e focacce','Pizza','Torte salate e altri impasti']],
 ['lievitati','Lievitati dolci',['Grandi lievitati','Brioche e sfogliati','Altri lievitati']],
 ['dolci','Dolci e pasticceria',['Torte e biscotti','Dessert al cucchiaio','Gelati e sorbetti']],
 ['unici','Piatti unici',[]],
 ['bevande','Bevande',[]]
];
let saporeMacro='', saporeSub='', saporeCountry='', saporeCountryIndex=false;
function saporeBaseSection(category, name){
 if (/brodi|fondi|fumetti/.test(category) || /^(brod[oi]|fond[oi]|fumett[oi]|dashi|bouillon)\b/.test(name)) return 'Brodi, fondi e fumetti';
 if (/^(confettur[ae]|marmellat[ae]|conserv[ae]|compost[ae]|gelatina di frutta)\b/.test(name) || /confetture|conserve/.test(category)) return 'Confetture e conserve';
 if (/^(crema|ganache|namelaka|lemon curd)\b/.test(name)) return 'Creme e farciture';
 if (/^(caramello|meringa|bagna|glassa|pralinato)\b/.test(name)) return 'Glasse, bagne e altre basi dolci';
 if (/^impasti|^sfoglie/.test(category) || /^(pasta|impasto|sfoglia|pan di spagna|dacquoise|biscuit|marzapane)\b/.test(name)) return 'Impasti e sfoglie';
 if (/^(roux|besciamella)\b/.test(name) || /salse|sughi|condimenti/.test(category)) return 'Salse e condimenti';
 return 'Altre preparazioni';
}
function saporeFirstSection(category, name){
 if (/zuppe|minestre|vellutate/.test(category) || /^(zuppa|minestra|minestrone|vellutata|gazpacho)\b/.test(name)) return 'Zuppe e minestre';
 if (/^(malloreddus|gnocchetti sardi|fregola|fregula)\b/.test(name)) return 'Pasta';
 if (/^(gnocch|canederl|pisarei|sp[aä]tzle)/.test(name)) return 'Gnocchi';
 if (/^(riso|risotto|risi e bisi|insalata di riso|arancin[oi])\b/.test(name)) return 'Riso e risotti';
 if (/^(cous\s?cous|polenta|farrotto|orzotto|bulgur|quinoa)\b/.test(name) ||
     (/\b(orzo|farro|miglio|bulgur|quinoa)\b/.test(name) && /risotti|cereali/.test(category))) return 'Couscous e altri cereali';
 if (/pasta|gnocchi/.test(category) || /^(pasta|spaghetti|tagliatelle|ravioli|lasagn[ae]|cannelloni)\b/.test(name)) return 'Pasta';
 return 'Altri primi';
}
function saporeSecondSection(category, name){
 if (/pesce|molluschi|crostacei/.test(category)) return 'Pesce, molluschi e crostacei';
 if (/^(uova|frittata|gyeran-mari|shakshuka|tortilla de patatas)\b/.test(name) || (/uova/.test(category) && /\buova\b/.test(name))){
  if (!/senza uova|vegan[ao]/.test(name)) return 'Uova';
 }
 if (/carne/.test(category)) return 'Carne';
 if (/vegetarian|legumi|formaggi/.test(category)) return 'Legumi, verdure e formaggi';
 // Generic "Secondi piatti": recognise the dish itself, never a garnish.
 if (/^(salmone|baccalà|branzino|orata|polpo|cozze|vongole|seppie|calamari|gamberi|scampi)\b/.test(name)) return 'Pesce, molluschi e crostacei';
 if (/^(butter chicken|pollo|manzo|vitello|maiale|agnello|coniglio|tacchino)\b/.test(name)) return 'Carne';
 if (/^(frico|falafel|burger di legumi|polpette di lenticchie)\b/.test(name)) return 'Legumi, verdure e formaggi';
 return 'Altri secondi';
}
function saporeGroup(r){
 const c=String(r.category||'').trim().toLowerCase(), n=String(r.name||'').trim().toLowerCase();
 if(/^(panettone|pandoro|colomba)\b/.test(n))return ['lievitati','Grandi lievitati'];
 if(/^(brioche|croissant|cornetti|pain au chocolat)\b/.test(n)&&!/salat/.test(n))return ['lievitati','Brioche e sfogliati'];
 if(/preparazioni di base|creme, impasti|salse|sughi|condimenti|^brodi|^fondi|^impasti|^confetture|^conserve/.test(c) || /^(roux|besciamella|brodo|fumetto|fondo (bruno|bianco))\b/.test(n))return ['basi',saporeBaseSection(c,n)];
 if(/colazione|lievitati dolci/.test(c)){
  if(/panettone|pandoro|colomba/.test(n))return ['lievitati','Grandi lievitati'];
  if(/brioche|croissant|cornett|sfogliat|pain au chocolat/.test(n))return ['lievitati','Brioche e sfogliati'];
  // Breakfast is not synonymous with yeast dough: preserve non-leavened desserts.
  if(/pancake|waffle|porridge|crep[eè]|cr[eê]pe/.test(n))return ['dolci','Torte e biscotti'];
  return (r.ingredients||[]).some(x=>/lievito di birra|lievito madre|pasta madre|licoli/i.test(x))?['lievitati','Altri lievitati']:['dolci','Torte e biscotti'];
 }
 if(/pane|focacce|panini|pizze|lievitati salati|torte salate/.test(c))return ['salati',/pizza|pizze|pinsa/.test(n)?'Pizza':/torta salata|quiche|strudel salato/.test(n)?'Torte salate e altri impasti':'Pane e focacce'];
 if(/primi|pasta|gnocchi|risotti|riso|cereali|zuppe|minestre|vellutate/.test(c))return ['primi',saporeFirstSection(c,n)];
 if(/secondi|uova/.test(c))return ['secondi',saporeSecondSection(c,n)];
 if(/verdure|contorni/.test(c))return ['contorni',''];
 if(/antipasti|aperitivi/.test(c))return ['antipasti',''];
 if(/bevande|cocktail/.test(c))return ['bevande',''];
 if(/gelati|sorbetti|granite/.test(c))return ['dolci','Gelati e sorbetti'];
 if(/dessert al cucchiaio|freddi/.test(c))return ['dolci','Dessert al cucchiaio'];
 if(/torte|dolci|biscotti|pasticceria/.test(c))return ['dolci','Torte e biscotti'];
 return ['unici',''];
}
const SAPORE_COUNTRIES = [
 ['Italia',/\b(italia|italian[aoei])\b/i],['Francia',/\b(francia|francese|francesi)\b/i],
 ['Spagna',/\b(spagna|spagnol[aoei])\b/i],['Portogallo',/\b(portogallo|portoghese)\b/i],
 ['Grecia',/\b(grecia|grec[ao])\b/i],['Germania',/\b(germania|tedesc[ao])\b/i],
 ['Austria',/\b(austria|austriac[ao])\b/i],['Regno Unito',/\b(regno unito|britannic[ao]|inghilterra)\b/i],
 ['Stati Uniti',/\b(stati uniti|statunitense|usa)\b/i],['Messico',/\b(messico|messican[ao])\b/i],
 ['Argentina',/\b(argentina|argentino)\b/i],['Brasile',/\b(brasile|brasilian[ao])\b/i],
 ['India',/\b(india|indian[aoei])\b/i],['Cina',/\b(cina|cinese|cinesi)\b/i],
 ['Giappone',/\b(giappone|giapponese|giapponesi)\b/i],['Corea',/\b(corea|corean[ao])\b/i],
 ['Thailandia',/\b(thailandia|thailandese|thailandesi)\b/i],['Vietnam',/\b(vietnam|vietnamita)\b/i],
 ['Libano',/\b(libano|libanese)\b/i],['Turchia',/\b(turchia|turc[ao])\b/i],
 ['Marocco',/\b(marocco|marocchin[ao])\b/i],['Perù',/\b(perù|peru|peruvian[ao])\b/i]
];
function saporeRecipeCountry(r){
 const explicit=r.country||r.countryOfOrigin||r.originCountry;
 if(typeof explicit==='string'&&explicit.trim())return explicit.trim();
 // Only the supplied origin field; never the author's country, URL or ingredients.
 const origin=String(r.origin||'');
 const matches=SAPORE_COUNTRIES.filter(([,rule])=>rule.test(origin));
 return matches.length===1?matches[0][0]:'';
}
function saporeVisibleRecipes(){
 return [...new Map(RECIPES.filter(r=>!r.aliasOf).map(r=>[r.id,r])).values()];
}
function saporeCountryMatches(r){
 const country=saporeRecipeCountry(r);
 return !saporeCountry||(saporeCountry==='__unknown'?!country:country===saporeCountry);
}
function saporeScope(r){
 const [macro,sub]=saporeGroup(r);
 return !r.aliasOf&&(!saporeMacro||macro===saporeMacro)&&(!saporeSub||saporeSub==='*'||sub===saporeSub)&&saporeCountryMatches(r);
}
function saporeCountryLabel(value){return value==='__unknown'?'Origine non indicata':value;}
function saporeIndexMarkup(){
 const visible=saporeVisibleRecipes(), countryCounts=new Map(), macroCounts=new Map(), subCounts=new Map();
 for(const recipe of visible){
  const country=saporeRecipeCountry(recipe)||'__unknown';
  countryCounts.set(country,(countryCounts.get(country)||0)+1);
  if(saporeCountry && country!==saporeCountry)continue;
  const [macro,sub]=saporeGroup(recipe);
  macroCounts.set(macro,(macroCounts.get(macro)||0)+1);
  if(macro===saporeMacro)subCounts.set(sub,(subCounts.get(sub)||0)+1);
 }
 const countries=[...countryCounts.keys()].filter(c=>c!=='__unknown').sort((a,b)=>a.localeCompare(b,'it'));
 const group=SAPORE_GROUPS.find(g=>g[0]===saporeMacro);
 const card=(attrs,label,count,unit='ricette',enabled=count>0)=>'<button class="categoryCard" '+attrs+(enabled?'':' disabled')+'><span class="catLabel">'+esc(label)+'<small>'+count+' '+(count===1?(unit==='paesi'?'paese':'ricetta'):unit)+'</small></span><span class="catArrow" aria-hidden="true">›</span></button>';
 const subgroups=group?group[2].filter(sub=>!sub.startsWith('Altr')||subCounts.has(sub)):[];
 let cards='';
 if(saporeCountryIndex && !saporeCountry){
  cards=countries.map(c=>card('data-country="'+esc(c)+'"',c,countryCounts.get(c))).join('');
  if(countryCounts.has('__unknown'))cards+=card('data-country="__unknown"','Origine non indicata',countryCounts.get('__unknown'));
 }else if(!group && !saporeCountry){
  cards=card('data-country-index="open"','Per paese',countries.length,'paesi',visible.length>0)+
   SAPORE_GROUPS.map(([id,label])=>card('data-macro="'+id+'"',label,macroCounts.get(id)||0)).join('');
 }else if(!saporeCountryIndex && group && !saporeSub){
  cards=subgroups.map(sub=>card('data-sub="'+esc(sub)+'"',sub,subCounts.get(sub)||0)).join('');
  if(group[2].length)cards+=card('data-sub="*"','Tutte le ricette',macroCounts.get(saporeMacro)||0);
 }
 const countrySelect='<div class="saporeCountry"><label for="countryFilter">Cucina per paese</label><select id="countryFilter"><option value="">Tutti i paesi</option>'+countries.map(c=>'<option value="'+esc(c)+'" '+(saporeCountry===c?'selected':'')+'>'+esc(c)+'</option>').join('')+'<option value="__unknown" '+(saporeCountry==='__unknown'?'selected':'')+'>Origine non indicata</option></select></div>';
 const macroSelect='<div class="saporeCountry"><label for="countryCategoryFilter">Categoria</label><select id="countryCategoryFilter"><option value="">Tutte le categorie</option>'+SAPORE_GROUPS.map(([id,label])=>'<option value="'+id+'" '+(saporeMacro===id?'selected':'')+'>'+esc(label)+'</option>').join('')+'</select></div>';
 const leaf=saporeSub && saporeSub!=='*';
 const subSelect=subgroups.length?'<div class="saporeCountry"><label for="countrySubFilter">Sottocategoria</label><select id="countrySubFilter"><option value="">Tutte</option>'+subgroups.map(sub=>'<option '+(saporeSub===sub?'selected ':'')+(subCounts.has(sub)?'':'disabled')+'>'+esc(sub)+'</option>').join('')+'</select></div>':'';
 const title=saporeCountryIndex?(saporeCountry?saporeCountryLabel(saporeCountry):'Per paese'):(leaf?saporeSub:group?group[1]:'Cosa cuciniamo?');
 const back=saporeCountryIndex?(saporeCountry?'<button data-country-index="open">Tutti i paesi</button>':'<button data-country-index="close">Indice</button>'):(saporeSub && group?'<button data-macro="'+saporeMacro+'">'+esc(group[1])+'</button>':group?'<button data-macro="">Indice</button>':'');
 const selectedCount=leaf?(subCounts.get(saporeSub)||0):(macroCounts.get(saporeMacro)||0);
 const quantity=count=>count+' '+(count===1?'ricetta':'ricette');
 let intro=quantity(visible.length)+' · '+SAPORE_GROUPS.length+' categorie principali';
 if(saporeCountryIndex)intro=saporeCountry?(group?quantity(selectedCount):quantity(countryCounts.get(saporeCountry)||0)):countries.length+' paesi · '+quantity(visible.length);
 else if(group)intro=quantity(selectedCount);
 return '<section class="index saporeIndex"><div class="indexTop"><h2 tabindex="-1">'+esc(title)+'</h2>'+back+'</div><p class="small categoryIntro">'+intro+'</p>'+
  (saporeCountryIndex?(saporeCountry?macroSelect+subSelect:''):(group?countrySelect:''))+recipeSearchInput()+
  '<div id="indexCategories" class="categoryGrid">'+cards+'</div></section>';
}
function saporeRenderIndexResults(){
 const target=el('searchResults');if(!target)return;
 const active=!!filter.trim(),scoped=!!(saporeMacro||saporeCountry);
 const grid=el('indexCategories');
 const group=SAPORE_GROUPS.find(([id])=>id===saporeMacro);
 const listing=saporeCountryIndex?!!saporeCountry:!!group && (group[2].length===0||!!saporeSub);
 grid.hidden=active||listing;
 el('clearSearch').hidden=!filter;
 const status=el('searchStatus');
 if(!active&&!listing){target.innerHTML='';status.textContent='';return;}
 if(active&&!recipeSearchCache)recipeSearchCache=saporeVisibleRecipes().map(recipeSearchIndex);
 const matches=active?recipeSearch(recipeSearchCache,filter).filter(x=>saporeScope(x.r)):saporeVisibleRecipes().filter(saporeScope).sort((a,b)=>a.name.localeCompare(b.name,'it')).map(r=>({r}));
 const rows=[...new Map(matches.map(row=>[row.r.id,row])).values()];
 status.textContent=rows.length+' '+(rows.length===1?'ricetta':'ricette')+(scoped?' nella selezione':' in tutto il ricettario');
 target.innerHTML=rows.map(({r,evidence})=>'<button data-openid="'+esc(r.id)+'"><div class="searchResultText"><strong>'+esc(r.name)+'</strong><small>'+esc(SAPORE_GROUPS.find(g=>g[0]===saporeGroup(r)[0])[1])+(saporeRecipeCountry(r)?' · '+esc(saporeRecipeCountry(r)):'')+'</small>'+(evidence?'<p>'+esc(evidence.label)+': '+esc(recipeSearchExcerpt(evidence,filter))+'</p>':'')+'</div><span aria-hidden="true">›</span></button>').join('')||'<p class="small">Nessuna ricetta con questi filtri. Cambia paese, categoria o ricerca.</p>';
}
function saporeInstallIndexEvents(){
 root.addEventListener('click',event=>{
  const b=event.target.closest('button');if(!b)return;
  if(b.dataset.countryIndex!==undefined||b.dataset.country!==undefined||b.dataset.macro!==undefined||b.dataset.sub!==undefined){
   event.stopImmediatePropagation();
   if(b.dataset.countryIndex!==undefined){
    saporeCountryIndex=b.dataset.countryIndex==='open';saporeCountry='';saporeMacro='';saporeSub='';filter='';
   }else if(b.dataset.country!==undefined){
    saporeCountryIndex=true;saporeCountry=b.dataset.country;saporeMacro='';saporeSub='';filter='';
   }else if(b.dataset.macro!==undefined){
    saporeMacro=b.dataset.macro;saporeSub='';
    filter='';
    if(!saporeMacro)saporeCountry='';
   }else saporeSub=b.dataset.sub;
   categoryIndex=true;selected=null;story=false;pantry=false;searchNavIds=null;draw();root.querySelector('.indexTop h2')?.focus();window.scrollTo(0,0);return;
  }
  if((b.id==='back'||b.id==='categoryToggle')&&searchNavIds?.length){
   event.stopImmediatePropagation();selected=null;categoryIndex=true;story=false;pantry=false;draw();return;
  }
  if(['indexToggle','openIndex','allCategories'].includes(b.id)){saporeMacro='';saporeSub='';saporeCountry='';saporeCountryIndex=false;}
 },true);
 root.addEventListener('change',event=>{
  if(event.target.id==='countryFilter'||event.target.id==='countryCategoryFilter'||event.target.id==='countrySubFilter'){
   if(event.target.id==='countryFilter')saporeCountry=event.target.value;
   else if(event.target.id==='countrySubFilter')saporeSub=event.target.value;
   else{saporeMacro=event.target.value;saporeSub='';}
   const focus=event.target.id;searchNavIds=null;draw();el(focus).focus();
  }
 });
}
