import sys as _shell_sys, types as _shell_types
_shell_mod=_shell_types.ModuleType('shell_window')
_shell_sys.modules['shell_window']=_shell_mod
exec('"""Generic Windows desktop chrome for pywebview. No application operations."""\nimport ctypes\nimport os\nfrom pathlib import Path\nimport threading\n\nWINDOW_JS=r"""\n(()=>{if(document.querySelector(\'#desktop-shell-controls\'))return true;\nconst h=document.querySelector(\'header.barra,header\')||document.body;\nconst c=document.createElement(\'span\');c.id=\'desktop-shell-controls\';c.role=\'group\';c.setAttribute(\'aria-label\',\'Controles da janela\');\nconst s=document.createElement(\'style\');s.textContent=\'#desktop-shell-controls{display:inline-flex;align-items:center;gap:4px;margin-left:auto;flex-shrink:0;z-index:9999;color:inherit;float:right}#desktop-shell-controls button{width:36px;height:30px;border:1px solid currentColor;border-radius:8px;background:transparent;color:inherit;font:16px system-ui;cursor:pointer;padding:0}#desktop-shell-controls button:hover{background:rgba(128,160,190,.22)}#desktop-shell-controls button:last-child:hover{background:#a93752;color:white}#desktop-shell-controls button:focus-visible{outline:2px solid #87baf8}.desktop-shell-drag{min-width:36px;min-height:28px;cursor:grab;display:inline-block}.desktop-shell-fallback{position:fixed;top:12px;right:12px;background:rgba(12,28,48,.88);padding:3px;border-radius:8px;color:white}\';\ndocument.head.append(s);if(h===document.body)c.className=\'desktop-shell-fallback\';const d=document.createElement(\'span\');d.className=\'desktop-shell-drag\';d.title=\'Arrastar janela\';d.onpointerdown=e=>{if(e.button===0)window.pywebview.api.shell_action(\'drag\')};d.ondblclick=()=>window.pywebview.api.shell_action(\'max\');c.append(d);\nfor(const [x,label,glyph] of [[\'min\',\'Minimizar\',\'−\'],[\'max\',\'Maximizar ou restaurar\',\'□\'],[\'close\',\'Fechar\',\'×\']]){const b=document.createElement(\'button\');b.type=\'button\';b.dataset.action=x;b.setAttribute(\'aria-label\',label);b.title=label;b.textContent=glyph;b.onclick=()=>window.pywebview.api.shell_action(x);c.append(b)}\nh.append(c);const reconcile=()=>{if(h===document.body||getComputedStyle(h).display===\'none\'){if(c.parentElement!==document.body)document.body.append(c);c.classList.add(\'desktop-shell-fallback\')}else{if(c.parentElement!==h)h.append(c);c.classList.remove(\'desktop-shell-fallback\')}};new MutationObserver(reconcile).observe(document.documentElement,{attributes:true,attributeFilter:[\'class\',\'style\']});reconcile();document.addEventListener(\'keydown\',e=>{if(e.altKey&&e.code===\'Space\'){e.preventDefault();c.querySelector(\'button\').focus()}});return true})()\n"""\n\ndef options():\n    return dict(frameless=True,easy_drag=False,shadow=False) if os.name=="nt" else {}\n\nclass Shell:\n    def __init__(self,window):\n        self.window=window; self.ready=threading.Event();self.error=None;self.native=None\n        self._resize_start=None\n        self._prepare_lock=threading.Lock()\n        if os.name!="nt": return\n        window.expose(self.shell_action)\n        window.events.shown += self._shown\n        window.events.loaded += self._loaded\n\n    def _ui(self,fn):\n        from System import Action\n        n=self.window.native\n        if n.InvokeRequired:n.Invoke(Action(fn))\n        else:fn()\n\n    def _shown(self,*_):\n        with self._prepare_lock:\n            if self.ready.is_set():return\n            try:\n                self.native=self.window.native\n                self._ui(self._setup)\n            except Exception as e:\n                self.error=repr(e)\n                try:\n                    from System.Windows.Forms import FormBorderStyle\n                    self._ui(lambda: setattr(self.window.native,"FormBorderStyle",FormBorderStyle.Sizable))\n                except Exception:pass\n            finally:self.ready.set()\n\n    def _setup(self):\n        from System.Windows.Forms import FormWindowState,Padding,Screen,MouseButtons,Cursors\n        from System.Drawing import Region,Rectangle,ColorTranslator\n        n=self.native\n        n.BackColor=ColorTranslator.FromHtml(self.window.background_color)\n        n.MaximizedBounds=Screen.FromHandle(n.Handle).WorkingArea\n        n.KeyPreview=True\n        # Use a 7 px client border, not a Windows title bar.\n        def shape(*_):\n            prev=n.Region\n            if n.WindowState==FormWindowState.Maximized:\n                n.Padding=Padding(0);n.Region=None\n            elif n.WindowState==FormWindowState.Normal:\n                n.Padding=Padding(7)\n                gdi=ctypes.windll.gdi32\n                gdi.CreateRoundRectRgn.restype=ctypes.c_void_p\n                gdi.DeleteObject.argtypes=[ctypes.c_void_p]\n                hrgn=gdi.CreateRoundRectRgn(0,0,n.Width+1,n.Height+1,18,18)\n                if hrgn:\n                    from System import IntPtr,Int64\n                    n.Region=Region.FromHrgn(IntPtr(Int64(ctypes.c_ssize_t(hrgn).value)));gdi.DeleteObject(hrgn)\n            if prev is not None and prev != n.Region:prev.Dispose()\n        self.shape=shape\n        def edge(x,y):\n            return (-1 if x<7 else 1 if x>=n.ClientSize.Width-7 else 0,-1 if y<7 else 1 if y>=n.ClientSize.Height-7 else 0)\n        self.edge=edge\n        def calculate(bounds,dx,dy,ex,ey):\n            # Preserve the opposite edges, honor minimum size.\n            l,t,w,h=bounds\n            nw=max(n.MinimumSize.Width,w+ex*dx) if ex else w\n            nh=max(n.MinimumSize.Height,h+ey*dy) if ey else h\n            return(l+w-nw if ex<0 else l,t+h-nh if ey<0 else t,nw,nh)\n        self.resize_bounds=calculate\n        def down(_,e):\n            if e.Button!=MouseButtons.Left or n.WindowState!=FormWindowState.Normal:return\n            ex,ey=edge(e.X,e.Y)\n            if ex or ey:\n                q=n.MousePosition;b=n.Bounds;self._resize_start=(q.X,q.Y,(b.X,b.Y,b.Width,b.Height),ex,ey);n.Capture=True\n        def move(_,e):\n            if self._resize_start:\n                x,y,b,ex,ey=self._resize_start;q=n.MousePosition\n                n.Bounds=Rectangle(*calculate(b,q.X-x,q.Y-y,ex,ey))\n            else:\n                ex,ey=edge(e.X,e.Y)\n                n.Cursor=Cursors.SizeNWSE if ex*ey>0 else Cursors.SizeNESW if ex*ey<0 else Cursors.SizeWE if ex else Cursors.SizeNS if ey else Cursors.Default\n        def up(*_):self._resize_start=None;n.Capture=False\n        n.Resize+=shape;n.MouseDown+=down;n.MouseMove+=move;n.MouseUp+=up;n.MouseCaptureChanged+=lambda *_: setattr(self,"_resize_start",None) if not n.Capture else None\n        self._events=(shape,down,move,up)\n        shape()\n\n    def _loaded(self,*_):\n        if os.name=="nt":\n            if not self.ready.is_set():self._shown()\n            if self.error:raise RuntimeError(self.error)\n            self.window.evaluate_js(WINDOW_JS)\n\n    def shell_action(self,action):\n        if action not in ("min","max","close","drag"):return False\n        if not self.ready.wait(5) or self.error:return False\n        if action=="close":self.window.destroy();return True\n        if action=="min":self.window.minimize();return True\n        if action=="max":\n            from System.Windows.Forms import FormWindowState,Screen\n            def toggle():\n                n=self.native\n                if n.WindowState==FormWindowState.Maximized:n.WindowState=FormWindowState.Normal\n                else:n.MaximizedBounds=Screen.FromHandle(n.Handle).WorkingArea;n.WindowState=FormWindowState.Maximized\n            self._ui(toggle);return True\n        if action=="drag":\n            # Let Windows move the frameless form; no arbitrary input/coordinates.\n            def drag():\n                u=ctypes.windll.user32\n                u.SendMessageW.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_size_t,ctypes.c_ssize_t]\n                u.ReleaseCapture();u.SendMessageW(self.native.Handle.ToInt64(),0xA1,2,0)\n            self._ui(drag);return True\n\ndef attach(window):\n    return Shell(window)\n',_shell_mod.__dict__)
if len(_shell_sys.argv)==3 and _shell_sys.argv[1]=='--shell-qa':
    exec('import json,os,time,sys\nfrom pathlib import Path\nimport webview\nfrom shell_window import options,attach\nout=Path(sys.argv[2])\nhtml=\'<!doctype html><html><head><meta charset="utf-8"></head><body style="background:#152237;color:white"><style>html.foco header.barra{display:none!important}header{display:flex;flex-wrap:wrap;align-items:center;gap:8px}header a{color:white}</style><header class="barra" style="display:flex"><h1>Fixture sintética</h1><nav><a id="menu" href="#menu">Menu original</a></nav><button id="visual">Visual</button></header><button id="original">Controle original</button></body></html>\'\nwin=webview.create_window("QA da janela",html=html,width=850,height=650,min_size=(600,450),background_color="#152237",**options())\nshell=attach(win)\ndef qa():\n try:\n  if not shell.ready.wait(12):raise RuntimeError("shown timeout")\n  if shell.error:raise RuntimeError(shell.error)\n  win.events.loaded.wait(12)\n  for i in range(50):\n   if win.evaluate_js("Boolean(document.querySelector(\'#desktop-shell-controls\'))"):break\n   time.sleep(.1)\n  result={}\n  result[\'dom\']=win.evaluate_js("document.querySelectorAll(\'#desktop-shell-controls button\').length===3&&!!document.querySelector(\'#original\')")\n  result[\'aria\']=win.evaluate_js("[...document.querySelectorAll(\'#desktop-shell-controls button\')].every(x=>x.getAttribute(\'aria-label\'))")\n  win.evaluate_js("document.documentElement.classList.add(\'foco\')");time.sleep(.25)\n  result[\'focusFallback\']=win.evaluate_js("document.querySelector(\'#desktop-shell-controls\').parentElement===document.body&&getComputedStyle(document.querySelector(\'#desktop-shell-controls\')).display!==\'none\'")\n  win.evaluate_js("document.documentElement.classList.remove(\'foco\')");time.sleep(.25)\n  result[\'menuPreserved\']=win.evaluate_js("document.querySelector(\'#desktop-shell-controls\').parentElement===document.querySelector(\'header.barra\')&&!!document.querySelector(\'#menu\')&&!!document.querySelector(\'#visual\')")\n  result[\'dragBinding\']=win.evaluate_js("typeof document.querySelector(\'.desktop-shell-drag\').onpointerdown===\'function\'")\n  def geometry():\n   n=shell.native\n   import ctypes\n   from System.Windows.Forms import Screen\n   result[\'frameless\']=(ctypes.windll.user32.GetWindowLongW(ctypes.c_void_p(n.Handle.ToInt64()),-16)&0x00C00000)==0\n   result[\'round\']=n.Region is not None and not n.Region.IsVisible(0,0) and n.Region.IsVisible(n.Width//2,n.Height//2)\n   result[\'resizeEdges\']=shell.edge(1,1)==(-1,-1) and shell.edge(n.ClientSize.Width-1,n.ClientSize.Height-1)==(1,1)\n   result[\'resizeBounds\']=shell.resize_bounds((100,100,850,650),-100,-100,-1,-1)==(0,0,950,750)\n  shell._ui(geometry)\n  win.evaluate_js("document.querySelector(\'[data-action=max]\').click()");time.sleep(.4)\n  def maxcheck():\n   from System.Windows.Forms import FormWindowState,Screen\n   n=shell.native;result[\'max\']=n.WindowState==FormWindowState.Maximized and n.Region is None\n   result[\'workarea\']=Screen.FromHandle(n.Handle).WorkingArea.Contains(n.Bounds)\n  shell._ui(maxcheck)\n  win.evaluate_js("document.querySelector(\'[data-action=max]\').click()");time.sleep(.4)\n  def restorecheck():\n   from System.Windows.Forms import FormWindowState\n   n=shell.native;result[\'restore\']=n.WindowState==FormWindowState.Normal and n.Region is not None\n  shell._ui(restorecheck)\n  win.evaluate_js("document.dispatchEvent(new KeyboardEvent(\'keydown\',{key:\' \',code:\'Space\',altKey:true,bubbles:true}));")\n  result[\'keyboard\']=win.evaluate_js("document.activeElement.dataset.action===\'min\'")\n  win.evaluate_js("document.querySelector(\'[data-action=min]\').click()");time.sleep(.4)\n  def mincheck():\n   from System.Windows.Forms import FormWindowState\n   result[\'min\']=shell.native.WindowState==FormWindowState.Minimized\n  shell._ui(mincheck);win.restore();time.sleep(.2)\n  # Native window only; no desktop rails or app data.\n  def screenshot():\n   from System.Drawing import Bitmap,Graphics\n   b=Bitmap(shell.native.Width,shell.native.Height);g=Graphics.FromImage(b);dc=g.GetHdc()\n   try:\n    import ctypes\n    ctypes.windll.user32.PrintWindow(ctypes.c_void_p(shell.native.Handle.ToInt64()),ctypes.c_void_p(dc.ToInt64()),2)\n   finally:g.ReleaseHdc(dc);g.Dispose()\n   b.Save(str(out)+\'.png\');b.Dispose()\n  shell._ui(screenshot)\n  out.write_text(json.dumps(result),encoding=\'utf-8\')\n  win.evaluate_js("document.querySelector(\'[data-action=close]\').click()")\n except Exception as e:\n  import traceback\n  out.write_text(traceback.format_exc(),encoding=\'utf-8\');win.destroy()\nwebview.start(qa,gui=\'edgechromium\',private_mode=True)\n',{'__name__':'__main__'})
    _shell_sys.exit(0)
import os, sys, threading, json, secrets, webbrowser, sqlite3, subprocess, tempfile
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
from engine import Engine, ProviderError, github_repo
from deliveries import create_delivery
from database_backup import create_backup
from release_manifest import verify_assets
BASE=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
DATA=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'ArquitetoInfinity'; DATA.mkdir(parents=True,exist_ok=True)
# Prevent simultaneous processes from recovering or writing the same database.
lockfile=open(DATA/'instance.lock','a+b')
lockfile.seek(0); lockfile.write(b'0'); lockfile.flush(); lockfile.seek(0)
try:
    if os.name=='nt':
        import msvcrt
        msvcrt.locking(lockfile.fileno(),msvcrt.LK_NBLCK,1)
    else:
        import fcntl
        fcntl.flock(lockfile.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
except OSError:
    print('Arquiteto Infinity já está aberto. Feche a instância anterior.'); sys.exit(1)
# Keep the installer from replacing files while the program is open.
if os.name=='nt':
    import ctypes
    _kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    _kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
    _kernel.CreateMutexW.restype=ctypes.c_void_p
    _app_mutex=_kernel.CreateMutexW(None,False,r'Local\ArquitetoInfinity.App')
    if not _app_mutex: raise OSError('Falha ao registrar instância Windows')
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('DouglasCavasso.ArquitetoInfinity')
engine=Engine(DATA/'infinity.sqlite3'); token=secrets.token_urlsafe(32)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,data,typ='application/json; charset=utf-8',status=200,extra=None):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        for k,v in (extra or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(data)
    def authorized(self): return self.headers.get('X-Infinity-Token')==token
    def do_GET(self):
        path=urlsplit(self.path).path; q=parse_qs(urlsplit(self.path).query)
        if path in ('/','/style.css','/app.js'):
            f={'/':'index.html','/style.css':'style.css','/app.js':'app.js'}[path]; self.send((BASE/'ui'/f).read_bytes(),{'/':'text/html; charset=utf-8','/style.css':'text/css','/app.js':'application/javascript'}[path]); return
        if not self.authorized(): self.send({'error':'Acesso negado'},status=403); return
        try:
            if path=='/api/projects': result=engine.projects()
            elif path=='/api/queue': result=engine.queue_status()
            elif path=='/api/final-report': result=engine.final_report(int(q['id'][0]))
            elif path=='/api/feedback-image':
                mime,raw=engine.feedback_image(int(q['id'][0]),int(q['feedback'][0])); self.send(raw,mime); return
            elif path=='/api/detail': result=engine.detail(int(q['id'][0]))
            elif path=='/api/preflight': result=engine.preflight(int(q['id'][0]))
            elif path=='/api/roles': result=engine.role_board(int(q['id'][0]))
            elif path=='/api/resources': result=engine.resources()
            elif path=='/api/history': result=engine.history(int(q['id'][0]),q.get('role',[''])[0],q.get('query',[''])[0],q.get('status',['all'])[0],int(q['before'][0]) if 'before' in q else None,int(q.get('limit',['30'])[0]))
            elif path=='/api/providers': result=engine.provider_status()
            elif path=='/api/ollama': result=engine.providers.discover_local(q.get('endpoint',[''])[0])
            elif path=='/api/export': self.send(engine.export(int(q['id'][0])).encode(),'text/markdown; charset=utf-8',extra={'Content-Disposition':'attachment; filename="relatorio.md"'}); return
            else: self.send({'error':'Rota inexistente'},status=404); return
            self.send(result)
        except (ValueError,KeyError,ProviderError) as e: self.send({'error':str(e)},status=400)
    def do_POST(self):
        if not self.authorized(): self.send({'error':'Acesso negado'},status=403); return
        try:
            size=int(self.headers.get('Content-Length','0'))
            route=urlsplit(self.path).path
            if not 0<size<=(6000000 if route=='/api/feedback' else 100000): raise ValueError('Tamanho inválido')
            d=json.loads(self.rfile.read(size)); path=urlsplit(self.path).path
            if path=='/api/create': result={'id':engine.create(d['name'],d['goal'],int(d['target']),bool(d.get('remote',False)),d.get('team','basico'),d.get('auto_retries',0),d.get('call_limit',0),d.get('repo_url',''))}
            elif path=='/api/delete-project': result=engine.delete_project(d['id'],d['confirmation'])
            elif path=='/api/edit-goal': result=engine.edit_goal(int(d['id']),d['goal'],d['expected_revision'])
            elif path=='/api/source-import': result=engine.import_source(int(d['id']),d['folder'],d['paths'],d.get('remote_share',False))
            elif path=='/api/source-clear': engine.clear_source(int(d['id'])); result={'ok':True}
            elif path=='/api/repo': engine.set_repo(int(d['id']),d.get('url','')); result={'ok':True}
            elif path=='/api/help-link':
                links={'kimi':'https://platform.kimi.ai/console/api-keys','mistral':'https://console.mistral.ai/api-keys','nvidia':'https://build.nvidia.com','sambanova':'https://cloud.sambanova.ai','ollamacloud':'https://ollama.com/settings/keys','groq':'https://console.groq.com/keys','openrouter':'https://openrouter.ai/keys','kilo':'https://app.kilo.ai','requesty':'https://www.requesty.ai','zai':'https://z.ai','openai':'https://platform.openai.com/api-keys','openai-models':'https://platform.openai.com/docs/models','gemini':'https://aistudio.google.com/apikey','gemini-models':'https://ai.google.dev/gemini-api/docs/models','claude':'https://platform.claude.com/settings/keys','claude-models':'https://platform.claude.com/docs/en/about-claude/models/overview','github':'https://github.com/settings/personal-access-tokens/new','ollama':'https://ollama.com/download'}
                url=links.get(d.get('kind'))
                if d.get('kind')=='project-repo': url=github_repo(engine.detail(int(d['id']))['project']['repo_url'])
                if not url: raise ValueError('Link não disponível')
                webbrowser.open(url); result={'ok':True}
            elif path=='/api/model-position': engine.set_model_position(int(d['id']),d['key'],d['x'],d['y']); result={'ok':True}
            elif path=='/api/feedback': result=engine.send_feedback(int(d['id']),d['body'],d.get('extra_cycles',0),d.get('image'),d.get('until_review',False))
            elif path=='/api/queue-start': result=engine.start_many(d['ids'])
            elif path=='/api/queue-pause': result=engine.pause_many(d['ids'])
            elif path=='/api/queue-priority': engine.set_queue_priority(int(d['id']),d['priority']); result={'ok':True}
            elif path=='/api/start': engine.start(int(d['id'])); result={'ok':True}
            elif path=='/api/archive-recall': engine.set_archive_recall(int(d['id']),d['enabled']); result={'ok':True}
            elif path=='/api/parallel-experts': engine.set_parallel_experts(int(d['id']),d['enabled']); result={'ok':True}
            elif path=='/api/free-only': engine.set_free_only(int(d['id']),d['enabled']); result={'ok':True}
            elif path=='/api/adaptive': engine.set_adaptive_routing(int(d['id']),d['enabled']); result={'ok':True}
            elif path=='/api/budget': engine.set_call_limit(int(d['id']),d['call_limit']); result={'ok':True}
            elif path=='/api/flexible-routing': engine.set_flexible_routing(int(d['id']),d['enabled']); result={'ok':True}
            elif path=='/api/recovery-limit': engine.set_recovery_limit(int(d['id']),d['value']); result={'ok':True}
            elif path=='/api/retries': engine.set_retries(int(d['id']),d['auto_retries']); result={'ok':True}
            elif path=='/api/pause': engine.pause(int(d['id'])); result={'ok':True}
            elif path=='/api/remote-models': result=engine.providers.discover_remote(d['provider'],d.get('key',''))
            elif path=='/api/auto-team': result=engine.auto_team(int(d['id']))
            elif path=='/api/pretest': result=engine.start_pretest(d.get('models') or None,bool(d.get('force',False)))
            elif path=='/api/remove-model': result=engine.remove_local_model(str(d['model']))
            elif path=='/api/test-local':
                with engine.diagnostic(): result=engine.providers.benchmark_local(d['model'],d.get('endpoint'))
            elif path=='/api/test-remote':
                with engine.diagnostic(): result=engine.providers.test_remote(d['provider'],d['model'],d.get('key',''))
            elif path=='/api/config':
                engine.configure_providers(d)
                result={'ok':True}
            elif path=='/api/backup': result=create_backup(engine,DATA/'backups')
            elif path=='/api/window-opacity':
                import window_chrome
                result=window_chrome.set_transparency(int(d['transparency']))
            elif path=='/api/open-guide':
                guide=BASE/'docs'/'ARQUITETURA_REFERENCIA_INFINITY.md'
                if os.name=='nt': os.startfile(str(guide))
                elif sys.platform=='darwin': subprocess.Popen(['open',str(guide)])
                else: subprocess.Popen(['xdg-open',str(guide)])
                result={'ok':True}
            elif path=='/api/open-output':
                kind=d.get('kind')
                if kind not in ('exports','deliveries','backups'): raise ValueError('Pasta inválida')
                dest=DATA/kind; dest.mkdir(exist_ok=True)
                if os.name=='nt': os.startfile(str(dest))
                elif sys.platform=='darwin': subprocess.Popen(['open',str(dest)])
                else: subprocess.Popen(['xdg-open',str(dest)])
                result={'path':str(dest)}
            elif path=='/api/delivery': result=create_delivery(engine,int(d['id']),DATA/'deliveries')
            elif path=='/api/save-report':
                pid=int(d['id']); report=engine.export(pid); dest=DATA/'exports'; dest.mkdir(exist_ok=True); file=dest/f'projeto-{pid}.md'
                with tempfile.TemporaryDirectory(dir=dest) as temp:
                    staged=Path(temp)/'relatorio.md'; staged.write_text(report,encoding='utf-8'); os.replace(staged,file)
                result={'path':str(file),'bytes':file.stat().st_size}
            elif path=='/api/add-agent': result={'role':engine.add_agent(int(d['id']),d['role'],d['instructions'])}
            elif path=='/api/agent': engine.set_agent(int(d['id']),d['role'],d['instructions'],d.get('preferred')); result={'ok':True}
            else: self.send({'error':'Rota inexistente'},status=404); return
            self.send(result)
        except sqlite3.Error: self.send({'error':'Falha no banco local; tente exportar novamente e preserve o banco para diagnóstico'},status=500)
        except OSError: self.send({'error':'Falha de gravação ou abertura local; verifique espaço e permissões'},status=500)
        except (ValueError,KeyError,TypeError,ProviderError) as e: self.send({'error':str(e)},status=400)

def main():
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler); threading.Thread(target=server.serve_forever,daemon=True).start(); url=f'http://127.0.0.1:{server.server_port}/#'+token
    try:
        if '--self-test' in sys.argv:
            import urllib.request
            import webview
            from webview.platforms import edgechromium
            base_url=url.split('#',1)[0]
            for path in ('','style.css','app.js'):
                with urllib.request.urlopen(base_url+path,timeout=10) as response:
                    if not response.read(): raise RuntimeError('Recurso de interface vazio')
            req=urllib.request.Request(base_url+'api/projects',headers={'X-Infinity-Token':token})
            with urllib.request.urlopen(req,timeout=10) as response:
                if not isinstance(json.load(response),list): raise RuntimeError('API local inválida')
            # Test the actual bundled project deletion code with a disposable DB.
            with tempfile.TemporaryDirectory() as temp:
                probe=Engine(Path(temp)/'delete.sqlite3')
                try:
                    keep=probe.create('Manter','fixture',1)
                    delete=probe.create('Excluir','fixture',1)
                    probe.delete_project(delete,'Excluir')
                    if [p['id'] for p in probe.projects()]!=[keep] or probe.create('Novo','fixture',1)<=delete:
                        raise RuntimeError('Autoteste de exclusão falhou')
                finally:
                    probe.close_recovery(); probe.pool.shutdown(wait=True)
            # Isolated fixture, never use a real credential for installation smoke tests.
            if '--installer-credential-write' in sys.argv or '--installer-credential-read' in sys.argv:
                fixture=Engine(DATA/'installer-credential-smoke.sqlite3')
                try:
                    expected='dummy-install-smoke-not-an-api-key'
                    if '--installer-credential-write' in sys.argv:
                        fixture.configure_providers({'keys':{'openai':expected,'gemini':expected+'-two'},'local_models':['fixture:1'],'remote_models':{'openai':['fixture-model']}})
                    elif fixture.providers.keys['openai']!=expected or fixture.providers.keys['gemini']!=expected+'-two' or fixture.providers.local_models!=['fixture:1'] or fixture.providers.remote_models['openai']!=['fixture-model'] or not fixture.provider_status()['openai']['credential_saved']:
                        raise RuntimeError('Instalação não preservou credenciais e modelos protegidos')
                    if expected.encode() in Path(fixture.path).read_bytes(): raise RuntimeError('Credencial de teste não protegida')
                finally:
                    fixture.pool.shutdown(wait=True)
            build=verify_assets(BASE) if getattr(sys,'frozen',False) else {'version':(BASE/'VERSION').read_text(encoding='utf-8').strip(),'source':'source','assets_verified':0}
            (DATA/'self-test.json').write_text(json.dumps({'ok':True,'ui_assets':True,'local_api':True,'webview_import':True,'project_delete':True,'build':build}),encoding='utf-8')
        elif '--browser' in sys.argv:
            webbrowser.open(url); print('Arquiteto Infinity: '+url); threading.Event().wait()
        else:
            import webview
            import window_chrome
            window_chrome.set_app_id()
            window=webview.create_window('Arquiteto Infinity',url,width=1440,height=900,min_size=(900,650),background_color='#061122',**_shell_mod.options())
            _shell=_shell_mod.attach(window)
            def chrome():
                try: window_chrome.apply(BASE)
                except Exception: pass
            window.events.shown+=chrome
            webview.start(gui='edgechromium' if os.name=='nt' else None)
    except KeyboardInterrupt: pass
    finally: engine.close_recovery(); server.shutdown(); engine.pool.shutdown(wait=True,cancel_futures=True)
if __name__=='__main__': main()
