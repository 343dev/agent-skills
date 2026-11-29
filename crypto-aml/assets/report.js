'use strict';
const dataset = JSON.parse(document.getElementById('dataset').textContent);
const byId = id => document.getElementById(id);
const ui=dataset.ui, locale=dataset.language;
const relationNames={onchain:ui.onchain,indirect:ui.indirect,hypothesis:ui.hypothesized,unknown:ui.continuation,protocol:ui.protocol_link};
let limit=160;
const fmtDate=s=>new Intl.DateTimeFormat(locale,{dateStyle:'medium',timeStyle:'short'}).format(new Date(s));
let cy;
function details(title, lines, flow) {
  const box = byId('details'); box.replaceChildren();
  const strong = document.createElement('strong'); strong.textContent=title; box.append(strong);
  for(const line of lines){ const p=document.createElement('p');p.textContent=line;box.append(p); }
  if(flow){
    for(const id of flow.evidence_ids || []){const a=document.createElement('a');a.className='ref';a.href='#e-'+id;a.textContent=id;box.append(a);}
    try{const u=new URL(flow.explorer_url);if(u.protocol==='https:'&&!u.username&&!u.password){const a=document.createElement('a');a.href=u.href;a.textContent=ui.explorer+' ↗';a.target='_blank';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';box.append(a);}}catch{}
  }
}
for(const asset of [...new Set(dataset.flows.map(f=>f.asset))]){const option=document.createElement('option');option.value=asset;option.textContent=asset;byId('asset').append(option);}
for(const asset of [...new Set(dataset.flows.map(f=>f.asset))].filter(a=>!dataset.transactions.some(t=>t.asset===a))){const o=document.createElement('option');o.value=asset;o.textContent=asset;byId('analytics-asset').append(o);}
function draw(){
  const asset=byId('asset').value, relation=byId('relation').value,since=byId('since').value,until=byId('until').value;
  const blockchain=byId('blockchain')?.value||'', counterparty=byId('counterparty')?.value||'', operation=byId('operation')?.value||'', risk=byId('risk-filter')?.value||'';
  const inPeriod=f=>!f.time||((!since||Date.parse(f.time)>=Date.parse(since+'T00:00:00Z'))&&(!until||Date.parse(f.time)<Date.parse(until+'T00:00:00Z')+86400000));
  const matching=dataset.flows.filter(f=>(!asset||f.asset===asset)&&(!relation||f.relation===relation)&&inPeriod(f)&&(!blockchain||[f.source_chain,f.destination_chain,f.blockchain].includes(blockchain))&&(!counterparty||f.counterparty===counterparty)&&(!operation||f.operation===operation)&&(!risk||f.risk===risk));
  matching.sort((a,b)=>Date.parse(b.time)-Date.parse(a.time));
  const visible=matching.slice(0,limit), ids=new Set(visible.flatMap(f=>[f.from,f.to]));
  const allNodes=dataset.nodes.filter(n=>ids.has(n.id));
  const model=byId('group-nodes').checked?graphModel(allNodes,visible,dataset.subject):{nodes:allNodes,flows:visible,groups:[]};
  const nodes=model.nodes;
  const elements=[...nodes.map(n=>({data:{id:'n:'+n.id,label:(n.label||n.id).length>30?(n.label||n.id).slice(0,12)+'…'+(n.label||n.id).slice(-8):(n.label||n.id),original:n.id,risk:n.risk||'',kind:n.kind||'',subject:n.id===dataset.subject}})),...model.flows.map(f=>({data:{id:'f:'+f.id,source:'n:'+f.from,target:'n:'+f.to,label:(f.cross_chain?(ui[f.status]||ui.unknown)+' · ':'')+f.amount+(f.service_boundary?' ◆ '+f.service_boundary:''),relation:f.relation,boundary:!!f.service_boundary,original:f.id,crossChain:!!f.cross_chain}}))];
  for(const g of model.groups){elements.push({data:{id:g.id,label:ui.grouped+' · '+new Intl.NumberFormat(locale).format(g.members.length),kind:'display_group',group:g}});elements.push({data:{id:'group-edge:'+g.id,source:g.direction==='in'?g.id:'n:'+g.other,target:g.direction==='in'?'n:'+g.other:g.id,label:new Intl.NumberFormat(locale).format(g.flowIds.length)+' · '+ui.count,relation:'display_group'}});}
  if(cy)cy.destroy();
  cy=cytoscape({container:byId('graph'),elements,layout:{name:nodes.length>12?'breadthfirst':'grid',roots:dataset.subject&&ids.has(dataset.subject)?['n:'+dataset.subject]:undefined,directed:false,rows:nodes.length<=12?1:undefined,padding:65,spacingFactor:1.25,avoidOverlap:true},minZoom:0.15,maxZoom:3,style:[
    {selector:'node',style:{'label':'data(label)','background-color':'#688e91','color':'#657383','font-size':11,'text-valign':'bottom','text-margin-y':9,'text-wrap':'ellipsis','text-max-width':135,'width':32,'height':32}},
    {selector:'node[kind = "display_group"]',style:{'shape':'round-rectangle','background-color':'#8a89a6','width':55,'height':42}},
    {selector:'node[?subject]',style:{'border-width':5,'border-color':'#0072b2','width':48,'height':48}},
    {selector:'node[kind = "protocol_action"]',style:{'shape':'diamond','background-color':'#5b65b0','width':52,'height':52}},
    {selector:'edge[relation = "protocol"]',style:{'width':3,'line-color':'#5b65b0','target-arrow-color':'#5b65b0'}},
    {selector:'node[kind = "transaction"]',style:{'shape':'round-rectangle','background-color':'#718096','width':24,'height':24}},
    {selector:'node[kind = "cex"], node[kind = "bridge"]',style:{'shape':'diamond','background-color':'#b78d4b','width':44,'height':44}},
    {selector:'node[risk = "HIGH"],node[risk = "CRITICAL"]',style:{'border-width':4,'border-color':'#bc6e55'}},
    {selector:'edge',style:{'width':1.8,'line-color':'#8b9da8','target-arrow-color':'#8b9da8','target-arrow-shape':'triangle','curve-style':'bezier','label':'data(label)','font-size':10,'color':'#657383','text-rotation':'none','text-margin-y':-16,'text-background-color':'#f5f6f8','text-background-opacity':0.9,'text-background-padding':3}},
    {selector:'edge[relation = "indirect"]',style:{'line-style':'dashed'}},
    {selector:'edge[relation = "hypothesis"],edge[relation = "unknown"]',style:{'line-style':'dotted','opacity':0.65}},
    {selector:'edge[?boundary]',style:{'line-color':'#b78d4b','target-arrow-color':'#b78d4b','line-style':'dashed'}},
    {selector:'.dimmed',style:{'opacity':0.12}},
    {selector:':selected',style:{'border-width':4,'border-color':'#386a69','line-color':'#386a69'}}]});
  cy.on('tap','node',event=>{if(event.target.data('group')){const g=event.target.data('group');details(ui.grouped,[ui.group_note,...g.members.slice(0,12)]);byId('group-nodes').checked=false;draw();details(ui.grouped,[ui.group_note,...g.members.slice(0,12)]);return;}const n=dataset.nodes.find(n=>n.id===event.target.data('original'));details(n?.label||event.target.data('original'),[event.target.data('original'),ui.type+': '+(ui[n?.kind]||ui.address)+'. '+ui.ownership,...(n?.action?[ui.status+': '+(ui[n.action.status]||ui.unknown),...Object.entries(n.action.metadata||{}).map(([k,v])=>k+': '+JSON.stringify(v))]:[])],{evidence_ids:n?.evidence_ids||n?.action?.evidence_ids||[]});});
  cy.on('dbltap','node',event=>{const neighborhood=event.target.closedNeighborhood();cy.elements().addClass('dimmed');neighborhood.removeClass('dimmed');cy.fit(neighborhood,60);});
  cy.on('tap',event=>{if(event.target===cy)cy.elements().removeClass('dimmed');});
  cy.on('tap','edge',event=>{if(event.target.data('relation')==='display_group'){details(ui.grouped,[ui.group_note]);return;}const f=visible.find(f=>f.id===event.target.data('original'));const extra=[f.from+' → '+f.to,f.time?fmtDate(f.time):ui.unknown,relationNames[f.relation]||ui.hypothesized,f.service_boundary?ui.boundary:ui.ownership,...['status','native_confirmation_status','operation','source_chain','destination_chain','counterparty','fees','refunds','streaming','source_evidence_ids','conflicts','txid','confidence','limitations'].filter(k=>f[k]!==undefined).map(k=>(ui[k]||k)+': '+(typeof f[k]==='object'?JSON.stringify(f[k]):f[k])),f.destination_tag!==undefined&&f.destination_tag!==null?'Destination Tag: '+f.destination_tag:'',f.amount_basis||''];details(f.amount,extra,f);});
  byId('graph-count').textContent=ui.shown+': '+new Intl.NumberFormat(locale).format(visible.length)+' / '+new Intl.NumberFormat(locale).format(matching.length)+' · '+ui.groups_shown+': '+model.groups.length;
  byId('more').hidden=matching.length<=limit;
  details(visible.length?ui.graph:ui.empty,[ui.graph_help,ui.ownership]);
}
for(const id of ['asset','relation','since','until','blockchain','counterparty','operation','risk-filter','group-nodes'])byId(id)?.addEventListener('change',draw);
// Keep the date and asset controls aligned across the graph and analytics views.
for(const [left,right] of [['asset','analytics-asset'],['since','analytics-since'],['until','analytics-until']]){
 const a=byId(left),b=byId(right);a.addEventListener('change',()=>{b.value=a.value;analytics();});b.addEventListener('change',()=>{a.value=b.value;draw();});
}
for(const [id,key] of [['blockchain','source_chain'],['counterparty','counterparty'],['operation','operation'],['risk-filter','risk']]){
 const values=[...new Set(dataset.flows.map(f=>f[key]).filter(v=>v!==undefined&&v!==null&&v!==''))].map(String).sort();
 for(const value of values){const o=document.createElement('option');o.value=value;o.textContent=value;byId(id)?.append(o);}
}
byId('fit').addEventListener('click',()=>{cy.elements().removeClass('dimmed');cy.fit(undefined,40);});
byId('theme').addEventListener('click',()=>document.body.classList.toggle('dark'));
if(matchMedia('(prefers-color-scheme: dark)').matches)document.body.classList.add('dark');
function summaryGraph(){
  const image=byId('summary-graph');
  const selected=new Set(dataset.summary_route_ids);
  const flows=dataset.flows.filter(f=>selected.has(f.id));
  if(!flows.length||image.getAttribute('src'))return;
  const ids=new Set(flows.flatMap(f=>[f.from,f.to]));
  const elements=dataset.nodes.filter(n=>ids.has(n.id)).map(n=>{
    const label=n.kind==='protocol_action'&&n.action ? n.action.protocol+' · '+(ui[n.action.operation]||n.action.operation) : n.label||n.id;
    return {data:{id:'n:'+n.id,label:label.length>24?label.slice(0,9)+'…'+label.slice(-7):label,kind:n.kind,risk:n.risk||'',subject:n.id===dataset.subject}};
  });
  elements.push(...flows.map(f=>({data:{id:'f:'+f.id,source:'n:'+f.from,target:'n:'+f.to,
    label:'',relation:f.relation,boundary:!!f.service_boundary}})));
  const host=document.createElement('div');host.className='graph-snapshot';document.body.append(host);
  const graph=cytoscape({container:host,elements,style:[...cy.style().json(),
    {selector:'node',style:{'font-size':15,'color':'#263849'}},
    {selector:'edge',style:{'font-size':14,'color':'#263849','text-margin-y':-12}}],
    layout:{name:'breadthfirst',directed:true,spacingFactor:1.65}});
  try{image.src=graph.png({full:true,bg:'#ffffff',scale:2,maxWidth:1400,maxHeight:700});image.hidden=false;}
  finally{graph.destroy();host.remove();}
}
function printGraph(){
  const mode=byId('print-mode').value;
  document.body.dataset.printMode=mode;
  snapshotCharts();
  if(mode==='summary'){summaryGraph();return;}
  document.querySelectorAll('details').forEach(d=>d.open=true);
  const image=byId('graph-print');
  if(cy&&cy.nodes().length){image.src=cy.png({full:true,bg:'#ffffff',maxWidth:1400,maxHeight:850});image.hidden=false;}
  else{image.removeAttribute('src');image.hidden=true;}
}
byId('print').addEventListener('click',()=>{printGraph();window.print();});
window.addEventListener('beforeprint',printGraph);
draw();

byId('more').addEventListener('click',()=>{limit+=160;draw();});
byId('investigation-details').addEventListener('toggle',()=>{if(byId('investigation-details').open){cy.resize();cy.fit(undefined,40);}});
for(const a of document.querySelectorAll('a.ref'))a.addEventListener('click',()=>{const target=byId(decodeURIComponent(a.hash.slice(1)));for(let p=target;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;});
function focusTransaction(id){
 const flow=dataset.flows.find(f=>f.transaction_id===id);if(!flow)return;
 byId('investigation-details').open=true;
 for(const key of ['asset','relation','since','until'])byId(key).value='';
 byId('group-nodes').checked=false;
 const ordered=[...dataset.flows].sort((a,b)=>Date.parse(b.time)-Date.parse(a.time));
 limit=Math.max(limit,ordered.findIndex(f=>f.id===flow.id)+1);draw();
 requestAnimationFrame(()=>{cy.resize();const edge=cy.getElementById('f:'+flow.id);if(edge.length){edge.emit('tap');cy.fit(edge.connectedNodes().union(edge),70);byId('graph').scrollIntoView({behavior:'smooth'});}});
}
for(const b of document.querySelectorAll('.event-link'))b.addEventListener('click',()=>focusTransaction(b.dataset.tx));
const charts=[echarts.init(byId('activity-chart'),null,{renderer:'svg'}),echarts.init(byId('volume-chart'),null,{renderer:'svg'})];
for(const asset of [...new Set(dataset.transactions.map(t=>t.asset))]){const o=document.createElement('option');o.value=asset;o.textContent=asset;byId('analytics-asset').append(o);}
function analytics(){
 const asset=byId('analytics-asset').value,since=byId('analytics-since').value,until=byId('analytics-until').value;
 const allScoped=dataset.transactions.filter(t=>(!asset||t.asset===asset)&&(!since||Date.parse(t.time)>=Date.parse(since))&&(!until||Date.parse(t.time)<Date.parse(until)+86400000)&&(!byId('blockchain')?.value||t.blockchain===byId('blockchain').value)&&(!byId('counterparty')?.value||t.counterparty===byId('counterparty').value)&&(!byId('operation')?.value||t.operation===byId('operation').value)&&(!byId('risk-filter')?.value||t.risk===byId('risk-filter').value));
 const txs=allScoped.filter(t=>t.confirmed===true);
 const unknownCount=allScoped.length-txs.length;
 document.querySelectorAll('[data-key-event]').forEach(li=>{const kind=byId('event-filter').value;li.hidden=!((!asset||li.dataset.asset===asset)&&(!since||Date.parse(li.dataset.time)>=Date.parse(since))&&(!until||Date.parse(li.dataset.time)<Date.parse(until)+86400000)&&(!kind||li.dataset.reasons.split(' ').includes(kind)));});
 byId('events-empty').hidden=!!document.querySelector('[data-key-event]:not([hidden])');
 document.querySelectorAll('[data-event]').forEach(li=>{li.hidden=!((!asset||li.dataset.asset===asset)&&(!since||Date.parse(li.dataset.time)>=Date.parse(since))&&(!until||Date.parse(li.dataset.time)<Date.parse(until)+86400000));});
 const dayOf=t=>new Date(t.time).toISOString().slice(0,10);
 const days=[...new Set(txs.map(dayOf))].sort();
 const hasSubject=dataset.nodes.some(n=>n.id===dataset.subject);
 const incoming=t=>t.to===dataset.subject&&t.from!==dataset.subject;
 const outgoing=t=>t.from===dataset.subject&&t.to!==dataset.subject;
 const themeColor=getComputedStyle(document.body).getPropertyValue('--muted').trim();
 const common={animation:false,textStyle:{fontFamily:'system-ui',color:themeColor},color:['#0072b2','#d55e00','#009e73'],tooltip:{trigger:'axis',renderMode:'richText'},legend:{textStyle:{color:themeColor}},grid:{left:65,right:22,bottom:60,top:40,containLabel:true},xAxis:{type:'category',data:days.map(d=>new Intl.DateTimeFormat(locale,{dateStyle:'short'}).format(new Date(d)))},yAxis:{type:'value',axisLabel:{formatter:v=>new Intl.NumberFormat(locale,{notation:'compact'}).format(v)}},dataZoom:[{type:'inside'},{type:'slider',height:16,bottom:8}]};
 charts[0].setOption({...common,series:[{name:ui.count,type:'bar',data:days.map(d=>txs.filter(t=>dayOf(t)===d).length)}]},true);
 // BigInt aggregation is exact. Only safe, finite chart coordinates are converted to Number.
 let unsafe=false;
 function volumes(predicate){return days.map(d=>{const rows=txs.filter(t=>dayOf(t)===d&&predicate(t));if(rows.some(t=>t.decimals===null)){unsafe=true;return null;}const decimals=rows.length?rows[0].decimals:0;if(rows.some(t=>t.decimals!==decimals)){unsafe=true;return null;}const total=rows.reduce((v,t)=>v+BigInt(t.amount_raw),0n);const v=Number(total)/10**decimals;if(!Number.isFinite(v)||Math.abs(v)>Number.MAX_SAFE_INTEGER){unsafe=true;return null;}return v;});}
 const series=[{name:ui.inflow,type:'bar',data:volumes(incoming)},{name:ui.outflow,type:'bar',data:volumes(outgoing)}];
 const eligible=hasSubject&&new Set(txs.map(t=>t.asset)).size===1&&!txs.some(t=>t.asset.startsWith('btc:')||t.asset==='native:BTC')&&!unsafe;
 charts[1].clear();if(eligible)charts[1].setOption({...common,series},true);
 byId('volume-chart').hidden=byId('volume-title').hidden=!eligible||!txs.length;
 byId('activity-chart').hidden=!txs.length;
 byId('analytics-empty').textContent=(unknownCount?ui.execution_unknown_count.replace('{count}',new Intl.NumberFormat(locale).format(unknownCount))+' · ':'')+(!txs.length?ui.empty:!hasSubject?ui.choose_subject:!eligible?ui.analytics_note:'');
 charts.forEach(c=>c.resize());
}
for(const id of ['blockchain','counterparty','operation','risk-filter'])byId(id).addEventListener('change',analytics);
for(const id of ['analytics-asset','analytics-since','analytics-until','event-filter'])byId(id).addEventListener('change',analytics);
byId('theme').addEventListener('click',analytics);
window.addEventListener('resize',()=>{charts.forEach(c=>c.resize());cy.resize();cy.fit(undefined,40);});
function snapshotCharts(){
  charts.forEach((chart,index)=>{
    const image=byId(index===0?'activity-print':'volume-print');
    image.hidden=chart.getDom().hidden;
    if(image.hidden)return;
    chart.resize({width:640,height:218});
    image.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(chart.renderToSVGString());
  });
}
window.addEventListener('afterprint',()=>{charts.forEach(c=>c.resize());});
analytics();
