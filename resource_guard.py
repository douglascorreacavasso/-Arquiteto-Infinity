# -*- coding: utf-8 -*-
"""Trava de recursos do computador (v0.30.1).

Motivo: em 16/12/2026 o pré-teste carregou llama3.1:70b (~40 GB) sem checar
memória e travou o PC inteiro. A partir desta versão, nenhum modelo local é
carregado (execução ou pré-teste) sem passar por aqui.

Regras (padrão do supervisor CUDA do Doug: nunca encerra processo de ninguém):
- teto de uso: 80% da RAM e 90% da VRAM do computador, contando o que os outros
  programas já usam;
- modelo maior que o teto total (RAM + VRAM permitidas) "não cabe": sai da escala;
- se os outros programas já estão consumindo e o modelo não cabe AGORA, ele não
  roda agora: o núcleo tenta um modelo menor ou espera;
- com memória apertada, o modelo é liberado logo após a resposta (keep_alive 0)
  e o contexto é reduzido.
"""
import json
import os
import subprocess
import threading
import time
import urllib.request

RAM_LIMIT = 0.80
VRAM_LIMIT = 0.90
OVERHEAD = 1.15            # pesos carregados + cache de contexto
FIXED_GB = 0.6             # runtime do Ollama
GB = 1024 ** 3
_cache = {'readings': None, 'at': 0.0, 'tags': {}, 'tags_at': 0.0}
_lock = threading.Lock()


def _ram():
    """(total, disponível) em bytes."""
    if os.name == 'nt':
        import ctypes

        class MEM(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                        ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                        ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                        ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        m = MEM()
        m.dwLength = ctypes.sizeof(MEM)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullTotalPhys, m.ullAvailPhys
    info = {}
    with open('/proc/meminfo') as f:
        for line in f:
            k, v = line.split(':', 1)
            info[k] = int(v.split()[0]) * 1024
    return info['MemTotal'], info.get('MemAvailable', info['MemFree'])


def _vram():
    """(total, usada) em bytes pela nvidia-smi; (0, 0) se não houver GPU NVIDIA."""
    try:
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        out = subprocess.run(['nvidia-smi', '--query-gpu=memory.total,memory.used', '--format=csv,noheader,nounits'],
                             capture_output=True, text=True, timeout=4, creationflags=flags).stdout
        total = used = 0
        for line in out.strip().splitlines():
            t, u = [float(x) for x in line.split(',')]
            total += t
            used += u
        return int(total * 1024 ** 2), int(used * 1024 ** 2)
    except Exception:
        return 0, 0


def readings(max_age=3.0, reader=None):
    """Leitura atual (com cache curto). reader permite testes sem hardware."""
    with _lock:
        if reader is None and _cache['readings'] and time.monotonic() - _cache['at'] < max_age:
            return dict(_cache['readings'])
    ram_total, ram_avail = (reader or {}).get('ram') or _ram()
    vram_total, vram_used = (reader or {}).get('vram') or _vram()
    r = {'ram_total': ram_total, 'ram_used': ram_total - ram_avail,
         'vram_total': vram_total, 'vram_used': vram_used}
    r['ram_pct'] = round(100 * r['ram_used'] / ram_total, 1) if ram_total else 0.0
    r['vram_pct'] = round(100 * vram_used / vram_total, 1) if vram_total else 0.0
    r['ram_budget_free'] = max(0, RAM_LIMIT * ram_total - r['ram_used'])
    r['vram_budget_free'] = max(0, VRAM_LIMIT * vram_total - vram_used)
    r['capacity'] = RAM_LIMIT * ram_total + VRAM_LIMIT * vram_total
    r['pressure'] = r['ram_used'] > RAM_LIMIT * ram_total
    if reader is None:
        with _lock:
            _cache['readings'] = dict(r)
            _cache['at'] = time.monotonic()
    return r


def _local_json(url, timeout=3):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=timeout) as resp:
        return json.load(resp)


def model_sizes(endpoint, max_age=60.0):
    """Tamanho em disco de cada modelo (bytes), via /api/tags do Ollama."""
    with _lock:
        if _cache['tags'] and time.monotonic() - _cache['tags_at'] < max_age:
            return dict(_cache['tags'])
    try:
        data = _local_json(endpoint.rstrip('/') + '/api/tags')
        sizes = {(m.get('name') or m.get('model')): int(m.get('size') or 0) for m in data.get('models', [])}
    except Exception:
        sizes = {}
    with _lock:
        _cache['tags'] = sizes
        _cache['tags_at'] = time.monotonic()
    return dict(sizes)


def loaded_models(endpoint):
    """Modelos já carregados pelo Ollama (não precisam de memória nova)."""
    try:
        data = _local_json(endpoint.rstrip('/') + '/api/ps')
        return {(m.get('name') or m.get('model')) for m in data.get('models', [])}
    except Exception:
        return set()


def need_bytes(size):
    return int(size * OVERHEAD + FIXED_GB * GB)


def _gb(x):
    return f'{x / GB:.1f} GB'


def check(model, size, r, loaded=False):
    """Decide se o modelo pode carregar agora.

    Retorna dict: ok (bool), kind ('cabe' | 'nao_cabe' | 'pressao' | 'desconhecido'), reason, keep_alive.
    """
    if not size:
        if r['pressure']:
            return {'ok': False, 'kind': 'pressao', 'keep_alive': 0,
                    'reason': f"RAM do PC em {r['ram_pct']}% (teto 80%) e tamanho de {model} desconhecido; aguardando."}
        return {'ok': True, 'kind': 'desconhecido', 'keep_alive': '2m',
                'reason': f'Tamanho de {model} desconhecido; liberado (RAM do PC abaixo do teto).'}
    need = need_bytes(size)
    if need > r['capacity']:
        return {'ok': False, 'kind': 'nao_cabe', 'keep_alive': 0,
                'reason': (f'{model} precisa de ~{_gb(need)}; o teto do PC (80% RAM + 90% VRAM) é '
                           f'{_gb(r["capacity"])}. Não cabe: fora da escala.')}
    if loaded:
        return {'ok': True, 'kind': 'cabe', 'keep_alive': '2m', 'reason': f'{model} já está carregado.'}
    free = r['ram_budget_free'] + r['vram_budget_free']
    if need > free:
        return {'ok': False, 'kind': 'pressao', 'keep_alive': 0,
                'reason': (f'{model} precisa de ~{_gb(need)}, mas dentro do teto sobram {_gb(free)} '
                           f'(RAM em {r["ram_pct"]}%, VRAM em {r["vram_pct"]}%). Aguardando ou usando modelo menor.')}
    tight = need > 0.6 * free
    return {'ok': True, 'kind': 'cabe', 'keep_alive': 0 if tight else '2m',
            'reason': f'{model} cabe (~{_gb(need)} de {_gb(free)} livres no teto).'}


def check_model(endpoint, model):
    """Atalho usado pelo motor: lê o PC, o tamanho do modelo e decide."""
    r = readings()
    size = model_sizes(endpoint).get(model, 0)
    return check(model, size, r, loaded=model in loaded_models(endpoint))


def summary(endpoint=None):
    r = readings()
    out = {'ram_pct': r['ram_pct'], 'vram_pct': r['vram_pct'],
           'ram_total_gb': round(r['ram_total'] / GB, 1), 'vram_total_gb': round(r['vram_total'] / GB, 1),
           'ram_limit_pct': int(RAM_LIMIT * 100), 'vram_limit_pct': int(VRAM_LIMIT * 100),
           'pressure': r['pressure'], 'capacity_gb': round(r['capacity'] / GB, 1)}
    if endpoint:
        sizes = model_sizes(endpoint)
        out['too_big'] = sorted(m for m, s in sizes.items() if s and need_bytes(s) > r['capacity'])
    return out
