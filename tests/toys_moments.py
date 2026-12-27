"""One toy at six moments: python tests/toys_moments.py toy out.png 100,400,900,1500,2500,4000 [WxH]"""
import subprocess,sys,tempfile,threading,functools,http.server,shutil,base64
sys.path.insert(0,'.'); import config
toy,out,at=sys.argv[1:4]; size=(sys.argv[4] if len(sys.argv)>4 else '900x570').split('x'); d=tempfile.mkdtemp(); done=threading.Event()
page=("""<body><script type=module>
let msg=''; try { const { TOYS } = await import('/js/toys.js'); const W=%s,T=%s,at=[%s]; const big=document.createElement('canvas'); big.width=2*W*.75; big.height=Math.ceil(at.length/2)*T*.75; const b=big.getContext('2d');
const c=document.createElement('canvas'); c.width=W; c.height=T; const pen=c.getContext('2d',{willReadFrequently:true}), toy=TOYS['%s'].make(W,T); const t0=performance.now(); let k=0;
for(let f=1;f<=at[at.length-1];f++){ pen.setTransform(1,0,0,1,W/2,T/2); pen.clearRect(-W/2,-T/2,W,T); toy.frame(pen,.0167,{time:1000+f*16.7,shape:1,mouse:null}); if(at.includes(f)){ b.fillStyle='#1d1c1a'; b.fillRect((k%%2)*W*.75,Math.floor(k/2)*T*.75,W*.75,T*.75); b.drawImage(c,(k%%2)*W*.75,Math.floor(k/2)*T*.75,W*.75-4,T*.75-4); k++; } }
msg=((performance.now()-t0)/at[at.length-1]).toFixed(2)+' ms each'; await fetch('/pic',{method:'POST',body:big.toDataURL('image/jpeg',.86)}); } catch(e) { msg='ERR '+e.message+' '+(e.stack||'').slice(0,300); }
await fetch('/done?'+encodeURIComponent(msg)); </script>"""%(size[0],size[1],at,toy)).encode()
class H(http.server.SimpleHTTPRequestHandler):
    def do_POST(self):
        open(out,'wb').write(base64.b64decode(self.rfile.read(int(self.headers['Content-Length'])).split(b',')[1])); self.send_response(204); self.end_headers()
    def do_GET(self):
        if self.path.startswith('/done'): import urllib.parse; print(toy,urllib.parse.unquote(self.path[6:])); self.send_response(204); self.end_headers(); done.set(); return
        if self.path=='/t': self.send_response(200); self.send_header('Content-Type','text/html'); self.end_headers(); self.wfile.write(page)
        else: super().do_GET()
    def log_message(self,*a): pass
H.extensions_map={**H.extensions_map,'.js':'text/javascript'}
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory='ui')); threading.Thread(target=s.serve_forever,daemon=True).start()
e=subprocess.Popen([str(config.EDGE),'--headless=new','--no-first-run','--remote-debugging-port=0',f'--user-data-dir={d}',f'http://127.0.0.1:{s.server_port}/t'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
if not done.wait(50): print('NO ANSWER')
e.terminate(); e.wait(10); __import__('time').sleep(.5); shutil.rmtree(d,ignore_errors=True)
