"""Importação explícita e somente leitura de blobs Git em uma cópia local."""
import hashlib, json, os, re, shutil, subprocess
from pathlib import Path, PurePosixPath

MAX_FILES=8
MAX_TOTAL=24000
MAX_FILE=12000
TEXT_SUFFIXES={'.py','.js','.jsx','.ts','.tsx','.html','.css','.json','.md','.txt','.toml','.yaml','.yml','.sql','.cs','.java','.go','.rs','.cpp','.c','.h','.sh','.ps1','.bat','.vue','.svelte'}
BLOCKED=re.compile(r'(?:^|[._/-])(?:secret[s]?|credential[s]?|password[s]?|token[s]?|private[-_]?key|api[-_]?key|id_rsa|id_ed25519|env)(?:$|[._/-])',re.I)
OID=re.compile(r'[0-9a-f]{40}(?:[0-9a-f]{24})?')

def snapshot_digest(snapshot):
    return hashlib.sha256(json.dumps(snapshot,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def read_snapshot(folder,paths):
    if not isinstance(folder,str) or not folder.strip() or len(folder)>2000: raise ValueError('Informe a pasta local do repositório')
    if folder.startswith(('\\\\','//')): raise ValueError('Use um repositório em disco local, não uma pasta de rede')
    root=Path(folder).resolve(strict=True)
    if not root.is_dir(): raise ValueError('Pasta inválida')
    if not isinstance(paths,list) or not 1<=len(paths)<=MAX_FILES: raise ValueError('Selecione de 1 a 8 arquivos versionados')
    for name in paths:
        if not isinstance(name,str) or not name or len(name)>300 or '\\' in name or ':' in name or any(ord(x)<32 for x in name):
            raise ValueError('Caminho de arquivo inválido')
        path=PurePosixPath(name)
        if path.is_absolute() or any(x in ('','.','..','.git') for x in name.split('/')) or BLOCKED.search(name) or path.suffix.lower() not in TEXT_SUFFIXES:
            raise ValueError('Arquivo não permitido: '+name)
    if len(set(paths))!=len(paths): raise ValueError('Não repita caminhos')
    git=shutil.which('git')
    if not git: raise ValueError('Git não instalado. Instale Git for Windows e reabra o Infinity.')
    env={k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1',GIT_OPTIONAL_LOCKS='0',GIT_LITERAL_PATHSPECS='1')
    def run(*args):
        try:
            result=subprocess.run([git,'-c','protocol.allow=never','-c','core.fsmonitor=false','-c','core.hooksPath='+os.devnull,'-C',str(root),*args],capture_output=True,timeout=15,env=env,check=False)
        except (OSError,subprocess.TimeoutExpired): raise ValueError('Não foi possível ler o Git local') from None
        if result.returncode: raise ValueError('Git não conseguiu ler a revisão ou arquivo solicitado')
        return result.stdout
    top=Path(run('rev-parse','--show-toplevel').decode('utf-8').strip()).resolve()
    if top!=root: raise ValueError('Informe a raiz da cópia local do repositório')
    commit=run('rev-parse','--verify','HEAD^{commit}').decode('ascii').strip()
    if not OID.fullmatch(commit): raise ValueError('Revisão Git inválida')
    files=[];total=0
    for name in paths:
        rows=run('ls-tree','-z','--full-tree',commit,'--',name).split(b'\x00')
        rows=[r for r in rows if r]
        if len(rows)!=1: raise ValueError('Arquivo não encontrado na revisão: '+name)
        meta,sep,rawname=rows[0].partition(b'\t')
        mode,kind,oid=meta.decode('ascii').split()
        if not sep or rawname.decode('utf-8')!=name or mode not in ('100644','100755') or kind!='blob' or not OID.fullmatch(oid):
            raise ValueError('Somente arquivos regulares versionados: '+name)
        size=int(run('cat-file','-s',oid))
        if not 0<size<=MAX_FILE or total+size>MAX_TOTAL: raise ValueError('Limite de tamanho excedido: '+name)
        raw=run('cat-file','blob',oid)
        if len(raw)!=size or b'\x00' in raw: raise ValueError('Arquivo binário ou inválido: '+name)
        git_hash=hashlib.new('sha1' if len(oid)==40 else 'sha256',b'blob '+str(size).encode()+b'\x00'+raw).hexdigest()
        if git_hash!=oid: raise ValueError('Hash Git divergente: '+name)
        try: body=raw.decode('utf-8')
        except UnicodeError: raise ValueError('Use arquivos de texto UTF-8: '+name) from None
        if re.search(r'-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})',body):
            raise ValueError('Possível credencial no arquivo; importação bloqueada: '+name)
        total+=size
        files.append({'path':name,'blob':oid,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':size,'text':body})
    return {'commit':commit,'files':files,'bytes':total}
