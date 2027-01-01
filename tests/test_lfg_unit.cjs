// v0.10.0 dungeon finder matching, run directly against the world-server code (node tests/test_lfg_unit.cjs)
const fs=require('fs'),path=require('path'),os=require('os');
let src=fs.readFileSync(path.join(__dirname,'..','server','src','index.js'),'utf8');
src=src.replace('import { DurableObject } from "cloudflare:workers";','class DurableObject{constructor(ctx,env){this.ctx=ctx;this.env=env}}').replace('import { BOSSES, LOOTIT } from "./bossloot.js";',fs.readFileSync(path.join(__dirname,'..','server','src','bossloot.js'),'utf8').replace(/export const/g,'const')).replace('import { QUESTS, ACHK } from "./progress.js";',fs.readFileSync(path.join(__dirname,'..','server','src','progress.js'),'utf8').replace(/export const/g,'const')).replace('export default {','const _def = {').replace('export class World','class World')+'\nmodule.exports={World};\n';
const tmp=path.join(os.tmpdir(),'jtr_srv_unit.cjs');fs.writeFileSync(tmp,src);
const {World}=require(tmp);
const ctx={storage:{get:async()=>undefined,put:async()=>{}},blockConcurrencyWhile:f=>f(),getWebSockets:()=>[]};
const w=new World(ctx,{});
const sent=[];w.to=(u,m)=>sent.push([u,m]);w.sys=(u,m)=>sent.push([u,{t:'sys',m}]);w.name=u=>u;
const origTO=setTimeout;global.setTimeout=()=>0;
let n=0;const add=(m,roles,ds=['Cinder Hollow'],hx=0)=>{const id='q'+(++n);const e={id,m,roles,ds,hx,t:n,pid:null,prop:null};w.lfg.set(id,e);m.forEach(u=>w.lfgOf.set(u,id));return e};
const props=()=>[...w.props.values()];
let ok=0,bad=0;const chk=(name,c)=>{c?ok++:bad++;console.log((c?'PASS ':'FAIL ')+name)};
// 1: three solo players with matching roles
add(['A'],{A:['dps']});add(['B'],{B:['tank']});w.lfgFind();chk('two players do not make a group',props().length===0);
add(['C'],{C:['heal','dps']});w.lfgFind();
let P=props()[0];chk('tank+healer+damage make a group',P&&P.as.A==='dps'&&P.as.B==='tank'&&P.as.C==='heal');
// 2: role flexibility and order
w.props.clear();w.lfg.clear();w.lfgOf.clear();
add(['D'],{D:['tank','heal']});add(['E'],{E:['tank']});add(['F'],{F:['dps']});w.lfgFind();
P=props()[0];chk('a flexible player takes the role still needed',P&&P.as.D==='heal'&&P.as.E==='tank');
// 3: two damage + tank cannot group; a healer later completes with one of the damage
w.props.clear();w.lfg.clear();w.lfgOf.clear();
add(['G'],{G:['dps']});add(['H'],{H:['dps']});add(['I'],{I:['tank']});w.lfgFind();chk('no healer: no group',props().length===0);
add(['J'],{J:['heal']});w.lfgFind();P=props()[0];chk('the oldest damage dealer gets the spot',P&&'G' in P.as&&!('H' in P.as)&&'I' in P.as&&'J' in P.as);
// 4: premade of two plus a solo; different dungeon and difficulty do not mix
w.props.clear();w.lfg.clear();w.lfgOf.clear();
add(['K','L'],{K:['tank'],L:['dps']});add(['M'],{M:['heal']},['Rimeheart Caves']);add(['N'],{N:['heal']},['Cinder Hollow'],1);w.lfgFind();chk('different dungeon or difficulty: no group',props().length===0);
add(['O'],{O:['heal']},['Rimeheart Caves','Cinder Hollow']);w.lfgFind();P=props()[0];chk('a party of two is completed by a matching solo player',P&&P.d==='Cinder Hollow'&&P.as.O==='heal'&&P.as.K==='tank'&&P.es.length===2);
// 5: decline: the decliner leaves the queue, others keep their place
const others=P.es.slice();w.lfgDecide(P.id,false,'O');chk('a decliner leaves the queue',!w.lfgOf.has('O'));chk('the others stay queued',w.lfg.has(others[0])&&!w.lfg.get(others[0]).prop);
// 6: accept all -> one party with roles and difficulty
w.props.clear();w.lfg.clear();w.lfgOf.clear();sent.length=0;
add(['P1'],{P1:['tank']},['Cinder Hollow'],1);add(['P2'],{P2:['heal']},['Cinder Hollow'],1);add(['P3'],{P3:['dps']},['Cinder Hollow'],1);w.lfgFind();P=props()[0];
for(const u of ['P1','P2','P3'])P.acc[u]=1;w.lfgDecide(P.id);
const pp=w.partyOf('P1');chk('everyone accepted: one party, tank leads, heroic, roles set',pp&&pp.m.length===3&&pp.leader==='P1'&&pp.hx===1&&pp.roles.P2==='heal');
chk('everyone is sent into the dungeon',sent.filter(([u,m])=>m.t==='lfggo').length===3&&w.lfg.size===0);
// 7: time-out: the one who did not answer leaves
w.props.clear();w.lfg.clear();w.lfgOf.clear();
add(['Q1'],{Q1:['tank']});add(['Q2'],{Q2:['heal']});add(['Q3'],{Q3:['dps']});w.lfgFind();P=props()[0];P.acc.Q1=1;P.acc.Q2=1;w.lfgDecide(P.id,true);
chk('after the time-out the silent player leaves and the others stay',!w.lfgOf.has('Q3')&&w.lfgOf.has('Q1')&&w.lfgOf.has('Q2'));
console.log(`\n${ok}/${ok+bad} passed`);process.exit(bad?1:0);
