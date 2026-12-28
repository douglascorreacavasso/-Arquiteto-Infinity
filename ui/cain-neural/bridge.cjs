"use strict";
const fs=require("node:fs"),C=require("../cain-infinity-engine.js");
const {ReceiverNeural,digest}=require("./cain-r24/receiver-neural-v2.cjs");
const lab=require("./cain-r24/R17/motores/laboratory.js"),G=require("./cain-r24/R17/motores/grafo_aprendizado.js");
const x=JSON.parse(fs.readFileSync(0,"utf8")),features=["contract_valid","independent_review","deadline_headroom","work_headroom","capacity_headroom","critical_efficiency","complete_tasks","non_dispatch"];
if(!/^[a-f0-9]{64}$/.test(x.scope)||!Array.isArray(x.rounds)||x.rounds.length>24)throw Error("scope");
const ledger=new Map(),verify=e=>ledger.get(e.receipt)===digest({receiver:e.receiver,project:e.project,schema:e.schema,cycle:e.cycle,x:e.x,y:e.y});
const o={receiver:"infinity",project:x.scope,features,verify},seed=new ReceiverNeural(lab,o),rows=[],seen=new Set();
const g=new G("infinity-r24-"+x.scope,{tarefa:"verified-software-strategy",armazenamento:null});
for(const [cycle,round] of x.rounds.entries()){
 const b=round.brief;if(b.domain!=="software"||b.method!=="adaptive")throw Error("software simulation only");
 if(!Array.isArray(round.signatures)||round.signatures.length<1||round.signatures.length>3||new Set(round.signatures).size!==round.signatures.length)throw Error("signatures");
 // Regenerate from bounded brief, not caller-provided tasks or claims.
 const actual=C.generate(b);
 for(const sig of round.signatures){
  const c=actual.results.find(r=>r.signature===sig);
  if(!c||!C.validateReceipt(c)||c.dispatch!==false||!c.proof.reviewIndependent)throw Error("unverified receipt");
  const k=digest({brief:b,signature:sig});if(seen.has(k))continue;seen.add(k);
  const p=c.proof,desc=[1,1,1-p.makespan/b.deadline,1-p.total/b.workLimit,1-p.peak/b.parallel,p.criticalPath/p.makespan,c.schedule.length/c.tasks.length,1];
  const e={receiver:seed.receiver,project:seed.project,schema:seed.schema,cycle,x:desc,y:1};e.receipt=digest(e);ledger.set(e.receipt,e.receipt);rows.push(e);
  for(const [i,t] of c.plan.alternative.path.entries())g.registrar("step-"+i,t,"step-"+(i+1),true,1,null,k+"-"+i);
 }
}
const a=new ReceiverNeural(lab,{...o,saved:x.saved||null});
for(const e of rows)a.observe(e);
console.log(JSON.stringify({snapshot:a.export(),samples:a.receipts.length,initial_sha:a.initial_sha,neural_score:a.score(Array(8).fill(0)),training:false,graph:g.estatisticas()}));
