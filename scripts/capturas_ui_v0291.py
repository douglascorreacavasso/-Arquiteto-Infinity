"""Real UI screenshots, source 0.29.1, isolated demo database and simulated inference."""
import os, sys, tempfile, threading, json, time, hashlib
from pathlib import Path
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
OUT=ROOT/'capturas-v0291'
OUT.mkdir(exist_ok=True)
temp=tempfile.TemporaryDirectory(prefix='infinity-ui-')
os.environ['LOCALAPPDATA']=temp.name
# Never use account environment keys in a UI demonstration.
for key in list(os.environ):
    if key.endswith('_API_KEY') or key.startswith('INFINITY_') or key=='OLLAMA_MODELS':
        os.environ.pop(key,None)
import app
import engine
e=app.engine
names=['gemma3:4b','qwen2.5:7b','llava:7b','flux:latest','nomic-embed-text:latest','whisper:latest']
def local_fixture(url,data=None,**kw):
    if url.endswith('/api/tags'):
        return {'models':[{'name':n,'size':4000000000,'details':{'parameter_size':'4B','quantization_level':'Q4_K_M'}} for n in names]}
    if url.endswith('/api/show'):
        n=data['model']
        return {'capabilities':['embedding'] if 'embed' in n else ['vision'] if 'flux' in n else ['audio'] if 'whisper' in n else ['completion','vision'] if n.startswith(('gemma','llava')) else ['completion']}
    if url.endswith('/api/chat'): return {'done':True,'message':{'content':'Azul, verde, vermelho'},'eval_count':12,'eval_duration':1000000000}
    raise engine.ProviderError('Rota fora da fixture')
engine.local_json=local_fixture
def reject_network(*args,**kwargs): raise engine.ProviderError('Rede externa desativada para demonstração')
engine.request_json=reject_network
e.configure_providers({'local_models':['gemma3:4b','qwen2.5:7b','flux:latest'],
    'remote_models':{'openai':['gpt-4o-mini','gpt-image-1'],'gemini':['gemini-2.5-flash','gemini-2.5-flash-image'],'groq':['llama-3.1-8b-instant'],'openrouter':['openrouter/free']},
    'keys':{'openai':'fixture-ui-not-real','gemini':'fixture-ui-not-real','groq':'fixture-ui-not-real','openrouter':'fixture-ui-not-real'}})
e.providers.discover_local()
def fake_call(provider,system,prompt,model=None,images=None):
    if 'Responda somente JSON' in system:
        return json.dumps({'accepted':True,'reason':'DEMONSTRAÇÃO — contribuições textuais coerentes; nenhum teste externo executado.','next':'Verificar o critério de aceitação.','summary':'Demonstração da memória coletiva.','user_report':'Demonstração: proposta de revisão do projeto, sem execução de código externo.'},ensure_ascii=False)
    if 'Transforme o objetivo' in system: return 'DEMONSTRAÇÃO — Planejamento: separar requisitos, inventariar arquivos e definir critérios de aceitação.'
    if 'Execute a análise' in system: return 'DEMONSTRAÇÃO — Especialista: revisar os contratos de entrada e saída. Propor testes de regressão. A execução real não foi realizada.'
    return 'DEMONSTRAÇÃO — Contribuição de especialista: avaliar dependências, riscos e critérios verificáveis.'
e.providers.call=fake_call
server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/#{app.token}'
shots=[]
errors=[]
def capture(page,name,desc):
    page.wait_for_timeout(300)
    path=OUT/(name+'.png')
    page.screenshot(path=str(path),animations='disabled',timeout=15000)
    shots.append({'file':path.name,'description':desc,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    print('CAPTURA',path.name,flush=True)
def modal(page,button,dialog,name,desc,wait=None):
    page.locator(button).click(timeout=10000)
    expect(page.locator('#'+dialog)).to_be_visible()
    if wait: wait()
    capture(page,name,desc)
    page.locator('#'+dialog).evaluate('(d)=>d.close()')
def scroll(page,selector):
    page.locator(selector).first.evaluate("(x)=>x.scrollIntoView({block:'start',inline:'nearest'})")
    page.wait_for_timeout(200)
def select(page,pid):
    page.locator(f'#projects button[data-id="{pid}"]').click()
    expect(page.locator('#workspace')).to_be_visible()
    page.wait_for_timeout(500)

try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1)
        page.on('pageerror',lambda err: errors.append(str(err)))
        page.on('dialog',lambda d:d.accept())
        page.goto(url,wait_until='networkidle')
        expect(page.locator('#empty')).to_be_visible()
        capture(page,'01-inicio','Tela inicial sem projetos')
        modal(page,'#first','createDialog','02-novo-projeto','Cadastro de projeto')
        pid=e.create('DEMONSTRAÇÃO — Desenvolvimento de software','Auditar a arquitetura, revisar módulos, preservar dados e elaborar critérios verificáveis. Todos os dados e respostas são simulados para esta captura.',5,True,team='software',call_limit=100,repo_url='https://github.com/douglascorreacavasso/-Arquiteto-Infinity')
        second=e.create('DEMONSTRAÇÃO — Pesquisa', 'Investigar hipóteses com fontes verificáveis.',3)
        third=e.create('DEMONSTRAÇÃO — Projeto descartável','Fixture para validar exclusão segura.',1)
        e.set_parallel_experts(pid,True);e.set_flexible_routing(pid,True);e.set_recovery_limit(pid,2)
        assert e.cycle(pid),e.detail(pid)['attempts']
        e.send_feedback(pid,'DEMONSTRAÇÃO — Priorize a compatibilidade textual e a preservação de dados.')
        page.reload(wait_until='networkidle')
        select(page,pid)
        expect(page.locator('#title')).to_contain_text('DEMONSTRAÇÃO')
        capture(page,'03-espaco-de-trabalho','Rede de agentes, projeto, controles de execução')
        for name,selector,desc in [
            ('04-orientacoes','#feedbackForm','Conversa humana e orientação'),
            ('05-entrega','#userReport','Entrega textual e evidências'),
            ('06-conversas','#messages','Conversas de agentes'),
            ('07-auditoria','#attempts','Auditoria e exportações'),
            ('08-motores','#providers','Painel de motores e compatibilidade')]:
            scroll(page,selector)
            capture(page,name,desc)
        modal(page,'#openQueue','queueDialog','09-central-fila','Central de projetos e prioridades')
        modal(page,'#editGoal','goalDialog','10-editar-objetivo','Edição de objetivo existente')
        modal(page,'#editRepo','repoDialog','11-repositorio','Vínculo GitHub')
        modal(page,'#importSource','sourceDialog','12-git-local','Importação de código versionado')
        modal(page,'#editBudget','budgetDialog','13-orcamento','Limite de chamadas')
        modal(page,'#addAgent','agentDialog','14-novo-especialista','Cadastro de especialista')
        modal(page,'#agentActivity button:first-child','agentDialog','15-editar-especialista','Edição de agente')
        modal(page,'#preflight','preflightDialog','16-preflight','Pré-verificação; candidatos e excluídos',lambda:expect(page.locator('#preflightSummary')).to_contain_text('ciclos restantes'))
        modal(page,'#openHistory','historyDialog','17-historico','Arquivo de conversas',lambda:page.wait_for_timeout(500))
        page.locator('#settings').click();expect(page.locator('#configDialog')).to_be_visible()
        page.locator('#detect').click();expect(page.locator('#detectStatus')).to_contain_text('modelos encontrados')
        page.locator('#selectAll').click()
        scroll(page,'#configDialog h2')
        capture(page,'18-configuracao-motores','Configuração dos motores e cofre')
        scroll(page,'#models')
        expect(page.get_by_role('checkbox',name='Selecionar flux:latest',exact=True)).to_be_disabled()
        expect(page.get_by_role('checkbox',name='Selecionar flux:latest',exact=True)).not_to_be_checked()
        expect(page.get_by_role('checkbox',name='Selecionar gemma3:4b',exact=True)).to_be_checked()
        capture(page,'19-filtro-modalidades','Modelos de imagem e embeddings excluídos pela interface real')
        for name,selector,desc in [('20-gpt','[name="openai"]','Configuração GPT'),('21-gemini','[name="gemini"]','Configuração Gemini'),('22-claude','[name="claude"]','Configuração Claude')]:
            scroll(page,selector)
            capture(page,name,desc)
        for i,provider in enumerate(['groq','openrouter','kilo','requesty','zai','nvidia','sambanova','ollamacloud'],23):
            inp=page.locator('[name="'+provider+'"]')
            inp.evaluate("(x)=>{x.closest('details').open=true;x.closest('details').scrollIntoView({block:'start'})}")
            capture(page,f'{i:02d}-{provider}','Configuração de '+provider)
            inp.evaluate("(x)=>{x.closest('details').open=false}")
        page.locator('#configDialog').evaluate('(d)=>d.close()')
        select(page,third)
        page.locator('#deleteProject').click();expect(page.locator('#deleteDialog')).to_be_visible()
        capture(page,'31-excluir-projeto','Confirmação de exclusão com nome exato')
        page.locator('#deleteForm [name=confirmation]').fill('DEMONSTRAÇÃO — Projeto descartável')
        page.locator('#confirmDelete').click()
        expect(page.locator('#deleteDialog')).not_to_be_visible()
        expect(page.locator(f'#projects button[data-id="{third}"]')).to_have_count(0)
        assert {p['id'] for p in e.projects()}=={pid,second}
        capture(page,'32-exclusao-confirmada','Exclusão real do projeto de demonstração; demais preservados')
        page.locator('#backupData').click()
        expect(page.locator('#notice')).to_contain_text('Backup verificado',timeout=10000)
        assert list((app.DATA/'backups').glob('*.sqlite3'))
        capture(page,'33-backup-verificado','Backup real do banco de demonstração')
        browser.close()
    assert not errors,errors
finally:
    (OUT/'inventario.json').write_text(json.dumps({'version':(ROOT/'VERSION').read_text().strip(),'source':'e4f0e25516384a79caf5e7d4c5673f0493e6d654','fixture':'Dados e inferência simulados; HTML, CSS, JS, backend e banco reais; Chromium Linux, não EXE Windows.','screens':shots,'page_errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
    e.close_recovery();server.shutdown();server.server_close();e.pool.shutdown(wait=True)
