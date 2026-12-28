"""Build provenance and verification of packaged static resources."""
import argparse, hashlib, json, re
from pathlib import Path

ASSETS=('VERSION','ui/index.html','ui/app.js','ui/style.css','README.md','CHANGELOG.md',
        'docs/arquitetura.md','docs/documento-mestre.md','docs/ARQUITETURA_REFERENCIA_INFINITY.md',
        'docs/CAIN_ESTRATEGIAS.md','docs/CAIN_ESTRATEGIAS_HOLDOUT.json','ui/cain-infinity-planner.js','ui/cain-infinity-engine.js','ui/cain-infinity-ui.js','ui/cain-infinity.css')
ASSETS=ASSETS+('docs/CAIN-R24-NEURAL-0311.md', 'ui/cain-neural/bridge.cjs', 'ui/cain-neural/cain-r24/MANIFEST.json', 'ui/cain-neural/cain-r24/receiver-neural-v2.cjs', 'ui/cain-neural/cain-r24/bridge-r24.cjs', 'ui/cain-neural/cain-r24/calibration.json', 'ui/cain-neural/cain-r24/R24/engine/planner.js', 'ui/cain-neural/cain-r24/R23/engine/planner.js', 'ui/cain-neural/cain-r24/R22/engine/planner.js', 'ui/cain-neural/cain-r24/R19/engine/contract-pre-evidence-router.js', 'ui/cain-neural/cain-r24/R19/engine/contract.js', 'ui/cain-neural/cain-r24/R18/engine/contract.js', 'ui/cain-neural/cain-r24/R17/desktop/desktop.py', 'ui/cain-neural/cain-r24/R17/desktop/extract_input.py', 'ui/cain-neural/cain-r24/R17/engine/cain.js', 'ui/cain-neural/cain-r24/R17/engine/catalog.json', 'ui/cain-neural/cain-r24/R17/engine/contract.js', 'ui/cain-neural/cain-r24/R17/engine/goal.js', 'ui/cain-neural/cain-r24/R17/engine/invent.js', 'ui/cain-neural/cain-r24/R17/engine/null.json', 'ui/cain-neural/cain-r24/R17/engine/pattern.js', 'ui/cain-neural/cain-r24/R17/engine/recombine.js', 'ui/cain-neural/cain-r24/R17/engine/translate.js', 'ui/cain-neural/cain-r24/R17/interface/app.js', 'ui/cain-neural/cain-r24/R17/interface/briefs-ui.js', 'ui/cain-neural/cain-r24/R17/interface/briefs.html', 'ui/cain-neural/cain-r24/R17/interface/fusion-ui.js', 'ui/cain-neural/cain-r24/R17/interface/fusion.html', 'ui/cain-neural/cain-r24/R17/interface/lab.html', 'ui/cain-neural/cain-r24/R17/interface/multiverse-worker.js', 'ui/cain-neural/cain-r24/R17/interface/multiverse.html', 'ui/cain-neural/cain-r24/R17/interface/multiverse.js', 'ui/cain-neural/cain-r24/R17/interface/style.css', 'ui/cain-neural/cain-r24/R17/motores/core.js', 'ui/cain-neural/cain-r24/R17/motores/creative_briefs.js', 'ui/cain-neural/cain-r24/R17/motores/grafo_aprendizado.js', 'ui/cain-neural/cain-r24/R17/motores/laboratory.js')
MODULES=('app.py','engine.py','deliveries.py','credential_vault.py','ollama_guard.py',
         'model_capabilities.py','model_evidence.py','git_snapshot.py','database_backup.py','release_manifest.py',
         'grafo_aprendizado.py','cain_feedback.py','cain_neural.py','shell_window.py','cain_native_qa.py')
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def make_manifest(root,source):
    root=Path(root)
    version=(root/'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+',version): raise ValueError('VERSION inválida')
    if not (source=='unversioned' or re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?',source)): raise ValueError('Fonte inválida')
    if ('>V'+version+'</span>') not in (root/'ui/index.html').read_text(encoding='utf-8'): raise ValueError('Versão da interface divergente')
    return {'version':version,'source':source,'assets':{n:digest(root/n) for n in ASSETS},
            'source_modules':{n:digest(root/n) for n in MODULES}}

def verify_assets(root):
    root=Path(root)
    m=json.loads((root/'release.json').read_text(encoding='utf-8'))
    if set(m['assets'])!=set(ASSETS) or set(m['source_modules'])!=set(MODULES):
        raise ValueError('Inventário de distribuição incompleto')
    if m['version']!=(root/'VERSION').read_text(encoding='utf-8').strip(): raise ValueError('Versão empacotada divergente')
    if ('>V'+m['version']+'</span>') not in (root/'ui/index.html').read_text(encoding='utf-8'): raise ValueError('Interface divergente')
    for name,expected in m['assets'].items():
        if digest(root/name)!=expected: raise ValueError('Arquivo empacotado divergente: '+name)
    return {'version':m['version'],'source':m['source'],'assets_verified':len(ASSETS),'source_modules':len(MODULES)}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--write',required=True);p.add_argument('--source',required=True)
    args=p.parse_args();out=Path(args.write);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(make_manifest(Path(__file__).resolve().parent,args.source),ensure_ascii=False,indent=2),encoding='utf-8')
