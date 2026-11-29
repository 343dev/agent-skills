'use strict';
/* Presentation-only grouping. Synthetic group nodes never represent an entity. */
function graphModel(nodes, flows, subject, threshold=12) {
  const index=new Map(nodes.map(n=>[n.id,n]));
  const incident=new Map();
  for(const f of flows)for(const id of [f.from,f.to]){if(!incident.has(id))incident.set(id,[]);incident.get(id).push(f);}
  const buckets=new Map();
  for(const n of nodes){
    const edges=incident.get(n.id)||[];
    if(n.id===subject||n.kind!=='address'||!['','UNKNOWN',undefined].includes(n.risk)||edges.length!==1||n.evidence_ids?.length)continue;
    const f=edges[0],other=f.from===n.id?f.to:f.from;
    if(f.relation!=='onchain'||f.service_boundary)continue;
    const direction=f.from===n.id?'in':'out';
    const key=JSON.stringify([other,f.asset,direction]);
    if(!buckets.has(key))buckets.set(key,{other,asset:f.asset,direction,members:[],flowIds:[]});
    buckets.get(key).members.push(n.id);buckets.get(key).flowIds.push(f.id);
  }
  const groups=[...buckets.values()].filter(g=>g.members.length>=threshold).map((g,i)=>({...g,id:'group:'+i}));
  const hiddenNodes=new Set(groups.flatMap(g=>g.members)),hiddenFlows=new Set(groups.flatMap(g=>g.flowIds));
  return {nodes:nodes.filter(n=>!hiddenNodes.has(n.id)),flows:flows.filter(f=>!hiddenFlows.has(f.id)),groups};
}
if(typeof module!=='undefined')module.exports={graphModel};
