"""Generic Windows desktop chrome for pywebview. No application operations."""
import ctypes
import os
from pathlib import Path
import threading

WINDOW_JS=r"""
(()=>{if(document.querySelector('#desktop-shell-controls'))return true;
const h=document.querySelector('header.barra,header')||document.body;
const c=document.createElement('span');c.id='desktop-shell-controls';c.role='group';c.setAttribute('aria-label','Controles da janela');
const s=document.createElement('style');s.textContent='#desktop-shell-controls{display:inline-flex;align-items:center;gap:4px;margin-left:auto;flex-shrink:0;z-index:9999;color:inherit;float:right}#desktop-shell-controls button{width:36px;height:30px;border:1px solid currentColor;border-radius:8px;background:transparent;color:inherit;font:16px system-ui;cursor:pointer;padding:0}#desktop-shell-controls button:hover{background:rgba(128,160,190,.22)}#desktop-shell-controls button:last-child:hover{background:#a93752;color:white}#desktop-shell-controls button:focus-visible{outline:2px solid #87baf8}.desktop-shell-drag{min-width:36px;min-height:28px;cursor:grab;display:inline-block}.desktop-shell-fallback{position:fixed;top:12px;right:12px;background:rgba(12,28,48,.88);padding:3px;border-radius:8px;color:white}';
document.head.append(s);if(h===document.body)c.className='desktop-shell-fallback';const d=document.createElement('span');d.className='desktop-shell-drag';d.title='Arrastar janela';d.onpointerdown=e=>{if(e.button===0)window.pywebview.api.shell_action('drag')};d.ondblclick=()=>window.pywebview.api.shell_action('max');c.append(d);
for(const [x,label,glyph] of [['min','Minimizar','−'],['max','Maximizar ou restaurar','□'],['close','Fechar','×']]){const b=document.createElement('button');b.type='button';b.dataset.action=x;b.setAttribute('aria-label',label);b.title=label;b.textContent=glyph;b.onclick=()=>window.pywebview.api.shell_action(x);c.append(b)}
h.append(c);const reconcile=()=>{if(h===document.body||getComputedStyle(h).display==='none'){if(c.parentElement!==document.body)document.body.append(c);c.classList.add('desktop-shell-fallback')}else{if(c.parentElement!==h)h.append(c);c.classList.remove('desktop-shell-fallback')}};new MutationObserver(reconcile).observe(document.documentElement,{attributes:true,attributeFilter:['class','style']});reconcile();document.addEventListener('keydown',e=>{if(e.altKey&&e.code==='Space'){e.preventDefault();c.querySelector('button').focus()}});return true})()
"""

def options():
    return dict(frameless=True,easy_drag=False,shadow=False) if os.name=="nt" else {}

class Shell:
    def __init__(self,window):
        self.window=window; self.ready=threading.Event();self.error=None;self.native=None
        self._resize_start=None
        self._prepare_lock=threading.Lock()
        if os.name!="nt": return
        window.expose(self.shell_action)
        window.events.shown += self._shown
        window.events.loaded += self._loaded

    def _ui(self,fn):
        from System import Action
        n=self.window.native
        if n.InvokeRequired:n.Invoke(Action(fn))
        else:fn()

    def _shown(self,*_):
        with self._prepare_lock:
            if self.ready.is_set():return
            try:
                self.native=self.window.native
                self._ui(self._setup)
            except Exception as e:
                self.error=repr(e)
                try:
                    from System.Windows.Forms import FormBorderStyle
                    self._ui(lambda: setattr(self.window.native,"FormBorderStyle",FormBorderStyle.Sizable))
                except Exception:pass
            finally:self.ready.set()

    def _setup(self):
        from System.Windows.Forms import FormWindowState,Padding,Screen,MouseButtons,Cursors
        from System.Drawing import Region,Rectangle,ColorTranslator
        n=self.native
        n.BackColor=ColorTranslator.FromHtml(self.window.background_color)
        n.MaximizedBounds=Screen.FromHandle(n.Handle).WorkingArea
        n.KeyPreview=True
        # Use a 7 px client border, not a Windows title bar.
        def shape(*_):
            prev=n.Region
            if n.WindowState==FormWindowState.Maximized:
                n.Padding=Padding(0);n.Region=None
            elif n.WindowState==FormWindowState.Normal:
                n.Padding=Padding(7)
                gdi=ctypes.windll.gdi32
                gdi.CreateRoundRectRgn.restype=ctypes.c_void_p
                gdi.DeleteObject.argtypes=[ctypes.c_void_p]
                hrgn=gdi.CreateRoundRectRgn(0,0,n.Width+1,n.Height+1,18,18)
                if hrgn:
                    from System import IntPtr,Int64
                    n.Region=Region.FromHrgn(IntPtr(Int64(ctypes.c_ssize_t(hrgn).value)));gdi.DeleteObject(hrgn)
            if prev is not None and prev != n.Region:prev.Dispose()
        self.shape=shape
        def edge(x,y):
            return (-1 if x<7 else 1 if x>=n.ClientSize.Width-7 else 0,-1 if y<7 else 1 if y>=n.ClientSize.Height-7 else 0)
        self.edge=edge
        def calculate(bounds,dx,dy,ex,ey):
            # Preserve the opposite edges, honor minimum size.
            l,t,w,h=bounds
            nw=max(n.MinimumSize.Width,w+ex*dx) if ex else w
            nh=max(n.MinimumSize.Height,h+ey*dy) if ey else h
            return(l+w-nw if ex<0 else l,t+h-nh if ey<0 else t,nw,nh)
        self.resize_bounds=calculate
        def down(_,e):
            if e.Button!=MouseButtons.Left or n.WindowState!=FormWindowState.Normal:return
            ex,ey=edge(e.X,e.Y)
            if ex or ey:
                q=n.MousePosition;b=n.Bounds;self._resize_start=(q.X,q.Y,(b.X,b.Y,b.Width,b.Height),ex,ey);n.Capture=True
        def move(_,e):
            if self._resize_start:
                x,y,b,ex,ey=self._resize_start;q=n.MousePosition
                n.Bounds=Rectangle(*calculate(b,q.X-x,q.Y-y,ex,ey))
            else:
                ex,ey=edge(e.X,e.Y)
                n.Cursor=Cursors.SizeNWSE if ex*ey>0 else Cursors.SizeNESW if ex*ey<0 else Cursors.SizeWE if ex else Cursors.SizeNS if ey else Cursors.Default
        def up(*_):self._resize_start=None;n.Capture=False
        n.Resize+=shape;n.MouseDown+=down;n.MouseMove+=move;n.MouseUp+=up;n.MouseCaptureChanged+=lambda *_: setattr(self,"_resize_start",None) if not n.Capture else None
        self._events=(shape,down,move,up)
        shape()

    def _loaded(self,*_):
        if os.name=="nt":
            if not self.ready.is_set():self._shown()
            if self.error:raise RuntimeError(self.error)
            self.window.evaluate_js(WINDOW_JS)

    def shell_action(self,action):
        if action not in ("min","max","close","drag"):return False
        if not self.ready.wait(5) or self.error:return False
        if action=="close":self.window.destroy();return True
        if action=="min":self.window.minimize();return True
        if action=="max":
            from System.Windows.Forms import FormWindowState,Screen
            def toggle():
                n=self.native
                if n.WindowState==FormWindowState.Maximized:n.WindowState=FormWindowState.Normal
                else:n.MaximizedBounds=Screen.FromHandle(n.Handle).WorkingArea;n.WindowState=FormWindowState.Maximized
            self._ui(toggle);return True
        if action=="drag":
            # Let Windows move the frameless form; no arbitrary input/coordinates.
            def drag():
                u=ctypes.windll.user32
                u.SendMessageW.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_size_t,ctypes.c_ssize_t]
                u.ReleaseCapture();u.SendMessageW(self.native.Handle.ToInt64(),0xA1,2,0)
            self._ui(drag);return True

def attach(window):
    return Shell(window)
