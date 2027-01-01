# v0.16.0 Phase 10 part 2: runs the load test against a fresh local world server and records the world server's memory
# and CPU while it runs.  python3 tests/load/run_load.py 20:300 50:300 100:300   (players:seconds, one run each)
#                         python3 tests/load/run_load.py --soak 20:28800         (an eight-hour stability run)
import sys,os,json,subprocess,time,threading
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
from mp import start_server
HERE=os.path.dirname(os.path.abspath(__file__))
TCK=os.sysconf('SC_CLK_TCK')
def pids(pat):
  return [int(x) for x in subprocess.run(f"pgrep -f '{pat}'",shell=True,capture_output=True,text=True).stdout.split()]
def cpu_ticks(pid):
  try:
    f=open(f'/proc/{pid}/stat').read().rsplit(')',1)[1].split();return int(f[11])+int(f[12])
  except Exception: return 0
def rss(pid):
  try:
    for l in open(f'/proc/{pid}/status'):
      if l.startswith('VmRSS'):return int(l.split()[1])//1024
  except Exception: return None
def workerd():
  p=pids('workerd serve');return (rss(p[0]) if p else None,None)
def run(n,secs,churn,out,spread='hubs',soak=False):
  subprocess.run('rm -rf /tmp/wtest/state',shell=True)
  if soak:   # long runs: Cloudflare's runtime directly, without the development tool and its debugger (see world.capnp)
    import urllib.request
    subprocess.run("mkdir -p /tmp/wtest/state/do; pkill -f '[w]rangler dev'; pkill -f '[w]orkerd serve'; sleep 1",shell=True)
    subprocess.Popen(['/tmp/wtest/node_modules/@cloudflare/workerd-linux-64/bin/workerd','serve',os.path.join(HERE,'world.capnp')],stdout=open('/tmp/wtest/serve.log','w'),stderr=subprocess.STDOUT)
    for _ in range(30):
      time.sleep(1)
      try: urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:8787/health',timeout=3).read();break
      except Exception: pass
    else: print('server did not start',open('/tmp/wtest/serve.log').read()[-600:]);sys.exit(2)
  elif not start_server(): print('wrangler failed');sys.exit(2)
  time.sleep(3);samples=[];stop=[False]
  def watch():
    last={}
    while not stop[0]:
      W=pids('workerd serve');B=pids('bots.mjs');now=time.time();cur={'w':sum(cpu_ticks(x) for x in W),'b':sum(cpu_ticks(x) for x in B),'t':now}
      if last:
        dt=now-last['t'];samples.append({'t':round(now-t0),'rss_mb':rss(W[0]) if W else None,'server_cpu_pct':round(100*(cur['w']-last['w'])/TCK/dt),'bots_cpu_pct':round(100*(cur['b']-last['b'])/TCK/dt)})
      last=cur;time.sleep(60 if soak else 15)
  t0=time.time();th=threading.Thread(target=watch,daemon=True);th.start()
  r=subprocess.run(['node',os.path.join(HERE,'bots.mjs'),'--n',str(n),'--secs',str(secs),'--churn',str(churn),'--out',out,'--spread',spread]+(['--soak','1'] if soak else []),capture_output=True,text=True,timeout=secs+(86400 if soak else 900))
  stop[0]=True;th.join(timeout=20)
  res=json.load(open(out)) if os.path.exists(out) else {'error':r.stdout[-500:]+r.stderr[-500:]}
  res['server_samples']=samples
  sc=[x['server_cpu_pct'] for x in samples[1:-1]] or [0];bc=[x['bots_cpu_pct'] for x in samples[1:-1]] or [0]
  res['cpu_pct_of_one_core']={'server_avg':round(sum(sc)/len(sc)),'server_max':max(sc),'bots_avg':round(sum(bc)/len(bc)),'bots_max':max(bc)}
  mem=[s['rss_mb'] for s in samples if s['rss_mb']];res['server_rss_mb']={'start':mem[0] if mem else None,'max':max(mem) if mem else None,'end':mem[-1] if mem else None}
  json.dump(res,open(out,'w'),indent=1)
  subprocess.run("pkill -f 'wrangler dev'; pkill -f workerd",shell=True)
  return res
if __name__=='__main__':
  soak='--soak' in sys.argv;args=[a for a in sys.argv[1:] if a!='--soak']
  for a in args:
    parts=a.split(':');n,secs=int(parts[0]),int(parts[1]);spread=parts[2] if len(parts)>2 else 'hubs'
    out=f"/tmp/load_{'soak_' if soak else ''}{n}_{spread}.json"
    if os.path.exists(out): os.remove(out)
    r=run(n,secs,0.02 if soak else 0.05,out,spread,soak)
    print(json.dumps({k:r.get(k) for k in ('players','connected','rtt_ms','duplicate_after_ack','items_lost_or_made','gold_unaccounted','parties','raid','trades','market','closes','server_rss_mb','cpu_pct_of_one_core','errors')}),flush=True)
