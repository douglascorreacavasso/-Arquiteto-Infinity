from pathlib import Path
import os,sys,threading,json,psutil,urllib.request,urllib.error,argparse
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args();B=Path(args.output).resolve();assert not B.exists();B.mkdir(parents=True);S=Path(__file__).resolve().parent.parent;Q=B/'UI';Q.mkdir();QA=B/'DATA';assert not QA.exists();
if os.name=='nt' and not os.environ.get('CI'):
 assert psutil.virtual_memory().available>=10.5*2**30 and psutil.cpu_percent(1)<55;assert not any((p.info['name'] or '').lower()=='arquitetoInfinity.exe'.lower() for p in psutil.process_iter(['name']));p=psutil.Process();p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS);p.cpu_affinity(p.cpu_affinity()[:1]);
browser_env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('API_KEY','API_TOKEN','INFINITY_','OLLAMA_','OPENAI_','GEMINI_','ANTHROPIC_','GROQ_','OPENROUTER_'))};
if os.name!='nt':
 os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(Path.home()/'.cache/ms-playwright'));browser_env['PLAYWRIGHT_BROWSERS_PATH']=os.environ['PLAYWRIGHT_BROWSERS_PATH']
os.environ['LOCALAPPDATA']=str(QA/'Local');os.environ['APPDATA']=str(QA/'Roaming');os.environ['USERPROFILE']=str(QA/'User');os.environ['HOME']=str(QA/'User');
for k in list(os.environ):
 if any(x in k.upper() for x in ('API_KEY','API_TOKEN','INFINITY_','OLLAMA_','OPENAI_','GEMINI_','ANTHROPIC_','GROQ_','OPENROUTER_','NVIDIA_','SAMBANOVA_','KILO_','REQUESTY_','MISTRAL_')):os.environ.pop(k,None)
sys.path.insert(0,str(S));import engine
attempted=[]
def blocked(*a,**k):attempted.append('provider/network');raise RuntimeError('QA forbids provider/network')
for name in ['request_json','local_json']:
 if hasattr(engine,name):setattr(engine,name,blocked)
engine.Providers.call=blocked
import app
from http.server import ThreadingHTTPServer
assert app.DATA.resolve()==(QA/'Local/ArquitetoInfinity').resolve();a=app.engine.create('QA estratégia A','Objetivo sintético e benigno',3);app.engine.add_agent(a,'Especialista QA 2','Análise de documentação sintética');b=app.engine.create('QA estratégia B','Outro objetivo sintético',3);before={i:app.engine.detail(i) for i in [a,b]};assert not app.cain_feedback.path.exists();server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/';headers={'X-Infinity-Token':app.token,'Content-Type':'application/json'}
try:
 try:urllib.request.urlopen(url+'api/cain-strategy-feedback?scope='+'a'*64);raise AssertionError('unauthorized access')
 except urllib.error.HTTPError as e:assert e.code==403
 try:urllib.request.urlopen(urllib.request.Request(url+'api/cain-strategy-feedback',data=b'{"scope":"../bad","signature":"xx","verdict":"useful"}',headers=headers));raise AssertionError('bad accepted')
 except urllib.error.HTTPError as e:assert e.code==400
 assert not app.cain_feedback.path.exists()
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=browser_env.get('CHROMIUM_PATH') or None,headless=True,env=browser_env,args=['--disable-gpu','--renderer-process-limit=1','--disable-background-networking']);ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('http*://**/*',lambda r:r.continue_() if r.request.url.startswith(url) else r.abort());page.goto(url+'#'+app.token);page.locator('#projects .project').filter(has_text='QA estratégia A').click();page.locator('[data-tab=creative]').click();page.locator('#icRun').wait_for(timeout=15000);assert page.locator('#icMethod').input_value()=='critical';assert page.locator('#icSpecialists').input_value()=='2';page.locator('#icRun').click();page.locator('#icStatus').filter(has_text='3 estratégias verificadas').wait_for(timeout=15000);assert page.locator('.ic-card').count()==3;status1=page.locator('#icStatus').inner_text();page.screenshot(path=str(Q/'strategy-infinity.png'));first=page.locator('.ic-card').first;first.get_by_role('button',name='Útil',exact=False).first.click();page.locator('.ic-card').first.filter(has_text='Preferência registrada').wait_for();assert app.cain_feedback.path.exists();mem=json.loads(app.cain_feedback.path.read_text());assert len(mem['scopes'])==1;entry=next(iter(mem['scopes'].values()))[0];assert entry['verdict']=='useful' and len(entry['signature'])==64
  with page.expect_download() as d:first.get_by_role('button',name='Exportar plano e prova').click()
  d.value.save_as(str(Q/'recibo.json'));receipt=json.loads((Q/'recibo.json').read_text(encoding='utf8'));assert receipt['schema']=='infinity.creative-strategy/1' and receipt['dispatch'] is False and receipt['proof']['valid'];page.locator('#projects .project').filter(has_text='QA estratégia B').click();expect(page.locator('#icSpecialists')).to_have_value('1',timeout=15000);assert page.locator('.ic-card').count()==0;page.locator('#icDomain').select_option('civil');page.locator('#icMethod').select_option('adaptive');page.locator('#icRun').click();page.locator('#icStatus').filter(has_text='3 estratégias verificadas').wait_for(timeout=15000);status2=page.locator('#icStatus').inner_text();assert len(json.loads(app.cain_feedback.path.read_text())['scopes'])==1;page.locator('.ic-card').first.get_by_role('button',name='Não útil',exact=False).click();page.locator('.ic-card').first.filter(has_text='Preferência registrada').wait_for();assert len(json.loads(app.cain_feedback.path.read_text())['scopes'])==2
  page.locator('#icDeadline').fill('4');page.locator('#icRun').click();page.locator('#icStatus').filter(has_text='Abstenção').wait_for(timeout=15000);assert page.locator('.ic-card').count()==0;assert not errors,errors;ctx.close();browser.close()
 after={i:app.engine.detail(i) for i in [a,b]};
 for i in [a,b]:assert after[i]['project']==before[i]['project'] and after[i]['agents']==before[i]['agents'] and after[i]['messages']==before[i]['messages'] and after[i]['attempts']==before[i]['attempts'];
 assert not attempted,attempted;assert not app.engine.queue_status()['running'] and not app.engine.queue_status()['waiting'];result={'status':'PASS','default':status1,'adaptive':status2,'receipt':receipt['sha256'],'feedback_scopes':2,'real_api_auth':True,'invalid_feedback_rejected':True,'project_data_unchanged':True,'provider_attempts':attempted,'no_dispatch':True,'page_errors':errors};(B/'PROOF-UI.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(result)
finally:server.shutdown();app.engine.close_recovery();app.engine.pool.shutdown(wait=True,cancel_futures=True)
