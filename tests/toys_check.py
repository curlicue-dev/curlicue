"""Plays every toy for 25 seconds with a stand-in for the speakers: python tests/toys_check.py 0 (then 1, 2 and 3). Prints wrong numbers and errors."""
import subprocess,sys,tempfile,threading,functools,http.server,re,shutil
sys.path.insert(0,'.'); import config; from harness.sandbox import Unseen
d=tempfile.mkdtemp(); done=threading.Event()
page=b"""<body><script type=module>
const get=async(f)=>{ try { return await import(f); } catch(e) { await fetch('/done?'+encodeURIComponent('PROBLEMS: '+f+': '+e.message)); } }; const { TOYS }=await get('/js/toys.js'), { hurry }=await get('/js/toybox.js'), { sound, useContext }=await get('/js/sound.js'); const out=[]; let clock=0, sounds=0, bad=new Set(), now='';
const ok=(...v)=>{ for(const x of v) if(typeof x==='number'&&!isFinite(x)) bad.add(now+': number '+x); };
const param=()=>({ set value(v){ok(v);}, get value(){return 0;}, setValueAtTime:ok, linearRampToValueAtTime:ok, exponentialRampToValueAtTime:(v,t)=>{ok(v,t); if(v<=0) bad.add(now+': zero ramp');}, setTargetAtTime:ok, cancelScheduledValues:ok });
const node=()=>{ sounds++; return { frequency:param(), gain:param(), Q:param(), playbackRate:param(), pan:param(), threshold:param(), ratio:param(), connect(){}, start:ok, stop:ok }; };
useContext({ get currentTime(){return clock;}, state:'running', sampleRate:44100, destination:{}, createGain:node, createOscillator:node, createBufferSource:node, createBiquadFilter:node, createConvolver:node, createStereoPanner:node, createDynamicsCompressor:node, createBuffer:(c,n)=>({getChannelData:()=>new Float32Array(n)}), resume(){}, suspend(){} }); sound(true);
const names=Object.keys(TOYS).filter((_,i)=>i%4===%PART%), c=document.createElement('canvas'), pen=c.getContext('2d'); c.width=1000; c.height=600;
for(now of names){ sounds=0; const t0=performance.now(); let slow=0; try { const [w,t]=[1000,600], toy=TOYS[now].make(w,t); for(let f=0;f<1500;f++){ clock+=.0167; const m=f%400>220?{x:Math.sin(f*.05)*w*.4,y:Math.cos(f*.031)*t*.4,down:f%400>310}:null; if(f%130===125) toy.poke(Math.sin(f)*w*.4,Math.cos(f*3)*t*.4); pen.setTransform(1,0,0,1,w/2,t/2); pen.clearRect(-w/2,-t/2,w,t); if(f%5===0) hurry(toy,3,.0167,{time:clock*1000,shape:1,mouse:m}); toy.frame(pen,.0167,{time:clock*1000,shape:Math.min(1,f/900),mouse:m}); } } catch(e) { bad.add(now+': '+e.message); } out.push(now+' '+sounds+' '+((performance.now()-t0)/1500).toFixed(2)+'ms'); }
await fetch('/done?'+encodeURIComponent(out.join(' | ')+' || PROBLEMS: '+[...bad].join('; ')));
</script>"""
page=page.replace(b"%PART%",sys.argv[1].encode())
class H(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/done'): import urllib.parse; print(urllib.parse.unquote(self.path[6:])); self.send_response(204); self.end_headers(); done.set(); return
        if self.path=='/t': self.send_response(200); self.send_header('Content-Type','text/html'); self.end_headers(); self.wfile.write(page)
        else: super().do_GET()
    def log_message(self,*a): pass
H.extensions_map={**H.extensions_map,'.js':'text/javascript'}
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory='ui')); threading.Thread(target=s.serve_forever,daemon=True).start()
from pathlib import Path
import re, collections                                      # two toys with one key: the later one would silently replace the first
for key, times in collections.Counter(k for f in Path('ui/js').glob('*toys.js') for k in re.findall(r'^  (\w+): \{ name: "', f.read_text('utf-8'), re.M)).items():
    if times > 1: print('PROBLEMS: TWICE', key)
edge=Unseen([str(config.EDGE),'--headless=new','--no-first-run','--remote-debugging-port=0',f'--user-data-dir={d}',f'http://127.0.0.1:{s.server_port}/t'])
if not done.wait(80): print('NO ANSWER within 80 s')
edge.terminate(); edge.wait(10); __import__('time').sleep(.5); shutil.rmtree(d,ignore_errors=True)
