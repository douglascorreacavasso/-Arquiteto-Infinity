import os, sys, threading, json, secrets, webbrowser, sqlite3, subprocess, tempfile
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
from engine import Engine, ProviderError, github_repo
from deliveries import create_delivery
from database_backup import create_backup
from release_manifest import verify_assets
from cain_feedback import CainFeedbackStore
from cain_neural import CainNeuralStore
BASE=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
if '--native-cain-self-test' in sys.argv and (os.environ.get('INFINITY_CAIN_QA')!='1' or not (Path(os.environ.get('LOCALAPPDATA',''))/'.infinity-cain-qa').is_file()):
    raise SystemExit('Autoteste nativo requer perfil sintético explicitamente marcado')
DATA=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'ArquitetoInfinity'; DATA.mkdir(parents=True,exist_ok=True)
cain_feedback=CainFeedbackStore(DATA/'cain-strategy-feedback.json')
cain_neural=CainNeuralStore(DATA/'cain-r24-neural',BASE/'ui')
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
        static={'/':('index.html','text/html; charset=utf-8'),'/style.css':('style.css','text/css'),'/app.js':('app.js','application/javascript'),'/cain-infinity-planner.js':('cain-infinity-planner.js','application/javascript'),'/cain-infinity-engine.js':('cain-infinity-engine.js','application/javascript'),'/cain-infinity-ui.js':('cain-infinity-ui.js','application/javascript'),'/cain-infinity.css':('cain-infinity.css','text/css')}
        if path in static:
            f,typ=static[path]; self.send((BASE/'ui'/f).read_bytes(),typ); return
        if not self.authorized(): self.send({'error':'Acesso negado'},status=403); return
        try:
            if path=='/api/projects': result=engine.projects()
            elif path=='/api/queue': result=engine.queue_status()
            elif path=='/api/cain-strategy-feedback': result={'entries':cain_feedback.list(q['scope'][0])}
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
            elif path=='/api/cain-neural-observe': result=cain_neural.record(d)
            elif path=='/api/cain-strategy-feedback':
                if not isinstance(d,dict) or set(d)!={'scope','signature','verdict'}: raise ValueError('Feedback de estratégia inválido')
                result={'entries':cain_feedback.record(d['scope'],d['signature'],d['verdict'])}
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
            for path in ('','style.css','app.js','cain-infinity-planner.js','cain-infinity-engine.js','cain-infinity-ui.js','cain-infinity.css'):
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
            import shell_window
            native_probe='--native-cain-self-test' in sys.argv
            if native_probe:
                import cain_native_qa
                fixture=cain_native_qa.prepare(engine)
            window=webview.create_window('Arquiteto Infinity',url,width=1440,height=900,min_size=(900,650),background_color='#061122',**shell_window.options())
            shell=shell_window.attach(window)
            def chrome():
                try: window_chrome.apply(BASE)
                except Exception: pass
            window.events.shown+=chrome
            if native_probe:
                report=DATA/'native-cain-self-test.json'
                webview.start(lambda: cain_native_qa.run(window,shell,engine,fixture,report),gui='edgechromium' if os.name=='nt' else None,private_mode=True)
                if not report.is_file() or not json.loads(report.read_text(encoding='utf8')).get('ok'): raise RuntimeError('Autoteste nativo do CAIN falhou')
            else: webview.start(gui='edgechromium' if os.name=='nt' else None)
    except KeyboardInterrupt: pass
    finally: engine.close_recovery(); server.shutdown(); engine.pool.shutdown(wait=True,cancel_futures=True)
if __name__=='__main__': main()
