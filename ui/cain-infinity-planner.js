/* Generated from byte-pinned CAIN sources; no eval, external I/O or Node access in renderer. */
(function(root){"use strict";
const sha256=function sha256(text){
 const bytes=new TextEncoder().encode(String(text)),length=bytes.length,pad=new Uint8Array(Math.ceil((length+9)/64)*64);pad.set(bytes);pad[length]=128;const dv=new DataView(pad.buffer);dv.setUint32(pad.length-8,Math.floor(length/0x20000000));dv.setUint32(pad.length-4,(length*8)>>>0);
 const K=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
 let H=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);const w=new Uint32Array(64),rr=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let o=0;o<pad.length;o+=64){for(let i=0;i<16;i++)w[i]=dv.getUint32(o+i*4);for(let i=16;i<64;i++){const a=w[i-15],b=w[i-2];w[i]=((rr(a,7)^rr(a,18)^(a>>>3))+w[i-16]+(rr(b,17)^rr(b,19)^(b>>>10))+w[i-7])>>>0}let [a,b,c,d,e,f,g,h]=H;
 for(let i=0;i<64;i++){const t1=(h+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^((~e)&g))+K[i]+w[i])>>>0,t2=((rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c)))>>>0;h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0}
 H=H.map((v,i)=>(v+[a,b,c,d,e,f,g,h][i])>>>0)}
 return Array.from(H,x=>x.toString(16).padStart(8,"0")).join("")
};const shim={createHash(name){if(name!=="sha256")throw Error("hash");let s="";return {update(x){s+=String(x);return this},digest(fmt){if(fmt!=="hex")throw Error("format");return sha256(s)}}}};
const modules={
"receiver.js":function(module,exports,require){
"use strict";
/* Independent fixture receiver and reference search; never imported by either CAIN planner. */
const crypto=require("node:crypto");
const hash=x=>crypto.createHash("sha256").update(JSON.stringify(x)).digest("hex");
function accepted(v,ranges){return !ranges.some(r=>v[r[0]]<r[1]||v[r[0]]>r[2])}
function transit(c,src,a){
 for(const r of a.requires)if(!accepted(src,[r]))return null;
 const dst=src.map((v,i)=>{const d=a.delta.find(x=>x[0]===i),s=a.assign.find(x=>x[0]===i);return s?s[1]:d?v+d[1]:v});
 if(dst.some((v,i)=>v<0||v>c.limits[i])||dst.every((v,i)=>v===src[i]))return null;return dst;
}
function inspect(q,alt){
 const c=q.context;if(!Array.isArray(alt?.path)||alt.path.length>c.horizon)return {ok:false,reason:"path"};
 let v=c.initial.slice();const roles=[];
 for(const id of alt.path){const a=c.actions.find(x=>x.id===id);if(!a)return {ok:false,reason:"unknown action"};v=transit(c,v,a);roles.push(a.role);if(!v)return {ok:false,reason:"infeasible transition"}}
 const ok=accepted(v,c.target)&&(!alt.state||JSON.stringify(v)===JSON.stringify(alt.state))&&(!alt.roles||JSON.stringify(roles)===JSON.stringify(alt.roles));
 return {ok,state:v,roles,length:alt.path.length,receipt:hash({request:q,alternative:alt,verifiedState:v,verdict:ok})};
}
function exact(q){
 const c=q.context,queue=[{v:c.initial.slice(),d:0}],seen=new Set([c.initial.join("/")]);let at=0,ops=0;
 while(at<queue.length){
  const x=queue[at++];if(accepted(x.v,c.target))return {reachable:true,optimal:x.d,states:seen.size,oracleOps:ops};
  if(x.d>=c.horizon)continue;
  for(const a of c.actions){ops++;const v=transit(c,x.v,a);if(!v)continue;const k=v.join("/");if(!seen.has(k)){seen.add(k);queue.push({v,d:x.d+1})}}
 }
 return {reachable:false,optimal:null,states:seen.size,oracleOps:ops};
}
function astar(q){
 const c=q.context,k=q.constraints;
 const maxCells=Math.max(1,...c.actions.map(a=>a.delta.length+a.assign.length));
 const byCell=c.limits.map((l,i)=>Math.max(1,...c.actions.map(a=>a.assign.some(z=>z[0]===i)?l:Math.abs(a.delta.find(z=>z[0]===i)?.[1]||0))));
 function heuristic(v){const d=c.target.map(([i,l,h])=>[i,Math.max(l-v[i],v[i]-h,0)]);return Math.max(Math.ceil(d.filter(x=>x[1]>0).length/maxCells),...d.map(([i,z])=>Math.ceil(z/byCell[i])))}
 function distance(v){return c.target.reduce((s,[i,l,h])=>s+Math.max(l-v[i],v[i]-h,0)/(c.limits[i]+1),0)}
 const queue=[{v:c.initial.slice(),path:[],roles:[]}],seen=new Map([[c.initial.join("/"),0]]),hits=new Map();let used=0,expanded=0;
 while(queue.length&&used<k.budget&&hits.size<k.alternatives){
  queue.sort((a,b)=>(a.path.length+heuristic(a.v))-(b.path.length+heuristic(b.v))||distance(a.v)-distance(b.v)||a.path.length-b.path.length);
  const x=queue.shift();expanded++;
  if(accepted(x.v,c.target)){const key=x.roles.join(">"),old=hits.get(key);if(!old||x.path.length<old.path.length)hits.set(key,x);continue}
  if(x.path.length>=c.horizon)continue;
  for(const a of c.actions){
   if(used>=k.budget)break;used++;
   const v=transit(c,x.v,a);if(!v)continue;
   const path=x.path.concat(a.id),roles=x.roles.concat(a.role),key=v.join("/");
   // Same goal-alternative semantics as candidate: accept distinct role signatures before state dedup.
   if(accepted(v,c.target)){const sig=roles.join(">"),old=hits.get(sig);if(!old||path.length<old.path.length)hits.set(sig,{v,path,roles});continue}
   if((seen.get(key)??Infinity)<=path.length)continue;seen.set(key,path.length);queue.push({v,path,roles});
  }
 }
 const alternatives=[...hits.values()].sort((a,b)=>a.path.length-b.path.length).slice(0,k.alternatives).map((x,i)=>({id:"base-"+(i+1),path:x.path,roles:x.roles,state:x.v,cost:x.path.length}));
 return {status:alternatives.length?"proposed":used>=k.budget?"abstain_budget":"abstain_no_verified_plan",used,alternatives,expanded};
}
module.exports={inspect,exact,astar,transit,hash};

},
"R24/engine/planner.js":function(module,exports,require){
"use strict";
/* R24 adaptive experimental route: only use an evidence-backed macro when the same work
 profile has >=3 successful independently validated comparisons, no failures, and cost gain. */
const R=require("../../R22/engine/planner"),M=require("../../R23/engine/planner");
const clone=x=>JSON.parse(JSON.stringify(x)),check=(x,m)=>{if(!x)throw Error(m||"invalid")};
function profile(q){const c=q.context;return [c.initial.length<=4?"small":"wide",c.target.length===1?"single":"multiple",c.actions.reduce((n,a)=>n+a.requires.length,0)/c.actions.length>=.75?"guarded":"free",c.horizon<=6?"short":"long",q.constraints.budget<=120?"tight":"roomy"].join("/")}
function accountBase(q,solver=R.plan){
 // Reserve replay work for all requested alternatives, charge actual independent runtime replay steps.
 const worst=q.context.horizon*q.constraints.alternatives,available=q.constraints.budget-worst;
 if(available<=0)return {version:3,id:q.id,status:"abstain_budget",used:0,budget:q.constraints.budget,alternatives:[],method_program:[{node:"verification_reserve",reserved:worst}]};
 const r=solver({...q,constraints:{...q.constraints,budget:available}}),verified=[];
 let used=r.used;for(const a of r.alternatives){if(solver!==R.plan){const j=R.replay(q.context,a.path);check(j?.goal,"verification")} // R.plan already replays once
 used+=a.path.length;verified.push(a)}
 check(used<=q.constraints.budget,"budget");
 return {...r,version:3,id:q.id,used,budget:q.constraints.budget,alternatives:verified,method_program:[...(r.method_program||[]),{node:"account_replay",used:verified.reduce((s,a)=>s+a.path.length,0)}]};
}
function attempt(q,macro,cap){
 const c=q.context,limit=Math.min(cap,q.constraints.budget),start={s:c.initial,path:[]};let layer=[start],used=0,replayed=0;
 const stop=()=>used>=limit;
 for(const role of macro.roles){
  let next=[];for(const x of layer)for(const action of c.actions.filter(a=>a.role===role)){
   if(stop()||x.path.length>=c.horizon)break;
   used++;const s=R.step(c,x.s,action);if(!s)continue;
   const path=x.path.concat(action.id);
   if(R.assess(c,s).miss===0&&used+path.length<=limit){
    const valid=R.replay(c,path);used+=path.length;replayed+=path.length;
    if(valid?.goal)return {used,replayed,alternative:{id:"plan-1",path,state:valid.state,roles:R.roleSig(c,path).split(">").filter(Boolean),cost:path.length,source:[macro.id]}}
   }
   next.push({s,path});
  }
  layer=next.sort((a,b)=>R.assess(c,a.s).miss-R.assess(c,b.s).miss||R.assess(c,a.s).dist-R.assess(c,b.s).dist).slice(0,8);
  if(!layer.length||stop())break;
 }
 return {used,replayed,alternative:null};
}
function macroSet(q,memory){
 const available=new Set(q.context.actions.map(a=>a.role)),base=M.clean(memory).patterns.filter(x=>x.positive>x.negative&&x.roles.every(r=>available.has(r)));
 const all=base.map(x=>({...x,parents:[x.id]}));for(const a of base)for(const b of base)if(a.id!==b.id&&a.roles.at(-1)===b.roles[0]){
  const roles=a.roles.concat(b.roles.slice(1));if(roles.length<=6)all.push({id:R.digest(roles),roles,parents:[a.id,b.id]})
 }
 return [...new Map(all.map(x=>[x.id,x])).values()].sort((a,b)=>b.roles.length-a.roles.length||a.id.localeCompare(b.id)).slice(0,48);
}
function eligible(q,memory){
 if(q.constraints.alternatives!==1||!memory?.planningR24?.records)return [];
 const allowed=new Map(macroSet(q,memory).map(x=>[x.id,x]));
 return memory.planningR24.records.filter(x=>x.profile===profile(q)&&allowed.has(x.macro)&&Number.isInteger(x.n)&&x.n>=3&&x.fail===0&&x.baseCost>0&&x.macroCost/x.baseCost<=.85&&Array.isArray(x.receipts)&&x.receipts.length>=3&&x.receipts.every(z=>typeof z==="string"&&/^[0-9a-f]{64}$/.test(z))).map(x=>({...x,pattern:allowed.get(x.macro),ratio:x.macroCost/x.baseCost})).sort((a,b)=>a.ratio-b.ratio||b.n-a.n);
}
function plan(q,memory={}){
 q=R.validate(q);const choices=eligible(q,memory);
 if(!choices.length)return {...accountBase(q),route:"base_no_evidence",eligible:0};
 const best=choices[0],cap=Math.min(Math.floor(q.constraints.budget*.4),Math.ceil(2*best.macroCost/best.n)+4);
 if(cap<1)return {...accountBase(q),route:"base_low_budget",eligible:choices.length};
 const result=attempt(q,best.pattern,cap);
 if(result.alternative)return {version:3,id:q.id,status:"proposed",used:result.used,budget:q.constraints.budget,alternatives:[result.alternative],route:"verified_adaptive_macro",eligible:choices.length,profile:profile(q),evidence_n:best.n,method_program:[{node:"verified_macro_rebind",used:result.used-replayed(result),id:best.macro},{node:"account_replay",used:result.replayed}]};
 const left=q.constraints.budget-result.used;
 if(left<=q.context.horizon)return {version:3,id:q.id,status:"abstain_budget",used:result.used,budget:q.constraints.budget,alternatives:[],route:"macro_exhausted",eligible:choices.length};
 const base=accountBase({...q,constraints:{...q.constraints,budget:left}});
 return {...base,used:result.used+base.used,budget:q.constraints.budget,route:"macro_failed_safe_fallback",eligible:choices.length,method_program:[{node:"macro_failed",used:result.used},...(base.method_program||[])]};
}
function replayed(x){return x.replayed}
function create(memory={}){
 const legacy=M.create(memory);return {request(q){return q?.version===3&&q.goal==="plan"?plan(q,memory):legacy.request(q)},feedback:legacy.feedback,memory(){return {...legacy.memory(),planningR24:clone(memory.planningR24||{records:[]})}}}
}
module.exports={create,profile,accountBase,attempt,plan,eligible,macroSet};

},
"R23/engine/planner.js":function(module,exports,require){
"use strict";
/* CAIN R23: verified structural transfer of action-role macros; legacy R19 stays independent. */
const R=require("../../R22/engine/planner"),L=require("../../R19/engine/contract");
const clone=x=>JSON.parse(JSON.stringify(x)),check=(x,m)=>{if(!x)throw Error(m||"invalid")},word=x=>typeof x==="string"&&/^[a-z][a-z0-9_-]{0,39}$/.test(x),hex=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
function clean(memory){
 const raw=memory?.planningR23,entries=[];
 for(const x of Array.isArray(raw?.patterns)?raw.patterns.slice(-96):[]){
  if(!x||!Array.isArray(x.roles)||x.roles.length<2||x.roles.length>4||!x.roles.every(word)||!Array.isArray(x.domains)||x.domains.length>12||!x.domains.every(word)||!Array.isArray(x.receipts)||!x.receipts.length||x.receipts.length>16||!x.receipts.every(hex)||!Number.isInteger(x.positive)||x.positive<0||x.positive>10000||!Number.isInteger(x.negative)||x.negative<0||x.negative>10000)continue;
  const id=R.digest(x.roles);if(x.id!==id)continue;entries.push({id,roles:clone(x.roles),domains:[...new Set(x.domains)],receipts:[...new Set(x.receipts)],positive:x.positive,negative:x.negative})
 }
 return {version:3,patterns:[...new Map(entries.map(x=>[x.id,x])).values()],verifiedFeedback:Number.isInteger(raw?.verifiedFeedback)&&raw.verifiedFeedback>=0&&raw.verifiedFeedback<=10000?raw.verifiedFeedback:0};
}
function patternsFor(q,s){
 const roles=new Set(q.context.actions.map(a=>a.role));let base=s.patterns.filter(x=>x.positive>x.negative&&x.roles.every(r=>roles.has(r))).map(x=>({...x,parents:[x.id],score:(x.positive-x.negative)/x.roles.length+.3*x.domains.length}));
 base.sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id));
 // Join exact matching role suffix/prefix of proven primitives; resulting macro is a hypothesis, never trusted without transitions.
 const combined=[];
 for(const a of base.slice(0,10))for(const b of base.slice(0,10)){
  if(a.id===b.id||a.roles.at(-1)!==b.roles[0])continue;
  const roles=a.roles.concat(b.roles.slice(1));if(roles.length>5)continue;
  const id=R.digest(roles);combined.push({id,roles,parents:[a.id,b.id],score:(a.score+b.score)/2+.05});
 }
 return [...new Map([...base,...combined].map(x=>[x.id,x])).values()].sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id)).slice(0,6);
}
function create(memory={}){
 const legacy=L.create(memory),state=clean(memory),tickets=new Map();let serial=0;
 function request(q){
  if(q?.version!==3||q.goal!=="plan")return legacy.request(q);
  q=R.validate(q);const macros=patternsFor(q,state),core=R.plan(q),ticket="r23/"+q.id+"/"+(++serial);
  // Validation showed early macro reservation can waste work. Protect proven core search;
  // use only unused work budget to challenge/recombine its proposals. No holdout tuning.
  const remaining=q.constraints.budget-core.used;let secondary=null,out=core;
  if(core.alternatives.length&&remaining>=20){
   secondary=R.plan({...q,context:{...q.context,actions:q.context.actions.slice().reverse()},constraints:{...q.constraints,budget:remaining}},macros);
   const best=new Map();for(const a of [...core.alternatives,...secondary.alternatives]){
    const key=a.roles.join(">"),prev=best.get(key);if(!prev||a.cost<prev.cost)best.set(key,a);
   }
   const alternatives=[...best.values()].sort((a,b)=>a.cost-b.cost||a.roles.join(">").localeCompare(b.roles.join(">"))).slice(0,q.constraints.alternatives).map((a,i)=>({...a,id:"plan-"+(i+1)}));
   out={...core,alternatives,used:core.used+secondary.used,method_program:[...core.method_program,{node:"residual_budget_transfer",remaining,used:secondary.used},...secondary.method_program],diversity:{...core.diversity,role_signatures:best.size}};
  }
  if(tickets.size>=64)tickets.delete(tickets.keys().next().value);tickets.set(ticket,{q,alternatives:clone(out.alternatives)});
  return {...out,ticket,transfer:{available:macros.length,foreign_domain:macros.filter(m=>m.domains&&!m.domains.includes(q.context.domain)).length,composite_candidates:macros.filter(m=>m.parents.length>1).length,used_paths:out.alternatives.filter(a=>a.source.length).length,residual_challenge:!!secondary,residual_candidates:secondary?.alternatives?.length??0},scope:"CAIN R23 bounded planning & symbolic verified-role transfer; no neural training or global optimality"};
 }
 function memoryOut(){return {...legacy.memory(),planningR23:clone(state)}}
 function feedback(ticket,items){
  if(!ticket.startsWith("r23/")){legacy.feedback(ticket,items);return memoryOut()}
  const t=tickets.get(ticket);check(t&&Array.isArray(items)&&items.length>0&&items.length<=t.alternatives.length,"unknown/consumed ticket");
  const seen=new Set(),validated=[];
  for(const f of items){
   const a=t.alternatives.find(z=>z.id===f.id);check(a&&!seen.has(f.id)&&typeof f.ok==="boolean"&&hex(f.receipt)&&f.receipt===R.digest({request:t.q,alternative:a,verifiedState:a.state,verdict:f.ok}),"receiver receipt");seen.add(f.id);
   const verified=R.replay(t.q.context,a.path);check(verified?.goal&&JSON.stringify(verified.state)===JSON.stringify(a.state),"replay");
   validated.push([f,a]);
  }
  for(const [f,a] of validated){
   for(let n=2;n<=4;n++)for(let i=0;i+n<=a.roles.length;i++){
    const roles=a.roles.slice(i,i+n),id=R.digest(roles);let p=state.patterns.find(x=>x.id===id);
    if(!p&&!f.ok)continue; // no unapproved new pattern.
    if(!p){p={id,roles,domains:[],receipts:[],positive:0,negative:0};state.patterns.push(p)}
    if(f.ok)p.positive=Math.min(10000,p.positive+1);else p.negative=Math.min(10000,p.negative+1);
    p.domains=[...new Set([...p.domains,t.q.context.domain])].slice(-12);p.receipts=[...new Set([...p.receipts,f.receipt])].slice(-16);
   }
   state.verifiedFeedback=Math.min(10000,state.verifiedFeedback+1);
  }
  state.patterns=state.patterns.slice(-96);tickets.delete(ticket);return memoryOut();
 }
 return {request,feedback,memory:memoryOut,legacyFeedback:legacy.legacyFeedback};
}
module.exports={create,clean,patternsFor};

},
"R22/engine/planner.js":function(module,exports,require){
"use strict";
/* CAIN R22: bounded typed planning DSL. Legacy R19 requests delegate unchanged. */
const Legacy=require("../../R19/engine/contract"),crypto=require("node:crypto");
const clone=x=>JSON.parse(JSON.stringify(x)),digest=x=>crypto.createHash("sha256").update(JSON.stringify(x)).digest("hex");
const check=(ok,msg)=>{if(!ok)throw Error(msg||"invalid contract")};
const integer=(x,a,b)=>Number.isInteger(x)&&x>=a&&x<=b,word=x=>typeof x==="string"&&/^[a-z][a-z0-9_-]{0,39}$/.test(x);
const keys=(x,arr)=>x&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).sort().join("|")===arr.slice().sort().join("|");
function validate(q){
 check(keys(q,["version","goal","id","context","constraints"])&&q.version===3&&q.goal==="plan"&&word(q.id),"request");
 const c=q.context,k=q.constraints;check(keys(c,["domain","initial","limits","target","actions","horizon"])&&word(c.domain),"context");
 const n=c.initial?.length;check(integer(n,1,12)&&Array.isArray(c.initial)&&Array.isArray(c.limits)&&c.limits.length===n,"dimensions");
 for(let i=0;i<n;i++)check(integer(c.limits[i],0,64)&&integer(c.initial[i],0,c.limits[i]),"state");
 function ranges(xs){return Array.isArray(xs)&&xs.length<=n&&new Set(xs.map(x=>x?.[0])).size===xs.length&&xs.every(x=>Array.isArray(x)&&x.length===3&&integer(x[0],0,n-1)&&integer(x[1],0,c.limits[x[0]])&&integer(x[2],x[1],c.limits[x[0]]))}
 check(ranges(c.target)&&c.target.length>0&&integer(c.horizon,1,16),"target/horizon");
 check(Array.isArray(c.actions)&&c.actions.length>=1&&c.actions.length<=64,"action count");
 const seen=new Set();for(const a of c.actions){
  check(keys(a,["id","role","requires","delta","assign"])&&word(a.id)&&word(a.role)&&!seen.has(a.id)&&ranges(a.requires),"action");
  seen.add(a.id);const seenCells=new Set();
  for(const [field,lo,hi] of [["delta",-64,64],["assign",0,64]]){
   check(Array.isArray(a[field])&&a[field].length<=n,"effect");
   for(const x of a[field]){check(Array.isArray(x)&&x.length===2&&integer(x[0],0,n-1)&&integer(x[1],lo,field==="assign"?c.limits[x[0]]:hi)&&!seenCells.has(x[0]),"effect index/value");seenCells.add(x[0])}
  }
  check(seenCells.size>0,"no effects");
 }
 check(keys(k,["budget","alternatives"])&&integer(k.budget,1,100000)&&integer(k.alternatives,1,8),"constraints");
 return clone(q);
}
function satisfied(s,r){return r.every(([i,lo,hi])=>s[i]>=lo&&s[i]<=hi)}
function step(c,s,a){if(!satisfied(s,a.requires))return null;const t=s.slice();for(const [i,v] of a.delta)t[i]+=v;for(const [i,v] of a.assign)t[i]=v;return t.every((v,i)=>integer(v,0,c.limits[i]))&&t.some((v,i)=>v!==s[i])?t:null}
function assess(c,s){let miss=0,dist=0;for(const [i,lo,hi] of c.target){const d=Math.max(lo-s[i],s[i]-hi,0);if(d){miss++;dist+=d/(c.limits[i]+1)}}return {miss,dist}}
function replay(c,path){const map=new Map(c.actions.map(a=>[a.id,a]));let s=c.initial.slice();if(!Array.isArray(path)||path.length>c.horizon)return null;for(const id of path){if(!map.has(id))return null;s=step(c,s,map.get(id));if(!s)return null}return {state:s,goal:satisfied(s,c.target)}}
function rank(c,p){const a=assess(c,p.s);return [p.path.length+a.miss+a.dist,a.miss+a.dist,p.path.length]}
function roleSig(c,path){const m=new Map(c.actions.map(a=>[a.id,a.role]));return path.map(x=>m.get(x)).join(">")}
function plan(q,macros=[]){
 q=validate(q);const c=q.context,k=q.constraints;let used=0,expanded=0,attemptedMacros=0,recombined=0;
 const meter=()=>{if(used>=k.budget)return false;used++;return true};
 const start={s:c.initial,path:[],source:[]},front=[start],seen=new Map(),hits=new Map(),trace=[];
 const stateKey=s=>s.join(",");seen.set(stateKey(start.s),0);
 const distinctRoles=new Set(),rankers=["balanced","goal_first","depth_first"];
 function score(p,strategy){const [a,b,g]=rank(c,p);return strategy==="goal_first"?b*3+g*.45:strategy==="depth_first"?g+b*.25:a}
 function add(p){
  const goal=satisfied(p.s,c.target);
  if(goal){const sig=roleSig(c,p.path);const prev=hits.get(sig);if(!prev||p.path.length<prev.path.length){hits.set(sig,p);distinctRoles.add(sig)}return}
  if(p.path.length>=c.horizon)return;
  const key=stateKey(p.s),old=seen.get(key);
  if(old===undefined||p.path.length<old){seen.set(key,p.path.length);front.push(p)}
 }
 // Empty path explicitly supported; no fabricated path.
 if(satisfied(start.s,c.target))hits.set("",start);
 while(front.length&&used<k.budget&&hits.size<k.alternatives){
  // Deterministic route alternation with common open set and no fresh hidden information.
  const route=rankers[expanded%rankers.length];
  let best=0;for(let i=1;i<front.length;i++)if(score(front[i],route)<score(front[best],route))best=i;
  const p=front.splice(best,1)[0];expanded++;
  if(p.path.length>=c.horizon)continue;
  // Bounded macro rebinding; each attempted elementary transition charged identically.
  if(macros.length&&used<Math.floor(k.budget*.30)){
   for(const m of macros){
    if(used>=Math.floor(k.budget*.30)||p.path.length+m.roles.length>c.horizon)break;
    attemptedMacros++;let layer=[p];
    for(const role of m.roles){
     const next=[];for(const x of layer)for(const a of c.actions.filter(z=>z.role===role)){
      if(used>=Math.floor(k.budget*.30)||!meter())break;
      const s=step(c,x.s,a);if(s)next.push({s,path:x.path.concat(a.id),source:x.source.concat(m.id)});
     }
     layer=next.sort((a,b)=>score(a,"balanced")-score(b,"balanced")).slice(0,6);
     if(!layer.length)break;
    }
    for(const x of layer)if(x.path.length===p.path.length+m.roles.length){recombined++;add(x)}
   }
  }
  for(const a of c.actions){if(!meter())break;const s=step(c,p.s,a);if(s)add({s,path:p.path.concat(a.id),source:p.source})}
 }
 const alternatives=[...hits.values()].sort((a,b)=>a.path.length-b.path.length||roleSig(c,a.path).localeCompare(roleSig(c,b.path))).slice(0,k.alternatives).map((p,i)=>{
  const proof=replay(c,p.path);check(proof&&proof.goal,"internal replay refused");
  return {id:"plan-"+(i+1),path:p.path,state:proof.state,roles:roleSig(c,p.path).split(">").filter(Boolean),cost:p.path.length,source:[...new Set(p.source)]}
 });
 return {version:3,id:q.id,status:alternatives.length?"proposed":used>=k.budget?"abstain_budget":"abstain_no_verified_plan",used,budget:k.budget,alternatives,scope:"bounded typed state search; no global optimality, neural weights, or creative novelty certificate",method_program:[{node:"validate_typed_contract"},{node:"route_three_search_heuristics",expanded},{node:"bound_macro_rebinding",attemptedMacros,recombined},{node:"replay_all_proposals",count:alternatives.length}],diversity:{role_signatures:distinctRoles.size,unique_states:seen.size}};
}
function create(memory={}){
 const legacy=Legacy.create(memory),tickets=new Map();let serial=0;
 function request(q){if(q?.version!==3||q.goal!=="plan")return legacy.request(q);const safe=validate(q),out=plan(safe),ticket="r22/"+safe.id+"/"+(++serial);if(tickets.size>=64)tickets.delete(tickets.keys().next().value);tickets.set(ticket,{q:safe,alternatives:clone(out.alternatives)});return {...out,ticket}}
 function feedback(ticket,items){if(!ticket.startsWith("r22/"))return legacy.feedback(ticket,items);const r=tickets.get(ticket);check(r&&Array.isArray(items)&&items.length>0&&items.length<=r.alternatives.length,"ticket/items");const used=new Set();for(const f of items){const a=r.alternatives.find(z=>z.id===f.id);check(a&&!used.has(f.id)&&typeof f.ok==="boolean"&&f.receipt===digest({request:r.q,alternative:a,verifiedState:a.state,verdict:f.ok}),"receiver receipt");used.add(f.id);check(replay(r.q.context,a.path)?.goal,"replay")}tickets.delete(ticket);return legacy.memory()}
 return {request,feedback,memory:legacy.memory,legacyFeedback:legacy.legacyFeedback};
}
module.exports={create,validate,plan,replay,roleSig,digest,step,assess};

},
"R19/engine/contract.js":function(module,exports,require){
/* CAIN R19 | second-order composition of verified operator fragments. */
(function(root,make){
 if(typeof module==="object"&&module.exports)module.exports=make(require("../../R18/engine/contract"));
 else root.CainLab19=make(root.CainLab18);
})(globalThis,function(R){
"use strict";
const clone=x=>JSON.parse(JSON.stringify(x)), check=(ok,msg)=>{if(!ok)throw Error(msg||"invalid contract")};
const seq=n=>Array.from({length:n},(_,i)=>i);
function replaceVars(node,perm,inv,depth=0){
 check(depth<=32,"AST too deep");
 if(node.op==="const")return {op:"const",v:node.v};
 if(node.op==="var"){
  const v={op:"var",i:perm[node.i]};
  return ((inv>>node.i)&1)?{op:"nand",a:v,b:clone(v)}:v
 }
 return {op:"nand",a:replaceVars(node.a,perm,inv,depth+1),b:replaceVars(node.b,perm,inv,depth+1)}
}
function compose(c,k,accepted,strategy="rebind_join"){
 check(["reuse_join","rebind_join","reuse_only","rebind_only","exact"].includes(strategy),"strategy DSL");
 const n=R.checkN(c.n),obs=R.examples(n,c.examples),meter=R.budgetMeter(k.budget),maxNodes=k.maxNodes??31;
 check(Number.isInteger(maxNodes)&&maxNodes>=1&&maxNodes<=31,"node bound");
 if(obs.conflict)return {status:"contradiction",used:0,alternatives:[],reason:"incompatible observations"};
 const completeTable=obs.map.size===(1<<n),full=R.MASK(n),fragments=new Map(),hits=[],sources=[];
 if(strategy==="exact"){const b=R.synth(c,k);return {...b,method:"exact_strategy",strategy,method_program:[{node:"fallback_semantic_search",used:b.used,status:b.status}],fallback_used:true,distinct_verified_parent_receipts:0};}
 // Inputs and constants are primitives, accepted fragments are distinct provenance records.
 function add(ast,parent){
  const size=R.astSize(ast);if(size>maxNodes)return false;
  const mask=R.astMask(ast,n),prior=fragments.get(mask);
  if(!prior||size<prior.size)fragments.set(mask,{mask,ast,size,parents:parent});
  return true
 }
 function admitted(x){if(!meter.charge(obs.map.size))return false;if(R.fits(x.mask,obs.map)){hits.push(x);return true}return false}
 R.variables(n).forEach((mask,i)=>add({op:"var",i},["primitive"]));add({op:"const",v:0},["primitive"]);add({op:"const",v:1},["primitive"]);
 const memory=R.cleanMemory({version:2,accepted:accepted||[]}).accepted.filter(x=>x.n===n);
 // Synthesize new search METHOD structures from verified fragments: rebinding, a compositional join and fallback.
 const trace=[{node:"atoms",count:fragments.size},{node:"memory_candidates",count:memory.length}];
 const quota=Math.floor(k.budget*.55);let stopped=false;
 outer:for(const x of memory)for(const perm of (strategy.startsWith("reuse")?[seq(n)]:R.permutations(n)))for(let inv=0;inv<(strategy.startsWith("reuse")?1:1<<n);inv++){
   if(meter.used>=quota||!meter.charge()){stopped=true;break outer}
   const ast=replaceVars(x.ast,perm,inv);if(add(ast,[x.receipt]))sources.push(x.receipt)
 }
 trace.push({node:strategy.startsWith("reuse")?"reuse_verified_fragments":"rebind_verified_fragments",semantic_fragments:fragments.size,used:meter.used,limited:stopped});
 for(const x of fragments.values())admitted(x);
 // Pairs are determined from actual verified source programs, not target labels or pre-authored target forms.
 // Prioritize smaller AST then nonprimitive provenance, but do not assert global minimality.
 const pool=[...fragments.values()].sort((a,b)=>a.size-b.size||a.mask-b.mask);let composed=0;
 if(strategy.endsWith("_join")&&!(completeTable&&hits.length)){
  outer:for(let i=0;i<pool.length;i++)for(let j=i;j<pool.length;j++){
   if(meter.used>=quota||!meter.charge()){stopped=true;break outer}
   const a=pool[i],b=pool[j],size=a.size+b.size+1;
   if(size>maxNodes)continue;
   const mask=(~(a.mask&b.mask))&full;
   const x={mask,size,ast:{op:"nand",a:a.ast,b:b.ast},parents:[...new Set([...a.parents,...b.parents])]};
   composed++;
   if(admitted(x)&&completeTable)break outer
  }
 }
 trace.push({node:"join_nand",attempted_structures:composed,used:meter.used,limited:stopped});
 if(completeTable&&hits.length){
  const out=R.resultFor(n,obs.map,hits,meter,{method:"rebind_join_exact",complete:true,n,proof_scope:"all rows labeled; full table exact, global AST minimality not established"});
  out.method_program=trace;out.strategy=strategy;out.fallback_used=false;out.distinct_verified_parent_receipts=new Set(sources).size;return out
 }
 // For sparse or unresolved tasks, fall back to full bounded synthesis and retain ambiguity.
 const left=meter.limit-meter.used;
 if(left<1){return {...R.resultFor(n,obs.map,hits,meter,{method:"rebind_join_partial",complete:false,n}),status:hits.length>1?"ambiguous":"abstain_budget",method_program:trace,strategy,fallback_used:false}}
 const base=R.synth(c,{...k,budget:left});meter.charge(base.used);
 trace.push({node:"fallback_semantic_search",used:base.used,status:base.status});
 // Return the broad search verdict, not a selectively optimistic memory candidate.
 return {...base,method:"rebind_join_fallback",used:meter.used,budget_remaining:meter.limit-meter.used,method_program:trace,strategy,fallback_used:true,distinct_verified_parent_receipts:new Set(sources).size,fragment_hypotheses:hits.length}
}
// Evidence-conditioned route. Sparse observations cannot establish a unique unrestricted Boolean rule.
function cachedSemantic(c,k,cache){
 const n=R.checkN(c.n),obs=R.examples(n,c.examples),meter=R.budgetMeter(k.budget),maxNodes=k.maxNodes??31;
 check(Number.isInteger(maxNodes)&&maxNodes>=1&&maxNodes<=31,"node bound");
 if(obs.conflict)return {status:"contradiction",method:"evidence_cached_semantic",strategy:"cached_semantic",used:0,alternatives:[],reason:"conflicting observations"};
 const key=n+"/"+maxNodes;let lib=cache.get(key),hit=!!lib,build=0;
 if(!lib){
  // Reserve upper bound for filter and consensus over the complete finite semantic space.
  const reserve=(R.MASK(n)+1)*(1<<n)*2;
  if(meter.limit<=reserve)return {...R.synth(c,k),strategy:"budget_limited_exact",method_program:[{node:"budget_guard",cache:"not_built"}]};
  const sub=R.budgetMeter(meter.limit-reserve);lib=R.library(n,maxNodes,sub);build=sub.used;meter.charge(build);
  if(lib.complete)cache.set(key,lib);
 }
 let classified=true;const candidates=[];
 for(const x of lib.best.values()){
  if(!meter.charge(obs.map.size)){classified=false;break}
  if(R.fits(x.mask,obs.map))candidates.push(x);
 }
 const out=R.resultFor(n,obs.map,candidates,meter,{method:"evidence_cached_semantic",strategy:"cached_semantic",complete:lib.complete&&classified,n,cache_hit:hit,cache_build_work:build,semantic_programs:lib.best.size});
 return {...out,method_program:[{node:hit?"reuse_semantic_catalogue":"build_semantic_catalogue",work:build},{node:"filter_and_active_query",work:meter.used-build}],fallback_used:false,scope:"ephemeral cache of human-defined grammar, not trained weights"};
}
function clean(memory){
 const base=R.cleanMemory(memory),plans=[];
 for(const x of Array.isArray(memory?.metaPlans)?memory.metaPlans.slice(-64):[]){
  if(x&&typeof x.name==="string"&&/^[a-z_]{1,60}$/.test(x.name)&&Number.isInteger(x.n)&&x.n>=1&&x.n<=3&&typeof x.receipt==="string"&&/^[0-9a-f]{64}$/.test(x.receipt)&&typeof x.ok==="boolean"&&Number.isInteger(x.used)&&x.used>=0&&x.used<=100000)plans.push({name:x.name,n:x.n,receipt:x.receipt,ok:x.ok,used:x.used,strategy:["reuse_join","rebind_join","reuse_only","rebind_only","exact","cached_semantic","analogical_prior","budget_limited_exact"].includes(x.strategy)?x.strategy:"rebind_join"});
 }
 return {...base,metaPlans:plans}
}
// Generate method-program choices as categorical structural alternatives, not tuned numerical weights.
function strategyChoices(n,hasMemory,history){
 const ids=hasMemory?["rebind_join","reuse_join","rebind_only","reuse_only","exact"]:["exact"];
 const choices=ids.map(id=>{const h=history.filter(x=>x.n===n&&x.strategy===id),loss=h.length?h.reduce((v,x)=>v+x.used+(x.ok?0:100000),0)/h.length:null;return {id,attempts:h.length,mean_loss:loss,program:id==="exact"?["semantic_search"]:[id.startsWith("reuse")?"reuse_fragments":"rebind_fragments",...(id.endsWith("_join")?["nand_join"]:[]),"exact_fallback"]}});
 choices.sort((a,b)=>a.attempts===0&&b.attempts>0?-1:b.attempts===0&&a.attempts>0?1:(a.mean_loss??0)-(b.mean_loss??0));return choices;
}
function create(memory={}){
 const state=clean(memory),base=R.create(memory),local=new Map(),delegated=new Map(),cache=new Map();let next=0;
 function request(q){
  check(q&&typeof q.id==="string"&&q.id.length>0&&q.id.length<=80,"request");
  if(q.version!==2||q.goal!=="metacriar")return base.request(q);
  check(q.context&&q.constraints,"context");
  const prior=R.cleanMemory(base.memory()).accepted.concat(state.accepted),unique=[...new Map(prior.map(x=>[x.n+":"+x.mask,x])).values()];
  const n=R.checkN(q.context.n),seen=R.examples(n,q.context.examples);
  const choices=strategyChoices(n,unique.some(x=>x.n===n),state.metaPlans);
  // Prior route uses precisely the same data as direct analogy. No claim of advantage by unequal information.
  if(q.context.sourceTruth!==undefined){
   const out=base.request({...q,goal:"analogia"});
   if(delegated.size>=64)delegated.delete(delegated.keys().next().value);
   delegated.set(out.ticket,{n,used:out.used,method:"evidence_analogical_prior"});
   return {...out,selected_strategy:"analogical_prior",method_program:[{node:"validate_structural_prior"},{node:"relation_role_mapping"},{node:"active_query_or_abstain"}],generated_strategy_candidates:[{id:"analogical_prior",program:["relation_role_isomorphism","active_query"]}],evidence_route:"source_structural_prior"};
  }
  const sparse=seen.map.size<(1<<n),out=sparse?cachedSemantic(q.context,q.constraints,cache):compose(q.context,q.constraints,unique,choices[0].id),ticket="r19/"+q.id+"/"+(++next);
  if(local.size>=64)local.delete(local.keys().next().value);
  local.set(ticket,{n:q.context.n,method:out.method,strategy:out.strategy||choices[0].id,used:out.used,alternatives:clone(out.alternatives||[])});
  return {version:2,id:q.id,ticket,...out,generated_strategy_candidates:sparse?[{id:"cached_semantic",program:["build_or_reuse_semantics","active_query_or_abstain"]},...choices]:choices,evidence_route:sparse?"sparse_target_only":"complete_target"}
 }
 function feedback(ticket,items){
  check(typeof ticket==="string","ticket");if(!ticket.startsWith("r19/")){base.feedback(ticket,items);const d=delegated.get(ticket);if(d){for(const i of items)state.metaPlans.push({name:d.method,n:d.n,receipt:i.receipt,ok:i.ok,used:d.used,strategy:"analogical_prior"});state.metaPlans=state.metaPlans.slice(-64);delegated.delete(ticket)}return memoryOut();}
  const r=local.get(ticket);check(r,"unknown or consumed ticket");
  check(Array.isArray(items)&&items.length>0&&items.length<=r.alternatives.length,"feedback");
  const available=new Map(r.alternatives.map(x=>[x.id,x])),seen=new Set();
  for(const i of items)check(i&&available.has(i.id)&&!seen.has(i.id)&&(seen.add(i.id),true)&&typeof i.ok==="boolean"&&typeof i.receipt==="string"&&/^[0-9a-f]{64}$/.test(i.receipt),"receiver evidence required");
  for(const i of items)if(i.ok)R.verifyFiniteReceipt(i,available.get(i.id),r.n);
  for(const i of items){
   const a=available.get(i.id);
   state.metaPlans.push({name:r.method,n:r.n,receipt:i.receipt,ok:i.ok,used:r.used,strategy:r.strategy});
   if(i.ok&&a.ast&&R.astMask(a.ast,r.n)===a.mask&&R.astSize(a.ast)<=31){
    state.accepted=state.accepted.filter(x=>x.n!==r.n||x.mask!==a.mask);state.accepted.push({n:r.n,mask:a.mask,ast:clone(a.ast),receipt:i.receipt,proof:clone(i.proof)})
   }
  }
  state.metaPlans=state.metaPlans.slice(-64);state.accepted=state.accepted.slice(-64);local.delete(ticket);return memoryOut()
 }
 function memoryOut(){
  const b=base.memory(),all=[...new Map([...b.accepted,...state.accepted].map(x=>[x.n+":"+x.mask,x])).values()].slice(-64);
  return {...b,accepted:clone(all),metaPlans:clone(state.metaPlans)}
 }
 return {request,feedback,memory:memoryOut,legacyFeedback:base.legacyFeedback}
}
return {create,compose,replaceVars,strategyChoices,cachedSemantic};
});

},
"R18/engine/contract.js":function(module,exports,require){
/* CAIN R18 | bounded typed research synthesis. No eval, network, arbitrary code, or music. */
(function(root,make){
 if(typeof module==="object"&&module.exports)module.exports=make(require("../../R17/engine/contract"));
 else root.CainLab18=make(root.CainLab17);
})(globalThis,function(Old){
"use strict";
const clone=x=>JSON.parse(JSON.stringify(x)), seq=n=>Array.from({length:n},(_,i)=>i);
const reject=(ok,msg)=>{if(!ok)throw Error(msg||"invalid contract")};
const bit=(m,i)=>(m>>i)&1;
const MASK=n=>(1<<(1<<n))-1;
function checkN(n){reject(Number.isInteger(n)&&n>=1&&n<=3,"one to three Boolean inputs");return n}
function variables(n){const rows=1<<n;return seq(n).map(i=>seq(rows).reduce((m,x)=>m|(((x>>i)&1)<<x),0))}
function astMask(ast,n,depth=0,counter={n:0}){
 reject(ast&&typeof ast==="object"&&depth<=32&&++counter.n<=127,"invalid or oversized AST");
 const full=MASK(n);
 if(ast.op==="var"){reject(Number.isInteger(ast.i)&&ast.i>=0&&ast.i<n,"var");return variables(n)[ast.i]}
 if(ast.op==="const"){reject(ast.v===0||ast.v===1,"const");return ast.v?full:0}
 if(ast.op==="nand")return (~(astMask(ast.a,n,depth+1,counter)&astMask(ast.b,n,depth+1,counter)))&full;
 throw Error("unsupported AST opcode");
}
function astSize(ast,depth=0){reject(ast&&depth<=32,"AST depth");return ast.op==="nand"?1+astSize(ast.a,depth+1)+astSize(ast.b,depth+1):1}
function examples(n,items){
 reject(Array.isArray(items)&&items.length>0&&items.length<=32,"observations required");
 const m=new Map();
 for(const x of items){
  reject(x&&Number.isInteger(x.row)&&x.row>=0&&x.row<(1<<n)&&(x.value===0||x.value===1),"invalid observation");
  if(m.has(x.row)&&m.get(x.row)!==x.value)return {conflict:true,map:m};
  m.set(x.row,x.value);
 }
 return {conflict:false,map:m}
}
function fits(mask,map){for(const [row,v] of map)if(bit(mask,row)!==v)return false;return true}
function budgetMeter(limit){
 reject(Number.isInteger(limit)&&limit>=1&&limit<=100000,"budget 1..100000");
 return {limit,used:0,charge(n=1){if(this.used+n>this.limit)return false;this.used+=n;return true}};
}
function library(n,maxNodes,meter,extra=[]){
 checkN(n);reject(Number.isInteger(maxNodes)&&maxNodes>=1&&maxNodes<=31,"maxNodes 1..31");
 const best=new Map(),buckets=Array.from({length:maxNodes+1},()=>[]),full=MASK(n);
 function add(mask,ast,size,parents=[]){
  if(best.has(mask)||size>maxNodes)return false;
  const q={mask,ast,size,parents};best.set(mask,q);buckets[size].push(q);return true;
 }
 // Starting atoms are actual primitives, not pre-authored named target formulae.
 add(0,{op:"const",v:0},1);add(full,{op:"const",v:1},1);
 variables(n).forEach((m,i)=>add(m,{op:"var",i},1));
 // Optional imported primitives not used by R18; R19 composes verified fragments separately.
 let bounded=false;
 outer:for(let cost=3;cost<=maxNodes;cost+=2){
  for(let a=1;a<=cost-2;a+=2){
   const b=cost-a-1;if(a>b)continue;
   for(let i=0;i<buckets[a].length;i++)for(let j=0;j<buckets[b].length;j++){
    if(a===b&&j<i)continue;
    if(!meter.charge()){bounded=true;break outer}
    const x=buckets[a][i],y=buckets[b][j];
    add((~(x.mask&y.mask))&full,{op:"nand",a:x.ast,b:y.ast},cost);
   }
  }
  if(best.size===full+1)break;
 }
 return {best,complete:!bounded,saturated:best.size===full+1,searchNodes:maxNodes,used:meter.used}
}
function resultFor(n,map,candidates,meter,detail={}){
 const unique=[...new Map(candidates.map(x=>[x.mask,x])).values()].sort((a,b)=>(a.size||0)-(b.size||0)||a.mask-b.mask);
 const unknown=seq(1<<n).filter(i=>!map.has(i));let question=null,score=-1,consensus=[];
 for(const row of unknown){
  if(!unique.length)break;
  if(!meter.charge(unique.length)){detail.consensus_incomplete=true;break;}
  const k=unique.reduce((s,x)=>s+bit(x.mask,row),0);
  if(k===0||k===unique.length){consensus.push({row,value:k?1:0});continue}
  const split=Math.min(k,unique.length-k);
  if(split>score){score=split;question={row,zero:unique.length-k,one:k}}
 }
 return {status:unique.length===0?(detail.complete?"unsupported":"abstain_budget"):unique.length===1?(detail.complete||map.size===(1<<n)?"proposed":"abstain_budget"):"ambiguous",hypotheses:unique.length,question,consensus,used:meter.used,budget_remaining:meter.limit-meter.used,
  limit:"agreement only within explored bounded hypothesis space; receptor must validate unseen examples",...detail,
  alternatives:unique.slice(0,8).map((x,i)=>({id:"h-"+x.mask+"-"+i,mask:x.mask,...(x.ast?{ast:x.ast}:{}),...(x.map?{role_map:x.map,invert:x.inv}:{}),...(x.parents?{parents:x.parents}:{}),size:x.size||null}))}
}
function synth(c,k){
 const n=checkN(c.n),observed=examples(n,c.examples),meter=budgetMeter(k.budget),maxNodes=k.maxNodes??15;
 if(observed.conflict)return {status:"contradiction",alternatives:[],used:0,reason:"same input with incompatible labels"};
 const lib=library(n,maxNodes,meter);
 const candidates=[];let classified=true;
 for(const x of lib.best.values()){if(!meter.charge(observed.map.size)){classified=false;break;}if(fits(x.mask,observed.map))candidates.push(x);}
 return resultFor(n,observed.map,candidates,meter,{method:"semantic_cost_enumeration",complete:lib.complete&&classified,saturated:lib.saturated,semantic_programs:lib.best.size,n,maxNodes})
}
function permutations(n){
 const out=[];function rec(a){if(a.length===n){out.push(a);return}for(let i=0;i<n;i++)if(!a.includes(i))rec([...a,i])}rec([]);return out
}
function mapTruth(source,n,perm,inv){
 let mask=0;
 for(let target=0;target<(1<<n);target++){
  let row=0;for(let i=0;i<n;i++)row|=(((target>>perm[i])&1)^((inv>>i)&1))<<i;
  mask|=bit(source,row)<<target;
 }return mask
}
function analog(c,k,prior=[]){
 const n=checkN(c.n),m=budgetMeter(k.budget),full=MASK(n),obs=examples(n,c.examples);
 reject(Number.isInteger(c.sourceTruth)&&c.sourceTruth>=0&&c.sourceTruth<=full,"source truth table");
 reject(Array.isArray(c.sourceRoles)&&Array.isArray(c.targetRoles)&&c.sourceRoles.length===n&&c.targetRoles.length===n&&new Set(c.sourceRoles).size===n&&new Set(c.targetRoles).size===n&&[...c.sourceRoles,...c.targetRoles].every(x=>typeof x==="string"&&x.length<=40),"typed role labels");
 if(obs.conflict)return {status:"contradiction",alternatives:[],used:0,reason:"conflicting target examples"};
 let done=true;const found=[];
 if(obs.map.size===(1<<n)){
  for(const x of prior.filter(x=>x.n===n&&x.sourceTruth===c.sourceTruth)){
   if(!m.charge((1<<n)+obs.map.size))break;
   const mask=mapTruth(c.sourceTruth,n,x.role_map,x.invert);
   if(fits(mask,obs.map))return resultFor(n,obs.map,[{mask,map:x.role_map,inv:x.invert,size:1,parents:[x.receipt]}],m,{method:"verified_relation_reuse",complete:true,n,scope:"complete target truth checked; historical mapping reused"})
  }
 }
 outer:for(const perm of permutations(n))for(let inv=0;inv<(1<<n);inv++){
  if(!m.charge(1<<n)){done=false;break outer}
  const x=mapTruth(c.sourceTruth,n,perm,inv);
  if(!m.charge(obs.map.size)){done=false;break outer;}
  if(fits(x,obs.map))found.push({mask:x,map:perm,inv,size:1});
 }
 return resultFor(n,obs.map,found,m,{method:"relation_role_isomorphism",complete:done,sourceTruth:c.sourceTruth,n,relation_mappings:found.length})
}
// Original single sound effect: chirp with two RMS plateaus. No melody, song, sample, or protected material.
function effect(c,k){
 const b=budgetMeter(k.budget),rate=16000;
 reject(Number.isInteger(c.duration_ms)&&c.duration_ms>=80&&c.duration_ms<=600,"duration 80..600ms");
 const num=(v,lo,hi)=>Number.isFinite(v)&&v>=lo&&v<=hi;
 reject(num(c.start_hz,120,1800)&&num(c.end_hz,120,1800)&&num(c.early_rms,.015,.3)&&num(c.late_rms,.015,.3),"descriptor out of supported range");
 const N=Math.round(c.duration_ms*rate/1000),f0=1.5*c.start_hz-.5*c.end_hz,f1=1.5*c.end_hz-.5*c.start_hz;
 if(f0<60||f1<60||Math.max(f0,f1)>=4000)return {status:"unsupported",used:0,alternatives:[],reason:"requested sweep outside safe oscillator range"};
 if(!b.charge(N))return {status:"abstain_budget",used:0,alternatives:[],reason:"budget insufficient for complete effect"};
 const a=Math.SQRT2*c.early_rms,z=Math.SQRT2*c.late_rms,pcm=[];
 for(let i=0;i<N;i++){
  const t=(i+.5)/N,seconds=i/rate;
  let env=t<.1?a*t/.1:t<=.4?a:t<.6?a+(z-a)*(t-.4)/.2:t<=.9?z:z*(1-t)/.1;
  const phase=2*Math.PI*(f0*seconds+(f1-f0)*seconds*seconds/(2*(N/rate)));
  pcm.push(Math.round(32767*env*Math.sin(phase)));
 }
 return {status:"proposed",method:"descriptor_to_envelope_chirp",used:b.used,budget_remaining:b.limit-b.used,
  scope:"single original procedural sound effect; perceptual emotion/aesthetic quality not inferred",
  alternatives:[{id:"effect-0",sample_rate:rate,pcm,operator:{type:"chirp_envelope",f0,f1,early_amplitude:a,late_amplitude:z,duration_ms:c.duration_ms}}]}
}
function verifyFiniteReceipt(item,alt,n){
 checkN(n);reject(item.proof&&item.proof.domain==="finite_boolean"&&Array.isArray(item.proof.rows)&&item.proof.rows.length===(1<<n),"complete external Boolean proof required");
 const x=examples(n,item.proof.rows);reject(!x.conflict&&x.map.size===(1<<n)&&fits(alt.mask,x.map),"external proof does not match candidate");
 if(alt.ast)reject(astMask(alt.ast,n)===alt.mask,"AST proof mismatch");
 return true
}
function verifyEffectReceipt(item,alt,context){
 const p=item.proof;reject(p&&p.domain==="effect_descriptors"&&p.samples===alt.pcm.length,"external effect proof required");
 for(const [field,target,tol] of [["start_hz",context.start_hz,Math.max(15,context.start_hz*.08)],["end_hz",context.end_hz,Math.max(15,context.end_hz*.08)],["early_rms",context.early_rms,Math.max(.008,.1*context.early_rms)],["late_rms",context.late_rms,Math.max(.008,.1*context.late_rms)]])
  reject(Number.isFinite(p[field])&&Math.abs(p[field]-target)<=tol,"external effect metric outside tolerance");
 return true
}
function cleanMemory(memory){
 const out={version:2,accepted:[],relations:[],effectProfiles:[],stats:Object.create(null)};
 if(!memory||memory.version!==2)return out;
 for(const x of Array.isArray(memory.accepted)?memory.accepted.slice(-64):[]){
  try{const n=checkN(x.n);reject(typeof x.receipt==="string"&&/^[0-9a-f]{64}$/.test(x.receipt)&&Number.isInteger(x.mask)&&astMask(x.ast,n)===x.mask&&astSize(x.ast)<=31);verifyFiniteReceipt({proof:x.proof},x,n);out.accepted.push(clone({n,mask:x.mask,ast:x.ast,receipt:x.receipt,proof:x.proof}))}catch{}
 }
 for(const x of Array.isArray(memory.relations)?memory.relations.slice(-32):[]){
  try{const n=checkN(x.n);reject(typeof x.receipt==="string"&&/^[0-9a-f]{64}$/.test(x.receipt)&&Number.isInteger(x.sourceTruth)&&x.sourceTruth>=0&&x.sourceTruth<=MASK(n)&&Array.isArray(x.role_map)&&x.role_map.length===n&&new Set(x.role_map).size===n&&x.role_map.every(v=>Number.isInteger(v)&&v>=0&&v<n)&&Number.isInteger(x.invert)&&x.invert>=0&&x.invert<(1<<n)&&mapTruth(x.sourceTruth,n,x.role_map,x.invert)===x.mask);verifyFiniteReceipt({proof:x.proof},x,n);out.relations.push(clone({n,sourceTruth:x.sourceTruth,role_map:x.role_map,invert:x.invert,mask:x.mask,receipt:x.receipt,proof:x.proof}))}catch{}
 }
 for(const x of Array.isArray(memory.effectProfiles)?memory.effectProfiles.slice(-32):[]){
  if(x&&typeof x.receipt==="string"&&/^[0-9a-f]{64}$/.test(x.receipt)&&Number.isInteger(x.duration_ms)&&x.duration_ms>=80&&x.duration_ms<=600&&["start_hz","end_hz","early_rms","late_rms"].every(k=>Number.isFinite(x[k]))){try{verifyEffectReceipt({proof:x.proof},{pcm:{length:Math.round(x.duration_ms*16000/1000)}},x);out.effectProfiles.push(clone({receipt:x.receipt,duration_ms:x.duration_ms,start_hz:x.start_hz,end_hz:x.end_hz,early_rms:x.early_rms,late_rms:x.late_rms,proof:x.proof}))}catch{}}
 }
 for(const [k,v] of Object.entries(memory.stats||{})){
  if(/^[a-z_]{1,50}$/.test(k)&&!["__proto__","constructor","prototype"].includes(k)&&v&&Number.isSafeInteger(v.n)&&v.n>=0&&v.n<1e6&&Number.isSafeInteger(v.ok)&&v.ok>=0&&v.ok<=v.n&&Number.isFinite(v.used)&&v.used>=0)out.stats[k]={n:v.n,ok:v.ok,used:v.used}
 }return out
}
function create(memory={}){
 const state=cleanMemory(memory),legacy=Old?.create(memory.version===2?(memory.legacy||{}):memory),pending=new Map();let serial=0;
 function register(q,r){
  const ticket="r18/"+q.id+"/"+(++serial);
  if(pending.size>=64)pending.delete(pending.keys().next().value);
  pending.set(ticket,{goal:q.goal,method:r.method||"no_proposal",n:q.context.n,context:clone(q.context),used:r.used,alternatives:clone(r.alternatives||[]),status:r.status});
  return {version:2,id:q.id,ticket,...r}
 }
 function request(q){
  reject(q&&typeof q.id==="string"&&q.id.length>0&&q.id.length<=80&&q.context&&q.constraints,"request");
  if(q.version===1&&legacy){const r=legacy.request(q);return r.ticket?{...r,ticket:"r17/"+r.ticket}:r;}
  reject(q.version===2,"version 2 required");
  if(q.goal==="operador")return register(q,synth(q.context,q.constraints));
  if(q.goal==="analogia")return register(q,analog(q.context,q.constraints,state.relations));
  if(q.goal==="expressivo")return register(q,effect(q.context,q.constraints));
  return register(q,{status:"unsupported",used:0,alternatives:[],reason:"unregistered objective; no arbitrary objective promise"});
 }
 function feedback(ticket,items){
  reject(typeof ticket==="string","ticket");if(ticket.startsWith("r17/")&&legacy)return legacy.feedback(ticket.slice(4),items);
  const r=pending.get(ticket);reject(r,"unknown or expired ticket");
  reject(Array.isArray(items)&&items.length>0&&items.length<=r.alternatives.length,"feedback");
  const allowed=new Map(r.alternatives.map(x=>[x.id,x])),seen=new Set();
  for(const item of items)reject(item&&allowed.has(item.id)&&!seen.has(item.id)&&(seen.add(item.id),true)&&typeof item.ok==="boolean"&&typeof item.receipt==="string"&&/^[0-9a-f]{64}$/.test(item.receipt),"external receipt required");
  for(const item of items)if(item.ok){
   const a=allowed.get(item.id);
   if(a.ast||a.role_map)verifyFiniteReceipt(item,a,r.n);
   if(a.pcm)verifyEffectReceipt(item,a,r.context);
  }
  for(const item of items){
   const a=allowed.get(item.id),key=r.method,st=state.stats[key]??={n:0,ok:0,used:0};st.n++;st.ok+=+item.ok;st.used+=r.used;
   if(item.ok&&a.ast&&Number.isInteger(r.n)&&astMask(a.ast,r.n)===a.mask){
    state.accepted=state.accepted.filter(x=>x.n!==r.n||x.mask!==a.mask);
    state.accepted.push({n:r.n,mask:a.mask,ast:clone(a.ast),receipt:item.receipt,proof:clone(item.proof)});state.accepted=state.accepted.slice(-64)
   }
   if(item.ok&&a.role_map){state.relations.push({n:r.n,sourceTruth:r.context.sourceTruth,role_map:clone(a.role_map),invert:a.invert,mask:a.mask,receipt:item.receipt,proof:clone(item.proof)});state.relations=state.relations.slice(-32)}
   if(item.ok&&a.pcm){state.effectProfiles.push({receipt:item.receipt,duration_ms:r.context.duration_ms,start_hz:r.context.start_hz,end_hz:r.context.end_hz,early_rms:r.context.early_rms,late_rms:r.context.late_rms,proof:clone(item.proof)});state.effectProfiles=state.effectProfiles.slice(-32)}
  }
  pending.delete(ticket);return clone(state)
 }
 return {request,feedback,legacyFeedback:(ticket,items)=>legacy.feedback(ticket.startsWith("r17/")?ticket.slice(4):ticket,items),memory:()=>({...clone(state),legacy:legacy?.memory()||{}})}
}
return {create,synth,analog,effect,verifyFiniteReceipt,verifyEffectReceipt,examples,mapTruth,astMask,astSize,library,budgetMeter,resultFor,cleanMemory,variables,MASK,permutations,checkN,fits};
});

},
"R17/engine/contract.js":function(module,exports,require){
// CAIN 17 | Contrato de experimentação local. Infraestrutura Codex.
(function(root,make){if(typeof module==='object'&&module.exports)module.exports=make(require('./goal'),require('./translate'));else root.CainLab17=make(root.Cain15,root.Cain17)})(globalThis,function(G,T){
'use strict';
const arr=(n,f)=>Array.from({length:n},(_,i)=>f(i)),copy=x=>JSON.parse(JSON.stringify(x));
function assert(ok,msg='Pedido inválido'){if(!ok)throw Error(msg)}
function rng(seed){return n=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return Math.floor(n*seed/4294967296)}}
function tool(grid){
 const r=T.solve(grid);assert(r.valid>0,'Nenhuma representação compatível');
 if(r.valid!==1||new Set(r.first.group).size!==1)return {scope:'consenso local',grid:r.output,candidates:r.tried,valid:r.valid};
 const {a,b,p,left,right}=r.first;
 return {a,b,p,left,right,rule:[r.first.u,r.first.v],candidates:r.tried,links:r.first.tree}
}
function partition(t,jobs){
 const axes=t.grid?null:T.axes(t.p),out=[[],[]];
 for(const [id,x,y] of jobs){
 assert(Number.isSafeInteger(x)&&Number.isSafeInteger(y)&&Math.max(Math.abs(x),Math.abs(y))<10000);
 if(t.grid){
 const v=t.grid[y]?.[x];assert(v==='1'||v==='0','Falta evidência para esta tarefa');out[+v].push(id);continue
 }
 const index=k=>(axes[k][1](x,y)%t.p+t.p)%t.p;
 out[t.left[index(t.a)]^t.right[index(t.b)]].push(id)
 }return out
}
function experiment(input){
 const r=T.solve(input),i=r.question;
 if(i===undefined)return {valid:r.valid,question:null};
 const y=Math.floor(i/r.w),x=i%r.w;
 const hypotheses=[0,1].map(color=>{
 const rows=T.parse(input);rows[y]=rows[y].slice(0,x)+color+rows[y].slice(x+1);
 const s=T.solve(rows.join('\n'));return {color,valid:s.valid,pending:s.unresolved,first:s.first}
 });
 return {valid:r.valid,question:{x,y},hypotheses}
}
function recipe(seed){
 const pool=[],rand=rng(seed);
 for(let a=1;a<8;a++)for(let b=1;b<8;b++)for(let c=1;c<8;c++){
 const t=a^b^c;
 if(!t||[a,b,c,a^b,a^c,b^c].includes(t))continue;
 if([a,b,c].every(x=>(x&(x-1))===0))continue;
 pool.push({effects:[a,b,c],target:t})
 }
 return {...pool[rand(pool.length)],choices:pool.length}
}
function operator(b){
 checkBoard(b);
 const rows=arr(8,i=>null),queue=[0];rows[0]=[];
 for(const state of queue)for(let j=0;j<3;j++){
 const next=state^b.effects[j];
 if(!rows[next]){rows[next]=rows[state].concat(j);queue.push(next)}
 }
 let tested=0;
 for(let s=0;s<8;s++)for(let t=0;t<8;t++){
 const path=rows[s^t];
 if(path){assert(path.reduce((m,j)=>m^b.effects[j],s)===t);tested++}
 }
 return {rows,tested,source:'function converter(atual,alvo){return '+JSON.stringify(rows)+'[atual^alvo]}'}
}
function setup(seed){
 const random=rng(seed+149),n=7,v=recipe(seed),layout=arr(n*n,i=>i);
 for(let i=48;i>0;i--){let j=random(i+1);[layout[i],layout[j]]=[layout[j],layout[i]]}
 const inside=layout.filter(i=>i>0&&i<48),pads=inside.slice(0,3);
 const walls=inside.slice(3).filter(i=>i%7===3&&i>7&&i<42&&!pads.some(k=>k===i-1||k===i+1));
 return {n,pads,walls,effects:v.effects,target:v.target,choices:v.choices,exit:48,start:0}
}
function checkBoard(b){
 assert(b&&Number.isInteger(b.n)&&b.n>=3&&b.n<=12);
 const n=b.n*b.n;
 assert(Array.isArray(b.pads)&&b.pads.length===3&&Array.isArray(b.walls)&&b.walls.length<=n);
 const cells=[b.start,b.exit,...b.pads,...b.walls];
 assert(cells.every(i=>Number.isInteger(i)&&i>=0&&i<n)&&new Set(cells).size===cells.length);
 assert(Array.isArray(b.effects)&&b.effects.length===3&&[...b.effects,b.target].every(i=>Number.isInteger(i)&&i>0&&i<=7))
}
function transitions(b,s){
 const n=b.n,i=s>>3,m=s&7;
 return [i-1,i+1,i-n,i+n].filter(j=>j>=0&&j<n*n&&Math.abs(j%n-i%n)+Math.abs(Math.floor(j/n)-Math.floor(i/n))===1&&!b.walls.includes(j)).map(j=>8*j+(m^(b.effects[b.pads.indexOf(j)]||0)))
}
// The generated function uses only its board and its bounded parameters.
function reverseWave(b,method,budget,fuel){
 const end=b.exit*8+b.target,origin=8*b.start,next=new Map([[end,-1]]);
 let layer=[end],used=0,peak=1;
 for(let d=0;d<=fuel&&layer.length;d++){
 const wave=[];
 for(const t of layer){
 if(used===budget)return {path:[],used,peak,reason:'orçamento'};
 used++;
 if(t===origin){
 const path=[t];while(path.at(-1)!==end)path.push(next.get(path.at(-1)));
 return {path,used,peak,cost:path.length-1}
 }
 if(d===fuel)continue;
 const pos=t>>3,mask=(t&7)^(b.effects[b.pads.indexOf(pos)]||0);
 for(const n of transitions(b,t)){
 const s=((n>>3)<<3)+mask;
 if(!next.has(s)){next.set(s,t);wave.push(s)}
 }
 }
 layer=wave;peak=Math.max(peak,wave.length)
 }
 return {path:[],used,peak,reason:'sem rota nesta busca'}
}
function pathfind(b,method,budget,fuel){
 const start=b.start*8,goal=b.exit*8+b.target,front=[start],dist={[start]:0},prev={},done=new Set();
 let used=0,peak=1;
 function metric(s){
 const i=s>>3,n=b.n;
 const d=Math.abs(i%n-b.exit%n)+Math.abs(Math.floor(i/n)-Math.floor(b.exit/n));
 const z=(s&7)^b.target,c=(z&1)+((z>>1)&1)+(z>>2);
 return method.type==='fila'?0:dist[s]+d*method.distance+c*method.signal
 }
 while(front.length&&used<budget){
 let k=0;
 if(method.type!=='fila')for(let j=1;j<front.length;j++){
 const a=metric(front[j]),b0=metric(front[k]);
 if(a<b0||a===b0&&method.deep&&dist[front[j]]>dist[front[k]])k=j
 }
 const s=front.splice(k,1)[0];done.add(s);used++;
 if(s===goal){
 const path=[s];while(path[0]!==start)path.unshift(prev[path[0]]);
 return {path,used,peak,cost:path.length-1}
 }
 if(dist[s]>=fuel)continue;
 for(const t of transitions(b,s)){
 if(done.has(t)||dist[t]<=dist[s]+1)continue;
 dist[t]=dist[s]+1;prev[t]=s;if(!front.includes(t))front.push(t)
 }
 peak=Math.max(peak,front.length)
 }
 return {path:[],used,peak,reason:front.length?'orçamento':'sem rota nesta busca'}
}
function valid(b,path,fuel){
 return Array.isArray(path)&&path.length>=2&&path.length<=fuel+1&&path[0]===b.start*8&&path.at(-1)===8*b.exit+b.target&&path.slice(1).every((t,i)=>transitions(b,path[i]).includes(t))
}
function methods(){
 let list=[{type:'fila',id:'fila'},{type:'onda',id:'onda'}];
 for(const distance of [1,2,4])for(const signal of [0,1,3])for(const deep of [false,true])list.push({type:'prioridade',distance,signal,deep,id:[distance,signal,+deep].join('/')});
 return list
}
function create(memory={}){
 const pending=new Map(),stats=Object.create(null);let serial=0;
 for(const [k,v] of Object.entries(memory))if((/^(soma|particionar)\|([+×÷−-]{3}|eixos)$/.test(k)||/^(jogo|rota)\|(fila|onda|[124]\/[013]\/[01])$/.test(k))&&Number.isSafeInteger(v.n)&&v.n>0&&Number.isFinite(v.loss)&&v.loss>=0)stats[k]={n:v.n,loss:v.loss};
 function request(q){
 assert(q&&q.version===1&&typeof q.id==='string'&&q.id.length<=80&&q.context&&q.constraints);
 const {goal,context:c,constraints:k}=q;
 function register(response){
 const ticket=q.id+'/'+(++serial);
 if(pending.size>=64)pending.delete(pending.keys().next().value);
 const attempts=response.alternatives.map((x,i)=>{
 const id=goal==='soma'?x.types.slice().sort().join(''):'eixos';
 x.method={id};return {method:{id},used:response.used,cost:0}
 });
 pending.set(ticket,{goal,attempts,allowed:attempts.map(a=>a.method.id)});
 return {...response,ticket}
 }
 assert(Number.isInteger(k.budget)&&k.budget>=1&&k.budget<=100000);
 if(goal==='soma'){
 assert(Array.isArray(c.values)&&c.values.length===4&&c.values.every(x=>Number.isInteger(x)&&x>0&&x<=99)&&Number.isInteger(c.target));
 if(k.budget<10000)return {id:q.id,version:1,alternatives:[],reason:'Reserva mínima de 10.000 combinações',used:0};
 const z=G.target(c.values,c.target);assert(z.tested<=k.budget);
 return register({version:1,id:q.id,used:z.tested,alternatives:z.paths.slice(0,z.groups),rejectedZero:z.zero})
 }
 if(goal==='particionar'){
 assert(Array.isArray(c.jobs)&&c.jobs.length<=1000&&typeof c.grid==='string'&&c.grid.length<5000);
 if(k.budget<476)return {id:q.id,version:1,alternatives:[],used:0,reason:'São necessários 476 pares'};
 const t=tool(c.grid),groups=partition(t,c.jobs);
 return register({id:q.id,version:1,used:476,alternatives:[{tool:t,groups}]})
 }
 assert(['jogo','rota'].includes(goal));checkBoard(c.board);
 assert(Number.isInteger(k.fuel)&&k.fuel>=1&&k.fuel<=2000);
 const b=copy(c.board),all=methods(),attempts=[],alternatives=[],known=new Set();
 const score=m=>{let x=stats[goal+'|'+m.id];return x?x.loss/x.n:1e6};
 all.sort((x,y)=>score(x)-score(y));
 let used=0;
 for(const m of all){
 if(used>=k.budget)break;
 const cap=Math.min(8*b.n*b.n,k.budget-used);
 const algorithm=m.id==="onda"?reverseWave:pathfind;const r=algorithm(b,m,cap,k.fuel);used+=r.used;
 const ok=valid(b,r.path,k.fuel),key=r.path.join(',');
 attempts.push({method:m,used:r.used,peak:r.peak,cost:r.cost,ok,reason:r.reason});
 if(!ok||known.has(key))continue;
 known.add(key);
 alternatives.push({method:m,...r,source:'function executar(board){'+transitions.toString()+';'+algorithm.toString()+';return '+algorithm.name+'(board,'+JSON.stringify(m)+','+cap+','+k.fuel+');}'})
 }
 alternatives.sort((a,b)=>a.cost-b.cost||a.used-b.used);
 const ticket=q.id+'/'+(++serial);
 if(pending.size>=64)pending.delete(pending.keys().next().value);
 pending.set(ticket,{goal,attempts:copy(attempts),allowed:alternatives.map(a=>a.method.id)});
 return {version:1,id:q.id,ticket,used,alternatives,attempts,remaining:k.budget-used}
 }
 function feedback(ticket,items){
 const rec=pending.get(ticket);assert(rec&&Array.isArray(items)&&items.length<=rec.allowed.length);
 const seen=new Set();
 for(const item of items){assert(rec.allowed.includes(item.method)&&!seen.has(item.method)&&typeof item.ok==='boolean');seen.add(item.method)}
 for(const item of items){
 const a=rec.attempts.find(a=>a.method.id===item.method);
 const key=rec.goal+'|'+item.method,st=stats[key]??={n:0,loss:0};
 st.n++;st.loss+=item.ok?a.used+10*a.cost:100000
 }
 pending.delete(ticket);return copy(stats)
 }
 return {request,feedback,memory:()=>copy(stats)}
}
function sound(board,path){
 const rate=16000,len=1600,pcm=new Int16Array(len*(path.length-1));let state=31;
 for(let k=1;k<path.length;k++){
 const delta=(path[k]^path[k-1])&7;
 for(let i=0;i<len;i++){
 state=(Math.imul(state,1664525)+1013904223)>>>0;
 const t=i/rate,noise=state/2147483648-1;
 const v=delta?.55*Math.sin(6.2831853*(180+delta*90+1600*t)*t)+.2*noise:.3*noise;
 pcm[(k-1)*len+i]=Math.round(v*26000*Math.exp(-t*(delta?32:140))*Math.min(i/30,1))
 }}
 return {pcm,rate}
}
return {operator,create,setup,tool,partition,experiment,transitions,valid,sound,methods}
});

},
"R17/engine/goal.js":function(module,exports,require){
// CAIN R15. Busca exata em repertórios finitos. Infraestrutura Codex.
(function(root,f){if(typeof module==='object'&&module.exports)module.exports=f();else root.Cain15=f()})(globalThis,function(){
'use strict';
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i)),same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
function record(engine,context,name,success,reason){if(engine){engine.record(context,name,success,reason);engine.save()}}
function rational(a,b=1n){
 if(!b)return null;if(b<0n){a=-a;b=-b}
 let x=a<0n?-a:a,y=b;while(y){const t=x%y;x=y;y=t}
 return [a/x,b/x]
}
function calc([a,b],[c,d],op){
 if(op==='+')return rational(a*d+b*c,b*d);
 if(op==='−')return rational(a*d-b*c,b*d);
 if(op==='×')return rational(a*c,b*d);
 if(op==='÷')return rational(a*d,b*c);
 throw Error('Operação inválida')
}
const fmt=([a,b])=>String(a)+(b===1n?'':'/'+b);
const number=x=>Number.isSafeInteger(x)&&Math.abs(x)<=100000;
function target(numbers,goal,engine){
 if(!Array.isArray(numbers)||numbers.length<2||numbers.length>5||!numbers.every(number)||!number(goal))throw Error('Use de 2 a 5 inteiros e um alvo inteiro, todos entre −100000 e 100000.');
 const size=1<<numbers.length,tables=seq(size,()=>new Map()),result=[],seen=new Set();
 let tested=0,zero=0;
 numbers.forEach((x,i)=>tables[1<<i].set(String(x),{val:rational(BigInt(x)),text:x<0?'('+x+')':String(x),steps:[],types:[]}));
 for(let mask=1;mask<size;mask++){
 const last=mask===size-1;
 for(let a=(mask-1)&mask;a;a=(a-1)&mask){
 const b=mask^a;if(a>b)continue;
 for(const v of tables[a].values())for(const w of tables[b].values()){
 for(const [l,r,op] of [[v,w,'+'],[v,w,'−'],[w,v,'−'],[v,w,'×'],[v,w,'÷'],[w,v,'÷']]){
 tested++;const z=calc(l.val,r.val,op);if(!z){zero++;continue}
 if(last&&(z[1]!==1n||z[0]!==BigInt(goal)))continue;
 const id=fmt(z);
 const commutative=op==='+'||op==='×';
 const text=commutative&&l.text>r.text?'('+r.text+' '+op+' '+l.text+')':'('+l.text+' '+op+' '+r.text+')';
 if(!last&&tables[mask].has(text))continue;
 const steps=[...l.steps,...r.steps,fmt(l.val)+' '+op+' '+fmt(r.val)+' = '+id];
 const types=[...l.types,...r.types,op];
 if(last){
 if(!seen.has(text)){seen.add(text);result.push({text,steps,types,goal})}
 }else tables[mask].set(text,{val:z,text,steps,types})
 }
 }
 }}
 const diversity=new Set();result.sort((a,b)=>a.text.length-b.text.length);
 const groups=[],rest=[];
 for(const path of result){const key=path.types.slice().sort().join('');if(!diversity.has(key)){groups.push(path);diversity.add(key)}else rest.push(path)}
 record(engine,'alvo exato','usar '+numbers.length+' entradas',!!result.length,goal+' · '+tested+' combinações');
 return {numbers,goal,ok:!!result.length,tested,zero,retained:result.length,groups:groups.length,paths:groups.concat(rest).slice(0,16)}
}
// Gere identidades de adição pela igualdade dos coeficientes de x e y.
function sums(x,y){
 if(!number(x)||!number(y))throw Error('Duas entradas inteiras necessárias');
 const nodes=[{a:1,b:0,e:'x'},{a:0,b:1,e:'y'}],bank=[nodes];
 const out=[];
 for(let depth=1;depth<=4;depth++){
 const pool=new Map();
 for(let l=0;l<depth;l++)for(const u of bank[l])for(const v of bank[depth-l-1])for(const sign of [1,-1]){
 if(sign===1&&u.e>v.e)continue;
 const a=u.a+sign*v.a,b=u.b+sign*v.b;
 if((a===0&&b===0)||Math.max(Math.abs(a),Math.abs(b))>5)continue;
 const e='('+u.e+(sign===1?' + ':' − ')+v.e+')',key=[a,b].join(',');
 if(a===1&&b===1&&(depth===1||(!e.includes('(x + y)')&&!e.includes('(y + x)'))))out.push({e,depth,result:x+y,proof:[a,b]});
 if(!pool.has(key))pool.set(key,{a,b,e})
 }
 bank.push([...pool.values()])
 }
 return out.slice(0,12)
}
const vectors=[[1,0],[0,1],[1,1],[1,-1]];
const atoms=vectors.flatMap((u,i)=>vectors.map((v,j)=>({u,v,id:4*i+j,coeff:u.flatMap(a=>v.map(b=>a*b))})));
const presets={
 giro:[[1,0,0,-1],[0,1,1,0]],
 projecao:[[1,0,0,1],[0,1,-1,0]],
 produto:[[1,0,0,0],[0,1,1,0],[0,0,0,1]]
};
function choices(n,r=[],i=0,out=[]){
 if(r.length===n){out.push(r);return out}
 for(let j=i;j<=16-n+r.length;j++)choices(n,[...r,j],j+1,out);
 return out
}
function rowsFor(ids,targets){
 const matches=targets.map(()=>null);
 for(let code=1;code<3**ids.length;code++){
 let k=code;const signs=ids.map(()=>{const s=[0,1,-1][k%3];k=Math.floor(k/3);return s});
 const coeff=[0,0,0,0];
 ids.forEach((id,i)=>atoms[id].coeff.forEach((v,j)=>coeff[j]+=v*signs[i]));
 targets.forEach((r,i)=>{if(same(r,coeff)&&(!matches[i]||cost(signs)<cost(matches[i])))matches[i]=signs})
 }
 return matches.every(Boolean)?matches:null
}
const cost=row=>Math.max(0,row.filter(Boolean).length-1);
function certify(tool,targets){
 if(!Array.isArray(tool?.ids)||!tool.ids.every(i=>Number.isInteger(i)&&i>=0&&i<16)||new Set(tool.ids).size!==tool.ids.length||!Array.isArray(tool.rows)||tool.rows.length!==targets.length)return false;
 return tool.rows.every((row,t)=>Array.isArray(row)&&row.length===tool.ids.length&&row.every(x=>[-1,0,1].includes(x))&&targets[t].every((expected,j)=>{
 let actual=0;for(let i=0;i<row.length;i++){const {u,v}=atoms[tool.ids[i]];actual+=row[i]*u[Math.floor(j/2)]*v[j%2]}
 return expected===actual
 }))
}
function linear(row,labels){
 let e='';row.forEach((x,i)=>{if(x)e+=(x===1?(e?' + ':''):(e?' - ':'-'))+labels[i]});return e||'0'
}
function build(ids,rows){
 const parts=[],expressions=[],cache=new Map();
 function make(v,labels){
 const e=linear(v,labels);if(!cost(v))return e;
 if(!cache.has(e)){const name='s'+(cache.size+1);cache.set(e,name);parts.push(name+' = '+e)}
 return cache.get(e)
 }
 for(const id of ids){
 const {u,v}=atoms[id];expressions.push(make(u,['a','b'])+' * '+make(v,['c','d']))
 }
 const labels=ids.map((_,i)=>'p'+(i+1));
 const lines=[...parts,...expressions.map((e,i)=>labels[i]+' = '+e)],outputs=rows.map(r=>linear(r,labels));
 const js='function combinar(a,b,c,d){\n'+lines.map(x=>'  const '+x+';').join('\n')+'\n  return ['+outputs.join(', ')+'];\n}';
 return {ids,rows,lines,outputs,js,products:ids.length,adds:parts.length+rows.reduce((s,x)=>s+cost(x),0)}
}
function validate(t){
 if(!Array.isArray(t)||t.length<1||t.length>4||t.some(r=>!Array.isArray(r)||r.length!==4||!r.some(Boolean)||!r.every(x=>[-1,0,1].includes(x))))throw Error('Cada saída precisa de quatro coeficientes −1, 0 ou 1 e pelo menos um termo.');
}
function solve(t,engine,limit=4){
 validate(t);if(![1,2,3,4].includes(limit))throw Error('Limite inválido');
 const direct=seq(4,i=>i).filter(i=>t.some(r=>r[i])),trace=[],solutions=[];

 const existing=(engine?.state?.tools15||[]).filter(z=>certify(z,t));
 const known=(engine?.state?.tools15||[]).filter(z=>Array.isArray(z.ids)).map(z=>z.ids.join(','));
 const prior=new Set(known);
 for(let size=1;size<=Math.min(limit,direct.length);size++){
 const sets=choices(size);sets.sort((a,b)=>Number(prior.has(b.join(',')))-Number(prior.has(a.join(','))));
 let first=0;
 for(const ids of sets){
 const rows=rowsFor(ids,t);
 if(rows){
 const sol=build(ids,rows);
 if(!certify(sol,t))throw Error('Falha na prova independente');
 if(!solutions.length)first=sets.indexOf(ids)+1;
 solutions.push(sol)
 }}
 trace.push({size,tried:sets.length,count:solutions.length,first});
 record(engine,'síntese de produtos',size+' produtos',!!solutions.length,sets.length+' conjuntos, '+solutions.length+' válidos');
 if(solutions.length)break
 }
 solutions.sort((a,b)=>a.adds-b.adds);
 const best=solutions[0];
 const transferred=!!best&&prior.has(best.ids.join(','))&&!existing.length;
 if(best&&engine){
 engine.state.tools15=[{ids:best.ids,rows:best.rows},...(engine.state.tools15||[]).filter(z=>JSON.stringify(z.rows)!==JSON.stringify(best.rows)||!same(z.ids,best.ids))].slice(0,24);
 record(engine,'ferramenta composta',best.ids.join('/'),true,'coeficientes verificados')
 }
 return {ok:!!best,targets:t,trace,count:solutions.length,direct:direct.length,directAdds:t.reduce((s,r)=>s+cost(r),0),known:existing.length>0,transferred,solutions:solutions.slice(0,16)}
}
function evaluate(tool,values){
 if(values.length!==4||!values.every(number))throw Error('Use quatro inteiros de −100000 a 100000.');
 const [a,b,c,d]=values,z=tool.ids.map(i=>{const {u,v}=atoms[i];return (u[0]*a+u[1]*b)*(v[0]*c+v[1]*d)});
 return tool.rows.map(r=>r.reduce((s,v,i)=>s+v*z[i],0))
}
function stack(tool,values){
 if(!certify(tool,presets.giro)||!Array.isArray(values)||values.length!==6||!values.every(x=>Number.isInteger(x)&&Math.abs(x)<=100))throw Error('Use três pares inteiros até 100.');
 const [a,b,c,d,e,f]=values;
 const mid=evaluate(tool,[a,b,c,d]),result=evaluate(tool,[...mid,e,f]);
 return {mid,result,products:tool.products*2,direct:8}
}
function infer(samples,engine){
 if(!Array.isArray(samples)||samples.length<6||samples.length>64||samples.some(x=>!Array.isArray(x)||x.length!==6||!x.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<=1000000)||!x.slice(0,4).every(v=>Math.abs(v)<=100)))throw Error('Informe de 6 a 64 linhas de seis inteiros. Entradas de −100 a 100.');
 const cut=samples.length-Math.ceil(samples.length/4),train=samples.slice(0,cut),test=samples.slice(cut);
 if(new Set(samples.map(r=>r.slice(0,4).join(','))).size!==samples.length)throw Error('Repita o teste com entradas distintas.');
 const family=seq(81,i=>seq(4,j=>Math.floor(i/3**j)%3-1)).filter(t=>t.some(Boolean));
 const rows=[0,1].map(i=>family.filter(([u,v,w,z])=>train.every(([a,b,c,d,x,y])=>u*a*c+v*a*d+w*b*c+z*b*d===(i?y:x))));
 if(rows.some(r=>r.length!==1))return {ok:false,reason:rows.some(r=>!r.length)?'Sem explicação no repertório':'Várias explicações. Forneça mais exemplos.',counts:rows.map(x=>x.length)};
 const targets=rows.map(r=>r[0]),r=solve(targets),tool=r.solutions[0];
 const checks=test.map(row=>({input:row.slice(0,4),pred:evaluate(tool,row.slice(0,4)),expected:row.slice(4)}));
 const ok=checks.every(row=>same(row.pred,row.expected));
 record(engine,'induzir meta','duas saídas',ok,ok?'teste reservado':'contraexemplo');
 if(!ok)return {ok:false,reason:'Rejeitada por um contraexemplo reservado.',checks};
 return {...(engine?solve(targets,engine):r),checks,trainCount:cut}
}
function compose(tool){
 if(!certify(tool,presets.giro))throw Error('A composição exige a regra de giro.');
 return tool.js+'\nfunction aplicarTres(a,b,c,d,e,f){\n  const [x,y]=combinar(a,b,c,d);\n  return combinar(x,y,e,f);\n}'
}

return {infer,compose,sums,target,solve,certify,evaluate,stack,presets,linear}
});

},
"R17/engine/translate.js":function(module,exports,require){
// CAIN R17. Infraestrutura de síntese por Codex.
(function(root,make){if(typeof module==='object'&&module.exports)module.exports=make();else root.Cain17=make()})(globalThis,function(){
'use strict';
const arr=(n,f)=>Array.from({length:n},(_,i)=>f(i)),mod=(x,p)=>((x%p)+p)%p;
function axes(p){
 return [['x',(x,y)=>x],['y',(x,y)=>y],...arr(p-1,k=>['x+'+(k+1)+'y',(x,y)=>x+(k+1)*y]),['xy',(x,y)=>x*y],['x²+y²',(x,y)=>x*x+y*y],['x²+y',(x,y)=>x*x+y],['x+y²',(x,y)=>x+y*y],['|x−y|',(x,y)=>Math.abs(x-y)]]
}
function parse(txt){
 const rows=txt.trim().split(/\s+/);
 if(rows.length<2||rows.length>64||rows[0].length<2||rows[0].length>64||rows.some(s=>s.length!==rows[0].length||/[^01?]/.test(s)))throw Error('Use de 2 a 64 linhas e colunas, todas com a mesma largura. Digite 0, 1 e ?.');
 return rows
}
function solve(txt){
 const rows=parse(txt),w=rows[0].length,h=rows.length,s=rows.join(''),seen=[],holes=[];
 for(let i=0;i<s.length;i++)(s[i]==='?'?holes:seen).push(i);
 if(!seen.length)throw Error('Informe ao menos uma casa.');
 let tried=0,valid=0,first=null,base=0;
 const known=new Uint16Array(s.length),support=new Float64Array(s.length), votes=new Uint8Array(s.length),examples=[];
 for(const p of [3,5,7,11,13]){
 const names=axes(p),maps=names.map(([_,f])=>Uint8Array.from(arr(s.length,i=>mod(f(i%w,Math.floor(i/w)),p))));
 for(let a=0;a<maps.length;a++)outer:for(let b=a+1;b<maps.length;b++){
 tried++;
 const A=maps[a],B=maps[b],group=arr(2*p,i=>i),bit=arr(2*p,i=>0),tree=[];
 for(const i of seen){
 const u=A[i],v=p+B[i],g=group[u],k=group[v],shift=bit[u]^bit[v]^Number(s[i]);
 if(g===k){if(shift)continue outer;continue}
 for(let j=0;j<2*p;j++)if(group[j]===k){group[j]=g;bit[j]^=shift}
 tree.push(i)
 }
 valid++;if(a===0&&b===1)base++;
 const rule={p,a,b,u:names[a][0],v:names[b][0],left:bit.slice(0,p),right:bit.slice(p),tree,group};
 if(!first)first=rule;
 if(examples.length<5)examples.push(rule);
 for(const i of holes){
 const u=A[i],v=p+B[i];known[i]+=group[u]===group[v];support[i]+=group[u]===group[v]?(bit[u]^bit[v]):.5;votes[i]|=group[u]===group[v]?1<<(bit[u]^bit[v]):3
 }
 }}
 const output=rows.map((row,y)=>Array.from(row,(c,x)=>c!=='?'?c:({1:'0',2:'1'}[votes[y*w+x]]||'?')).join(''));
 const unresolved=output.join('').split('?').length-1;
 let question,best=-Infinity;
 for(const i of holes)if(votes[i]===3){
 // Expected eliminated models, then balance, with a dispersed tie break
 const bias=support[i]-valid/2;
 const score=known[i]/2-2*bias*bias/valid+((i*0.61803398875)%1)*.00001;
 if(score>best){question=i;best=score}
 }
 return {question,w,h,tried,valid,base,first,examples,observed:seen.length,missing:holes.length,resolved:holes.length-unresolved,unresolved,output}
}
function demo(seed=17,n=32){
 let state=seed>>>0;const rand=()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296);
 const p=[5,7,11,13][seed%4],list=axes(p),a=2+Math.floor(rand()*(p-1)),b=p+1+seed%5;
 const bits=()=>arr(p,i=>i<2?i:Math.floor(rand()*2)),A=bits(),B=bits();
 const truth=arr(n,y=>arr(n,x=>A[mod(list[a][1](x,y),p)]^B[mod(list[b][1](x,y),p)]).join(''));
 const input=truth.map((row,y)=>[...row].map((c,x)=>x<n*.7&&y<n*.7&&rand()<.42?c:'?').join('')).join('\n');
 return {seed,input,truth}
}
return {solve,demo,parse,axes}
});

},
};
const memo={};function load(name){if(name==="node:crypto")return shim;if(memo[name])return memo[name].exports;const f=modules[name];if(!f)throw Error("module outside pinned bundle: "+name);const m={exports:{}};memo[name]=m;f(m,m.exports,rel=>{if(rel==="node:crypto")return shim;const parts=name.split("/").slice(0,-1);for(const x of rel.split("/")){if(x==="..")parts.pop();else if(x!==".")parts.push(x)}let p=parts.join("/");if(!p.endsWith(".js"))p+=".js";return load(p)});return m.exports}
const R24=load("R24/engine/planner.js"),R22=load("R22/engine/planner.js"),W=load("receiver.js"),memory={"version":2,"accepted":[],"relations":[],"effectProfiles":[],"stats":{},"legacy":{},"metaPlans":[],"planningR23":{"version":3,"patterns":[{"id":"b55d300948183507371c163817231e5cf54e6723e3fa9240466f612284fb938c","roles":["prepare","route"],"domains":["factory","stock"],"receipts":["ed5005469b3e9ce9ebccd00164a28b9151302d71ac57d168b2e5daf8ebdaeaf0","d4ee5b79f4d9a22b6eeb71f355d419c02c801fb11d6b5f8cd52fc7e46b0c6749","414d1586527cec99c09bf2a7a26fc8b8fa671198d8edd84ce9fcd8cbd787b974","7d799a21bad41b265114aa20d4fd016b1257b79d29d80bcaec97cf134599d369","cf53c243cb0875e77e23b229b3eff2355f4caed9f67ba792108e501e17fb3c7d","0b2f75ddeee970a2a9e735b6aa2435f5cbf51a68a9674a13724ea4eabe074dc0","ea55eb1aeb203a1590dab12f05c88a0e53fde8e63fd9f51e3fefe02c94b218e3","67d337398dd98569d7f2cc453437ed74a184e9a3d56a293af10da15635285baa","6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":40,"negative":0},{"id":"76bdbb8e3d4533bb1007658957530ddeaac2dd7cb2a53e681ea8e290e90169f4","roles":["route","combine"],"domains":["factory"],"receipts":["ed5005469b3e9ce9ebccd00164a28b9151302d71ac57d168b2e5daf8ebdaeaf0","d4ee5b79f4d9a22b6eeb71f355d419c02c801fb11d6b5f8cd52fc7e46b0c6749","414d1586527cec99c09bf2a7a26fc8b8fa671198d8edd84ce9fcd8cbd787b974","7d799a21bad41b265114aa20d4fd016b1257b79d29d80bcaec97cf134599d369","cf53c243cb0875e77e23b229b3eff2355f4caed9f67ba792108e501e17fb3c7d","0b2f75ddeee970a2a9e735b6aa2435f5cbf51a68a9674a13724ea4eabe074dc0","ea55eb1aeb203a1590dab12f05c88a0e53fde8e63fd9f51e3fefe02c94b218e3","67d337398dd98569d7f2cc453437ed74a184e9a3d56a293af10da15635285baa"],"positive":8,"negative":0},{"id":"05b3f1cd1e507a3935acda4a94682d95720813e9a052bc314487362a02f0ed53","roles":["combine","verify"],"domains":["factory","design"],"receipts":["ed5005469b3e9ce9ebccd00164a28b9151302d71ac57d168b2e5daf8ebdaeaf0","d4ee5b79f4d9a22b6eeb71f355d419c02c801fb11d6b5f8cd52fc7e46b0c6749","414d1586527cec99c09bf2a7a26fc8b8fa671198d8edd84ce9fcd8cbd787b974","7d799a21bad41b265114aa20d4fd016b1257b79d29d80bcaec97cf134599d369","cf53c243cb0875e77e23b229b3eff2355f4caed9f67ba792108e501e17fb3c7d","0b2f75ddeee970a2a9e735b6aa2435f5cbf51a68a9674a13724ea4eabe074dc0","ea55eb1aeb203a1590dab12f05c88a0e53fde8e63fd9f51e3fefe02c94b218e3","67d337398dd98569d7f2cc453437ed74a184e9a3d56a293af10da15635285baa","1c45ff9a81f5614192f50471cf7c42cac9d240d7698309e21b9477938e09eb94","d1850cd2b054f6511d161f8f3f85f0a6eb86160a0761f3fb32b4d46a48ef9587","e1061837f89e883ac25f101dff02cbcea7630ac355ae61029f575739021bfabf","83f6b8fb43af3f8cf1d700b306ebdd230c1c7098707151c20f6ab4662e0b5e83","fc84e34e0a3fb8fa5d882152abc5bea709e9d0ec628e0bf9471e0c3eeb2c6867","3fb87366ef6573b5688e598a89ddb64ba994cb61680944b99511884590496330","6fd597bf30d85a0d48ecf08090bd0b70216dfbe3b153d1af94eac9eaa521665c","20e73d635b7dc803361ea4dbfa23c451fc83aa9d18111310c38f1a247c81588d"],"positive":16,"negative":0},{"id":"e2afb4d334c826da43d2f683abcbd9afe657505657b7e875e20a5ab5103e6879","roles":["prepare","route","combine"],"domains":["factory"],"receipts":["ed5005469b3e9ce9ebccd00164a28b9151302d71ac57d168b2e5daf8ebdaeaf0","d4ee5b79f4d9a22b6eeb71f355d419c02c801fb11d6b5f8cd52fc7e46b0c6749","414d1586527cec99c09bf2a7a26fc8b8fa671198d8edd84ce9fcd8cbd787b974","7d799a21bad41b265114aa20d4fd016b1257b79d29d80bcaec97cf134599d369","cf53c243cb0875e77e23b229b3eff2355f4caed9f67ba792108e501e17fb3c7d","0b2f75ddeee970a2a9e735b6aa2435f5cbf51a68a9674a13724ea4eabe074dc0","ea55eb1aeb203a1590dab12f05c88a0e53fde8e63fd9f51e3fefe02c94b218e3","67d337398dd98569d7f2cc453437ed74a184e9a3d56a293af10da15635285baa"],"positive":8,"negative":0},{"id":"f13a520eb651bc1f8bff12d65b8e3a164ca648269bd495c7d821130b52c2e7a4","roles":["route","combine","verify"],"domains":["factory"],"receipts":["ed5005469b3e9ce9ebccd00164a28b9151302d71ac57d168b2e5daf8ebdaeaf0","d4ee5b79f4d9a22b6eeb71f355d419c02c801fb11d6b5f8cd52fc7e46b0c6749","414d1586527cec99c09bf2a7a26fc8b8fa671198d8edd84ce9fcd8cbd787b974","7d799a21bad41b265114aa20d4fd016b1257b79d29d80bcaec97cf134599d369","cf53c243cb0875e77e23b229b3eff2355f4caed9f67ba792108e501e17fb3c7d","0b2f75ddeee970a2a9e735b6aa2435f5cbf51a68a9674a13724ea4eabe074dc0","ea55eb1aeb203a1590dab12f05c88a0e53fde8e63fd9f51e3fefe02c94b218e3","67d337398dd98569d7f2cc453437ed74a184e9a3d56a293af10da15635285baa"],"positive":8,"negative":0},{"id":"03623bbd5f7f7b4d486d57858e1eafb4ceccede1f35319f22d26d479ed83f80e","roles":["prepare","route","combine","verify"],"domains":["factory"],"receipts":["ed5005469b3e9ce9ebccd00164a28b9151302d71ac57d168b2e5daf8ebdaeaf0","d4ee5b79f4d9a22b6eeb71f355d419c02c801fb11d6b5f8cd52fc7e46b0c6749","414d1586527cec99c09bf2a7a26fc8b8fa671198d8edd84ce9fcd8cbd787b974","7d799a21bad41b265114aa20d4fd016b1257b79d29d80bcaec97cf134599d369","cf53c243cb0875e77e23b229b3eff2355f4caed9f67ba792108e501e17fb3c7d","0b2f75ddeee970a2a9e735b6aa2435f5cbf51a68a9674a13724ea4eabe074dc0","ea55eb1aeb203a1590dab12f05c88a0e53fde8e63fd9f51e3fefe02c94b218e3","67d337398dd98569d7f2cc453437ed74a184e9a3d56a293af10da15635285baa"],"positive":8,"negative":0},{"id":"ede147bde3089358929ada8e2593bcd238ecb5b50b387c5ae9ed0a9a255caea9","roles":["route","prepare"],"domains":["stock"],"receipts":["6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":24,"negative":0},{"id":"5317a846abe5220c2887ab6bedbfe19f37571f33fb347294b2e8580938a3aede","roles":["route","verify"],"domains":["stock"],"receipts":["6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":8,"negative":0},{"id":"d9af53d561d80358e664ca8e673000eb26c2fa1329c3d0c44178a137aa804b2f","roles":["prepare","route","prepare"],"domains":["stock"],"receipts":["6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":24,"negative":0},{"id":"3c3d4a72a1f7bbf91f7555b6b1ec66084ff4ff3f67a17ad4587e07e78aa47276","roles":["route","prepare","route"],"domains":["stock"],"receipts":["6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":24,"negative":0},{"id":"8a6ac75cb3478685255ebbaed9f01b21040da978205311aee9bd668042576753","roles":["prepare","route","verify"],"domains":["stock"],"receipts":["6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":8,"negative":0},{"id":"cbd7f935300c1f7e7a6f58e570e6972d043f277c38534a14b64cc34775709ca2","roles":["prepare","route","prepare","route"],"domains":["stock"],"receipts":["6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":24,"negative":0},{"id":"6aa65caaaf51e7fabebd7b4f8cd550a1d843bc933111a6c72f8e9baceffbfd7f","roles":["route","prepare","route","prepare"],"domains":["stock"],"receipts":["6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":16,"negative":0},{"id":"b7996b722bdeb74c33a4cec6761db6a9cc1e3cdf17f4263836c73887c0540f49","roles":["route","prepare","route","verify"],"domains":["stock"],"receipts":["6af8ab5654e8261462a13e7c0d057427a4c604b56ff93be0b19f1dc473339656","cb6013c24d2dd1fc4c9eaf8f9800db7416668b09ff4bc3dee724e8232f229682","a79b867b120ffbd2ea5a2605dff5385c389a6aff30e29269aab496caec1a8d8e","d812513ad4d3bd993fd02d3884973a297d59acd8b84e238aa63a3ea85c1eb5fc","0fee24eba2a9b03c77b7ecb9f6f4e6fda1ed0d486d2c3d6b72ef08a5dcc15c3a","03451d2ca28191b9ef4010e9d1b9cb284360717b3a9a7de77d37338e68377c7a","85506ad63e0ab818fe4c78b901ee0a90f0878fa345be137bf655265c9deaa8f0","d7742d74b08e6936dc2f6fa396fddb242f430a78265106b12e6555bbe409114c"],"positive":8,"negative":0},{"id":"6821dd174941f63e0fa0c7e2ee6c2db13792358d0c85e9ca56d7f7223057d22d","roles":["adjust","prepare"],"domains":["design"],"receipts":["1c45ff9a81f5614192f50471cf7c42cac9d240d7698309e21b9477938e09eb94","d1850cd2b054f6511d161f8f3f85f0a6eb86160a0761f3fb32b4d46a48ef9587","e1061837f89e883ac25f101dff02cbcea7630ac355ae61029f575739021bfabf","83f6b8fb43af3f8cf1d700b306ebdd230c1c7098707151c20f6ab4662e0b5e83","fc84e34e0a3fb8fa5d882152abc5bea709e9d0ec628e0bf9471e0c3eeb2c6867","3fb87366ef6573b5688e598a89ddb64ba994cb61680944b99511884590496330","6fd597bf30d85a0d48ecf08090bd0b70216dfbe3b153d1af94eac9eaa521665c","20e73d635b7dc803361ea4dbfa23c451fc83aa9d18111310c38f1a247c81588d"],"positive":8,"negative":0},{"id":"4eb1fb2cb39859632b905d39785b3adaa69b523791712b4cbbbfbacacc98b06a","roles":["prepare","combine"],"domains":["design"],"receipts":["1c45ff9a81f5614192f50471cf7c42cac9d240d7698309e21b9477938e09eb94","d1850cd2b054f6511d161f8f3f85f0a6eb86160a0761f3fb32b4d46a48ef9587","e1061837f89e883ac25f101dff02cbcea7630ac355ae61029f575739021bfabf","83f6b8fb43af3f8cf1d700b306ebdd230c1c7098707151c20f6ab4662e0b5e83","fc84e34e0a3fb8fa5d882152abc5bea709e9d0ec628e0bf9471e0c3eeb2c6867","3fb87366ef6573b5688e598a89ddb64ba994cb61680944b99511884590496330","6fd597bf30d85a0d48ecf08090bd0b70216dfbe3b153d1af94eac9eaa521665c","20e73d635b7dc803361ea4dbfa23c451fc83aa9d18111310c38f1a247c81588d"],"positive":8,"negative":0},{"id":"0089ad132f8fd5e80bf25ca9ebd03c671647e25ad2cf49ebe2c6d81145dfb584","roles":["adjust","prepare","combine"],"domains":["design"],"receipts":["1c45ff9a81f5614192f50471cf7c42cac9d240d7698309e21b9477938e09eb94","d1850cd2b054f6511d161f8f3f85f0a6eb86160a0761f3fb32b4d46a48ef9587","e1061837f89e883ac25f101dff02cbcea7630ac355ae61029f575739021bfabf","83f6b8fb43af3f8cf1d700b306ebdd230c1c7098707151c20f6ab4662e0b5e83","fc84e34e0a3fb8fa5d882152abc5bea709e9d0ec628e0bf9471e0c3eeb2c6867","3fb87366ef6573b5688e598a89ddb64ba994cb61680944b99511884590496330","6fd597bf30d85a0d48ecf08090bd0b70216dfbe3b153d1af94eac9eaa521665c","20e73d635b7dc803361ea4dbfa23c451fc83aa9d18111310c38f1a247c81588d"],"positive":8,"negative":0},{"id":"36d35e4db05b594f1f3aa2cb88072dc65d594a75c4f71e9366e481d95a3c6d86","roles":["prepare","combine","verify"],"domains":["design"],"receipts":["1c45ff9a81f5614192f50471cf7c42cac9d240d7698309e21b9477938e09eb94","d1850cd2b054f6511d161f8f3f85f0a6eb86160a0761f3fb32b4d46a48ef9587","e1061837f89e883ac25f101dff02cbcea7630ac355ae61029f575739021bfabf","83f6b8fb43af3f8cf1d700b306ebdd230c1c7098707151c20f6ab4662e0b5e83","fc84e34e0a3fb8fa5d882152abc5bea709e9d0ec628e0bf9471e0c3eeb2c6867","3fb87366ef6573b5688e598a89ddb64ba994cb61680944b99511884590496330","6fd597bf30d85a0d48ecf08090bd0b70216dfbe3b153d1af94eac9eaa521665c","20e73d635b7dc803361ea4dbfa23c451fc83aa9d18111310c38f1a247c81588d"],"positive":8,"negative":0},{"id":"678bbc13c0c45b681f6f444522f48713595a492f6c578ba7075b19f61a553a53","roles":["adjust","prepare","combine","verify"],"domains":["design"],"receipts":["1c45ff9a81f5614192f50471cf7c42cac9d240d7698309e21b9477938e09eb94","d1850cd2b054f6511d161f8f3f85f0a6eb86160a0761f3fb32b4d46a48ef9587","e1061837f89e883ac25f101dff02cbcea7630ac355ae61029f575739021bfabf","83f6b8fb43af3f8cf1d700b306ebdd230c1c7098707151c20f6ab4662e0b5e83","fc84e34e0a3fb8fa5d882152abc5bea709e9d0ec628e0bf9471e0c3eeb2c6867","3fb87366ef6573b5688e598a89ddb64ba994cb61680944b99511884590496330","6fd597bf30d85a0d48ecf08090bd0b70216dfbe3b153d1af94eac9eaa521665c","20e73d635b7dc803361ea4dbfa23c451fc83aa9d18111310c38f1a247c81588d"],"positive":8,"negative":0}],"verifiedFeedback":24},"planningR24":{"records":[{"profile":"small/single/free/short/tight","macro":"03623bbd5f7f7b4d486d57858e1eafb4ceccede1f35319f22d26d479ed83f80e","n":24,"fail":0,"baseCost":1265,"macroCost":288,"receipts":["14b0d7502abbd1572f42c3e25f10484f57081a8e00af66586f5b41fdf94a7603","af6a2f625bb9a7ad5c400da66c7d54a7cf4d354f52671b1b5e4d68398c5e304e","4d8a4c8c083d2f4d38c57a078bd81c5455c95bdf8d37792e3f6ef9fa98e965a0","23f6ec5ee8d9f971c6e66385fc909bc161bb4a61f545a9fa0bb504148a5a4f06","30952abbc1ae46da63de2583df42752e1113a218172ca6f5276e83b1d39b4a5c","e5c4292be0c43f4786c8452b2b13d44ce580c952d41d2c7e9200a8d3e3807523","6148efe17b52d80022a29aa12bc4d80a0445dc2ede56175a157d863839bb5058","e2fa5bbcfa449f6f2a91d644a9a2b03056bf992884ace894f3bd153d56ae48e7","92969d1ba042bc3b5aebf2c9eca06455a247d0fcea4d1d94ebc342e018dbe75f","087d6a06f1588f6ce26b3cf4a984354a5c6aa44f10ab5152824d53ab91b26d50","4d94ec5f30546d67ce394f16dc2561795ed7961922d67a64d522e578fde6dc88","8033c97a030cc4adc53b6734066acb60ce44a59c477b416d2608decbe293fb0a","2517fec886ade622202b30ff619f4b495ab694e67bbcd8aeb6e7bbbc557b59bf","960e3036d788e7a2e11266800cbcb511274609c53dc3b2851e9b86f77228812c","11c78276cf2f7cbb99b47030308c35fafa6ee67f6c1220b050aaa813eeb4a2ae","e99598cc0be1715f50e077d6c148a8fcad5581bc81a73e8ec47ae4bb12fde2e6","a5a9f9058f4b371d8135b7159e371b1f10faa591a4ade0cda7bcbebfa786ec4c","dee9f838c2335cedf56b4b47b086b4e3c8302b21bb6b39b4c76018df16e68459","d1bf1669ebcce61b4aa01fe4515e7c07834b1dab2d831c2cad092194a6c83f79","606a2643584ebdbc0fb9c731077e95c33e33dfb55d2cfcd7ca071934493a0178","cec5b3683eb7993353b5799aea03adc33c44f1a10bfad1518b83ba0fa4460bed","18c12ec1255e3a2f3ee22362f935acf83605ac418f4b1d3d031692dbd9bafe12","0e55354b2ad045c08917696510fb36466f0becb94aae5d64ea87faecb5d65896","7c4140c832e9d59a462d5003b3e3c18d000fcfceca420b96e3eebe4bb7d36f2d"]},{"profile":"wide/single/guarded/long/tight","macro":"03623bbd5f7f7b4d486d57858e1eafb4ceccede1f35319f22d26d479ed83f80e","n":12,"fail":0,"baseCost":552,"macroCost":96,"receipts":["c9dc74b8484e3600afc0bfc062d49cf6e16e0443c8b1b43265ed33d25bbfb839","5a46bea8242440dda013158a2acdbd80f72b322ce992a9cf9a45d19f0fb9f02e","89bbf3f3c4fb8cb5dac6a245df849007f1f266e3529365950002ebffc9146e09","b738b68f6407caebbe9aa707a6aeb47504fdb03dc43c74b4734122889bfb5bb6","69c3f74ead7ce82c4ea1f6494858568c51b440f7bed526798bc6e5167889aa1f","dff2adcee0c0842028a5e8b326c9501df948227325bf79c2dc157fd2e7f425e2","a3a6da2305a0454470ead2378bd54c996f7412ca080e6990e911f6bcd239022b","9f6c4ac4e741e60615174d875704deecad69fa574ca4ace1da083e93531c125f","07e6433819e4b967119a98646839079f16e294a58e89daf13da21454b164c6c6","8c879635468ef5987e68d76627a270393b344d684bec69d1239a3615bf5d268b","a6d40c49cce68d9e8377e4a3365202ee8d83ea5119b99b74c4ff92162f25f641","7e95f556264ece9c8fc09940d9118ea6e7993551ab1a3a693e8c54003ba436d9"]},{"profile":"small/single/free/short/roomy","macro":"03623bbd5f7f7b4d486d57858e1eafb4ceccede1f35319f22d26d479ed83f80e","n":24,"fail":0,"baseCost":1265,"macroCost":288,"receipts":["c7565ef0bc32227220ef73ce3b6902f9cffa8ca13c8d922826a0d1caa41662cb","817f9e5ae5704b5d97f3379728e94c0284ccb90d5e89824bf613544838ee6260","b792d381a0d463ea1afb5d2fab67b838d7c1598e4c94f6c84f596c47ab5fe4ff","e4df45801aece549ed013d6c6095089ffa402761f816b2ccb808b4343bb4bcc8","1919c3255ab7853a4051fd6994cda0dac35eda3fee4e55c6cffeb27fe6ca98a4","9edb058073a272d5ce6a5cecbc1c0a4e18d07866089957e9adab147fb57e6ed2","c0492ade2c279a0b5e5150c41c40663f100de4f5a86a0460d0cff987cca05174","40fb42badbdb964e6d78dd487b1ac1d54d14e67b857bd8bed1821aba0a0b0fc1","38a7ddf46e12f27733810488eb0a9ad50ec63d4b801053ac5ce62912c6733860","0bb4efe28ee8d75ffc9e3909577c7fc629298d82c18e59d7be15805347d45a75","600947a41b92a0a19c70093868bdf3126e02f102ca46ae942829072750fb286e","ebdd609489f9281729c401de75fd68c7852d03b0d5f60c3c9bde25882a655fd2","dcedb6a767723b11dd4abbd6ab23dee9740c578eec207f955ad94c9e0abb4e6e","46b3b74f192d16120f1855bc79651bc16855f528a869f543d01d6d7132183b37","dc32570065f4e95f7ef95a6171c7fa9175e36631316b000ed0087c93b99709cb","3ef04e5de5856ba06ee6635a5fca22030d747e06927e1a65e980ea717b900c45","c49cad8cbc9a9da24e775f620607c8b54916e37c1668b7fa1ecb8611e0e8ca2e","cf3503934f76484eb304871ec5ac22457b47249f8979b2d3b67eaabc65f4b942","39be92f9fdf1819d5ea88a277200bb0300b3bc75e9475e43cda656b05827fe95","b1453d15568b04ffee92ce9070cb2c9996df222b2d80a517250c17a6f235bdbc","1a5cb73e795e5867af9a07be6d32a99e8828a46875db51f321fdc605e7f2f8c5","28f1fda932c53faa1c058e99539b3dd32f848e215dd66a9150e92d8dc447140f","1f38ebfbee1ffcc014847ef3b96cf00818050c1a524fe8f5971a9959cc58f17a","f8b7da4c44fd5a73b183c8aa9aafc4b92d22ee074aab39eba04874986fe5ef3e"]},{"profile":"wide/single/guarded/long/roomy","macro":"03623bbd5f7f7b4d486d57858e1eafb4ceccede1f35319f22d26d479ed83f80e","n":12,"fail":0,"baseCost":552,"macroCost":96,"receipts":["33655d3ddf5ce90c564593ea525ecf89cc53b8911c13822184c95afd1610b49f","3ca8ff4c45630949a4588465b32e0a523352a24c40c830e85cb9faf6da4a054a","8162abd84a0ccc9485fc4970196f0bd8b5d18f6d81b73af8236a27a32956d0c6","d8380d8ec7b2a87afafc1310529a9978c2c9a8dd6318c58a9cec37edef2b6f0b","2053ea2ca2ff6a2318c61c63593300c76d514a40e68eea37a89fbf7825f14bfe","11e0112baef4506219fef0ecd3adc31306471c6ece15cef24e07add9cfd4ffc0","a0c7aea5488ecc68d08f1b9dc732f3098967751a181d24afc35a92ec05d96949","0c888916a18b433d6a8f2c3c81506364bb2b7738a67a84bdb32213b3dbc347bc","999a0e197e5d969996d4b46db0b244b1c387edab2c792089fcfedd00896aa5d4","e6b8d5a7421a2b8b916d326ecb48cd2d72f97c0b33d9bbcd63dbabfaa2c338a3","a753fedc44fc7f1b7015e0f0b0fa32ce0e92285b6f55d5328f52b0547c037029","e32062663efc996969af63feb92435c25aa9a6c83b90c717ed92828aaa56e7f7"]}]}};const api={hash:sha256,plan(q,mode){return mode==="adaptive"?R24.create(memory).request(q):R24.accountBase(q,W.astar)},oracle:W.exact,inspect:W.inspect};if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.SGCainPlan=api;})(globalThis);
