// Offline only. Inject tests into a temporary copy, isolating storage from real players.
const fs=require('node:fs'),path=require('node:path');
const three=process.env.JTR_THREE||path.join(__dirname,'node_modules/three/build/three.min.js');
if(!fs.existsSync(three))throw Error('Set JTR_THREE to Three.js r128 (three.min.js).');
const html=fs.readFileSync(path.join(__dirname,'../index.html'),'utf8')
 .replace(/<script src="https:.*?three.min.js"><\/script>/,'<script src="three.min.js"></script>')
 .replace(/<script src="https:.*?supabase.*?<\/script>/,'')
 .replace(/<link[^>]*https:[^>]*>/g,'').replace(/@import .*?;/g,'')
 .replace('<head>','<head><script>window.onerror=(m,s,l)=>document.title="FAIL "+m+" at "+l;</script>');
function run(){
 const ok=(value,name)=>{if(!value)throw Error(name);passed.push(name)},passed=[];
 playOffline();pick='warrior';creatorUI();
 ok($('#cinfo').textContent.includes('Lv 5 Shield Wall'),'unlock levels');
 const before=newState('Tester','warrior');
 before.v=13;before.eq.weapon='rime_blade#sample.r4.b';before.bank['rime_staff#sample.r4.b']=1;
 const upgraded=migrate(before);
 ok(upgraded.col.rime_blade&&upgraded.col.rime_staff,'legacy collection migration');
 start(newState('TestHero','warrior'));
 barFit();const btn=$('#bar .ab[aria-label^="Strike"]'),r=btn.getBoundingClientRect();
 ok(btn.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)),'Strike hit target at '+innerWidth+'x'+innerHeight);
 tutStart(1);openPanel('quests');ok(getComputedStyle($('#tut')).display==='none','tutorial hidden in journal');closePanel();
 $('#wbbar').hidden=false;$('#wbbar').textContent='World boss';
 ok($('#tut').getBoundingClientRect().top>=$('#wbbar').getBoundingClientRect().bottom,'boss and tutorial separate');
 acceptQuest('q1');save();const saved=loadSave();
 ok(saved.q.q1&&saved.cls==='warrior','offline persistence');
 const weapon='rime_blade#sample.r4.b';invAdd(weapon,1);invAdd(weapon,-1);S.eq.weapon=weapon;
 ok(S.col.rime_blade,'permanent collection');
 S.eq.weapon=null;
 travel(2200,6);const group=mons.filter(q=>q.d.boss&&!q.off&&dunAt(q.x).dx===2200);
 ok(group.length===3,'three goblin bosses');
 const first=RUN.id;dunCP(group[0]);ok(DCP&&DCP.run===first,'checkpoint keyed to run');
 for(const q of group)killMon(q);
 ok(RUN.done&&S.gold===saved.gold+270&&S.wkN===1,'weekly first clear');
 runCheck(group[2]);ok(S.gold===saved.gold+270,'one payout');
 travel(0,6);travel(2200,6);ok(!DCP&&RUN.id!==first&&group.every(q=>!q.dead),'fresh dungeon resets');
 for(const q of group){q.dead=true;runCheck(q)}
 ok(S.gold===saved.gold+360&&S.wkN===1,'repeat clear');
 travel(0,6);travel(1400,6);
 PARTY.m=[{id:myId()},{id:'absent'},{id:'absent2'}];
 const bosses=mons.filter(q=>q.d.boss&&!q.off&&dunAt(q.x).dx===1400);
 for(const q of bosses){q.dead=true;noteParticipants(q,[myId()]);runCheck(q)}
 ok(RUN.done&&!S.gach?.['The Sunken Temple'],'absent party members excluded');
 travel(0,6);travel(1400,6);
 for(const q of bosses){q.dead=true;noteParticipants(q,[myId(),'p2','p3']);runCheck(q)}
 ok(S.gach['The Sunken Temple'],'eligible group counts');
 ok($('#cinfo').textContent.includes('Guardian'),'spec names');
 ok(LVCAP===60,'cap unchanged');
 document.title='PASS '+passed.length+' '+innerWidth+'x'+innerHeight;
}
const at=html.lastIndexOf('requestAnimationFrame(frame);');if(at<0)throw Error('Missing entrypoint');
const testPage=html.slice(0,at)+'try{('+run.toString()+')()}catch(e){document.title="FAIL "+e.stack}'+html.slice(at+'requestAnimationFrame(frame);'.length);
{
 const http=require('node:http');
 http.createServer((req,res)=>{
  if(req.url==='/three.min.js'){res.setHeader('Content-Type','text/javascript');return res.end(fs.readFileSync(three))}
  res.setHeader('Content-Type','text/html; charset=utf-8');
  if(req.url==='/case')return res.end(testPage);
  res.end('<body style="margin:0">'+[1280,1366,1440,1024].map((w,i)=>'<h3></h3><iframe style="border:0" width="'+w+'" height="'+[720,768,900,700][i]+'" src="/case" onload="this.previousSibling.textContent=this.contentDocument.title"></iframe>').join('')+'</body>');
 }).listen(8768,'127.0.0.1',()=>console.log('Open http://127.0.0.1:8768/'));
 return;
}
