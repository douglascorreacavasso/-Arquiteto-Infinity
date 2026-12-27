# Janela do Windows • infraestrutura Codex, 27/12/2026
"""Moldura Windows para a janela principal. Mantém cliente, eventos e menu do sistema."""
def janela_desktop(app):
    import sys
    if sys.platform != "win32":
        return app
    if hasattr(app, "winfo_id"):
        def attach():
            import ctypes as c
            root = c.windll.user32.GetAncestor(app.winfo_id(), 2)
            if root:
                _moldura_windows(root, app)
        app.bind("<Map>", lambda e: attach() if e.widget is app else None, add="+")
        app.after(60, attach)
    elif hasattr(app.events, "before_show"):
        def attach():
            if hasattr(app.native, "Handle"):
                _moldura_windows(int(app.native.Handle.ToInt64()), app)
        app.events.before_show += attach
    return app


def _moldura_windows(hwnd, owner):
    import ctypes as c
    from ctypes import wintypes as w
    import logging
    if getattr(owner, "_desktop_frame_hwnd", None) == hwnd:
        return
    u, g, cc = (c.WinDLL(x) for x in ("user32", "gdi32", "comctl32"))
    ptr, num, uint, rect = c.c_void_p, c.c_ssize_t, c.c_size_t, w.RECT
    callback = c.WINFUNCTYPE(num, ptr, w.UINT, uint, num, uint, uint)
    def api(lib, name, out, *types):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = out, types
        return fn
    forward = api(cc, "DefSubclassProc", num, ptr, w.UINT, uint, num)
    install = api(cc, "SetWindowSubclass", w.BOOL, ptr, callback, uint, uint)
    remove = api(cc, "RemoveWindowSubclass", w.BOOL, ptr, callback, uint)
    region = api(u, "SetWindowRgn", c.c_int, ptr, ptr, w.BOOL)
    rounded = api(g, "CreateRoundRectRgn", ptr, *([c.c_int] * 6))
    box = api(g, "CreateRectRgn", ptr, *([c.c_int] * 4))
    union = api(g, "CombineRgn", c.c_int, ptr, ptr, ptr, c.c_int)
    delete = api(g, "DeleteObject", w.BOOL, ptr)
    zoom = api(u, "IsZoomed", w.BOOL, ptr)
    iconic = api(u, "IsIconic", w.BOOL, ptr)
    bounds = api(u, "GetWindowRect", w.BOOL, ptr, c.POINTER(rect))
    dc_for = api(u, "GetWindowDC", ptr, ptr)
    release = api(u, "ReleaseDC", c.c_int, ptr, ptr)
    paint = api(u, "FillRect", c.c_int, ptr, c.POINTER(rect), ptr)
    brush = api(g, "CreateSolidBrush", ptr, w.DWORD)
    font = api(g, "GetStockObject", ptr, c.c_int)
    select = api(g, "SelectObject", ptr, ptr, ptr)
    text = api(u, "DrawTextW", c.c_int, ptr, w.LPCWSTR, c.c_int, c.POINTER(rect), w.UINT)
    color = api(g, "SetTextColor", w.DWORD, ptr, w.DWORD)
    mode = api(g, "SetBkMode", c.c_int, ptr, c.c_int)
    title = api(u, "GetWindowTextW", c.c_int, ptr, w.LPWSTR, c.c_int)
    post = api(u, "PostMessageW", w.BOOL, ptr, w.UINT, uint, num)
    style = api(u, "GetWindowLongW", w.LONG, ptr, c.c_int)
    position = api(u, "SetWindowPos", w.BOOL, ptr, ptr, *([c.c_int] * 5))
    dpi = api(u, "GetDpiForWindow", w.UINT, ptr) if hasattr(u, "GetDpiForWindow") else lambda h: 96
    adjust = api(u, "AdjustWindowRectExForDpi", w.BOOL, c.POINTER(rect), w.DWORD, w.BOOL, w.DWORD, w.UINT) if hasattr(u, "AdjustWindowRectExForDpi") else None
    classic = api(u, "AdjustWindowRectEx", w.BOOL, c.POINTER(rect), w.DWORD, w.BOOL, w.DWORD)
    last = None

    def frame(h, msg, wp, lp, ident, data):
        nonlocal last
        try:
            if msg == 0x82:  # WM_NCDESTROY
                remove(h, proc, ident)
            elif msg in (0x83, 5, 0x85, 0x86, 0x84, 0xa1, 0xae, 0xaf):
                flags = style(h, -16)
                if flags & 0xc00000 != 0xc00000 or iconic(h) or u.GetMenu(w.HWND(h)):
                    return forward(h, msg, wp, lp)
                scale = (dpi(h) or 96) / 96
                full = bool(zoom(h))
                edge = round((8 if full else 3) * scale)
                bar, button, radius = round(27*scale), round(42*scale), round(14*scale)
                # Preserve native client margins. WinForms uses these to recover RestoreBounds.
                if not full:
                    margins = rect()
                    args = (c.byref(margins), flags, False, style(h, -20))
                    valid = adjust(*args, dpi(h) or 96) if adjust else classic(*args)
                    if valid and margins.right > 0 and -margins.top > margins.right:
                        edge = margins.right
                        bar = -margins.top - edge
                if msg == 0x83 and lp:  # WM_NCCALCSIZE
                    r = c.cast(lp, c.POINTER(rect)).contents
                    r.left += edge
                    r.right -= edge
                    r.top += edge + bar
                    r.bottom -= edge
                    return 0
                r = rect()
                bounds(h, c.byref(r))
                width, height = r.right-r.left, r.bottom-r.top
                if msg == 5 and width > 60 and height > 60:
                    key = (width, height, full, radius)
                    if last != key:
                        last = key
                        if full:
                            region(h, None, True)
                        else:
                            top = rounded(0, 0, width+1, height+1, radius*2, radius*2)
                            bottom = box(0, radius, width, height)
                            if top and bottom and union(top, top, bottom, 2) and region(h, top, True):
                                top = None  # Windows owns the region after success.
                            if top:
                                delete(top)
                            if bottom:
                                delete(bottom)
                elif msg in (0x85, 0x86, 0xae, 0xaf):
                    dc = dc_for(h)
                    if dc:
                        bg = brush(0x261a10)
                        old = select(dc, font(17))
                        try:
                            for band in ((0,0,width,edge+bar),(0,edge+bar,edge,height),
                                         (width-edge,edge+bar,width,height),(edge,height-edge,width-edge,height)):
                                paint(dc, c.byref(rect(*band)), bg)
                            mode(dc, 1)
                            color(dc, 0xefe5da)
                            caption = c.create_unicode_buffer(300)
                            title(h, caption, len(caption))
                            right = width-edge
                            text(dc, caption.value, -1, c.byref(rect(radius,edge,right-3*button,edge+bar)), 0x8824)
                            for i, label in enumerate(("×", "❐" if full else "□", "–")):
                                x = right-(i+1)*button
                                text(dc, label, -1, c.byref(rect(x,edge,x+button,edge+bar)), 0x25)
                        finally:
                            select(dc, old)
                            delete(bg)
                            release(h, dc)
                    return 1 if msg == 0x86 else 0
                elif msg == 0x84:  # WM_NCHITTEST
                    x, y = c.c_short(lp).value-r.left, c.c_short(lp >> 16).value-r.top
                    if not full and flags & 0x40000:
                        side = -1 if x < edge else 1 if x >= width-edge else 0
                        if y < edge:
                            return 13 if side < 0 else 14 if side > 0 else 12
                        if y >= height-edge:
                            return 16 if side < 0 else 17 if side > 0 else 15
                        if side:
                            return 10 if side < 0 else 11
                    if y < edge + bar:
                        slot = (width-edge-1-x) // button
                        if slot == 0:
                            return 20
                        if slot == 1 and flags & 0x10000:
                            return 9
                        if slot == 2 and flags & 0x20000:
                            return 8
                        return 2
                    return 1
                elif msg == 0xa1 and wp in (8,9,20):
                    post(h, 0x112, {8:0xf020, 9:0xf120 if full else 0xf030, 20:0xf060}[wp], 0)
                    return 0
        except Exception:
            logging.exception("Falha na moldura da janela")
        return forward(h, msg, wp, lp)

    proc = callback(frame)
    if install(hwnd, proc, 311, 0):
        owner._desktop_frame_ref = proc
        owner._desktop_frame_hwnd = hwnd
        position(hwnd, None, 0, 0, 0, 0, 0x37)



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
            elif path=='/api/learning': result=engine.learning(q.get('role',[None])[0])
            elif path=='/api/learning-export': result=engine.learning_export()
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
            window=janela_desktop(webview.create_window('Arquiteto Infinity',url,width=1440,height=900,min_size=(900,650),background_color='#061122'))
            def chrome():
                try: window_chrome.apply(BASE)
                except Exception: pass
            window.events.shown+=chrome
            webview.start(gui='edgechromium' if os.name=='nt' else None)
    except KeyboardInterrupt: pass
    finally: engine.close_recovery(); server.shutdown(); engine.pool.shutdown(wait=True,cancel_futures=True)
if __name__=='__main__': main()
