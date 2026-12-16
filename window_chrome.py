# -*- coding: utf-8 -*-
"""Acabamento da janela no Windows (v0.30.0).

- Barra de título escura no mesmo tom do app (DWM: modo escuro + cor da legenda).
- Ícone ∞ na janela e na barra de tarefas, inclusive rodando pelo Python.
- Transparência real da janela inteira (dá para ver o Windows atrás).

Tudo via ctypes, sem dependências. Fora do Windows, as funções não fazem nada.
Falhas aqui nunca derrubam o app: o acabamento é cosmético.
"""
import os
import sys
from pathlib import Path

APP_ID = 'DouglasCavasso.ArquitetoInfinity'
TITLE = 'Arquiteto Infinity'
CAPTION_RGB = (8, 24, 45)      # mesmo azul do fundo do ícone/app (#08182D)
TEXT_RGB = (220, 251, 255)
MIN_ALPHA = 80                 # 31%: nunca deixa a janela sumir de vez

_state = {'hwnd': None}


def _windows():
    return os.name == 'nt'


def set_app_id():
    """Faz a barra de tarefas agrupar como Arquiteto Infinity, não como python.exe."""
    if not _windows():
        return False
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        return True
    except Exception:
        return False


def icon_path(base):
    base = Path(base)
    for p in (base / 'packaging' / 'infinity.ico', base / 'infinity.ico', base / 'build' / 'infinity.ico'):
        if p.is_file():
            return p
    return None


def _hwnd():
    if _state['hwnd']:
        return _state['hwnd']
    import ctypes
    hwnd = ctypes.windll.user32.FindWindowW(None, TITLE)
    _state['hwnd'] = hwnd or None
    return _state['hwnd']


def _colorref(rgb):
    r, g, b = rgb
    return r | (g << 8) | (b << 16)


def apply(base, hwnd=None):
    """Aplica barra escura, cor da legenda e ícone. Retorna o que funcionou."""
    done = {}
    if not _windows():
        return done
    import ctypes
    from ctypes import wintypes
    if hwnd:
        _state['hwnd'] = hwnd
    h = _hwnd()
    if not h:
        return done
    dwm = ctypes.windll.dwmapi
    on = ctypes.c_int(1)
    for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win10 20H1+ / antigos)
        if dwm.DwmSetWindowAttribute(wintypes.HWND(h), attr, ctypes.byref(on), ctypes.sizeof(on)) == 0:
            done['dark'] = True
            break
    caption = ctypes.c_int(_colorref(CAPTION_RGB))
    text = ctypes.c_int(_colorref(TEXT_RGB))
    # DWMWA_CAPTION_COLOR=35 e DWMWA_TEXT_COLOR=36: só Windows 11.
    done['caption'] = dwm.DwmSetWindowAttribute(wintypes.HWND(h), 35, ctypes.byref(caption), ctypes.sizeof(caption)) == 0
    dwm.DwmSetWindowAttribute(wintypes.HWND(h), 36, ctypes.byref(text), ctypes.sizeof(text))
    ico = icon_path(base)
    if ico:
        user32 = ctypes.windll.user32
        user32.LoadImageW.restype = wintypes.HANDLE
        big = user32.LoadImageW(None, str(ico), 1, 256, 256, 0x10)
        small = user32.LoadImageW(None, str(ico), 1, 16, 16, 0x10)
        if big:
            user32.SendMessageW(wintypes.HWND(h), 0x80, 1, big)    # WM_SETICON ICON_BIG
        if small:
            user32.SendMessageW(wintypes.HWND(h), 0x80, 0, small)  # ICON_SMALL
        done['icon'] = bool(big or small)
    return done


def set_transparency(percent):
    """percent: 0 (opaca) a 60 (bem transparente). Vale para a janela inteira."""
    percent = max(0, min(60, int(percent)))
    if not _windows():
        return {'ok': False, 'reason': 'só no Windows'}
    import ctypes
    from ctypes import wintypes
    h = _hwnd()
    if not h:
        return {'ok': False, 'reason': 'janela não encontrada'}
    user32 = ctypes.windll.user32
    GWL_EXSTYLE, WS_EX_LAYERED, LWA_ALPHA = -20, 0x80000, 0x2
    get = getattr(user32, 'GetWindowLongPtrW', user32.GetWindowLongW)
    put = getattr(user32, 'SetWindowLongPtrW', user32.SetWindowLongW)
    style = get(wintypes.HWND(h), GWL_EXSTYLE)
    alpha = max(MIN_ALPHA, round(255 * (100 - percent) / 100))
    if percent == 0:
        if style & WS_EX_LAYERED:
            put(wintypes.HWND(h), GWL_EXSTYLE, style & ~WS_EX_LAYERED)
        return {'ok': True, 'alpha': 255}
    if not style & WS_EX_LAYERED:
        put(wintypes.HWND(h), GWL_EXSTYLE, style | WS_EX_LAYERED)
    ok = bool(user32.SetLayeredWindowAttributes(wintypes.HWND(h), 0, alpha, LWA_ALPHA))
    return {'ok': ok, 'alpha': alpha}
