"""Native app smoke only under an explicitly marked synthetic profile. No provider dispatch."""
import json,threading,time,traceback
from pathlib import Path

def prepare(engine):
    attempted=[]
    def blocked(*args,**kwargs):attempted.append('provider');raise RuntimeError('QA forbids provider calls')
    engine.providers.call=blocked
    pid=engine.create('QA nativo CAIN','Fixture benigna sintética',3)
    engine.add_agent(pid,'Especialista QA 2','Fixture de documentação')
    return pid,attempted,engine.detail(pid)

def run(window,shell,engine,fixture,report):
    report=Path(report);result={};pid,attempted,before=fixture;event=threading.Event()
    def qa_report(data):
        if isinstance(data,dict):result.update(data)
        event.set();return True
    try:
        if not shell.ready.wait(15):raise RuntimeError('Moldura: shown timeout')
        if shell.error:raise RuntimeError('Moldura: '+str(shell.error))
        window.events.loaded.wait(15);window.expose(qa_report)
        # Static QA code only. Direct execution avoids eval and preserves existing CSP.
        window.run_js(r"""
(async()=>{const wait=async f=>{for(let i=0;i<150;i++){const v=f();if(v)return v;await new Promise(r=>setTimeout(r,100))}return null};
const bridge=await wait(()=>window.pywebview?.api?.qa_report);if(!bridge)return;
const shell=await wait(()=>document.querySelector('#desktop-shell-controls'));const r={dom:!!shell&&shell.querySelectorAll('button').length===3,aria:!!shell&&[...shell.querySelectorAll('button')].every(x=>x.getAttribute('aria-label')),header:!!shell&&shell.parentElement===document.querySelector('header'),dragBinding:!!document.querySelector('.desktop-shell-drag')&&typeof document.querySelector('.desktop-shell-drag').onpointerdown==='function'};
const project=await wait(()=>[...document.querySelectorAll('#projects .project')].find(x=>x.textContent.includes('QA nativo CAIN')));if(project){project.click();const tab=await wait(()=>document.querySelector('[data-tab=creative]'));if(tab){tab.click();const go=await wait(()=>document.querySelector('#icRun'));if(go){go.click();await wait(()=>document.querySelectorAll('.ic-card').length===3);r.creative=document.querySelectorAll('.ic-card').length===3&&document.querySelector('#icStatus')?.textContent.includes('nenhum ciclo iniciado')}}}
if(shell){document.dispatchEvent(new KeyboardEvent('keydown',{key:' ',code:'Space',altKey:true,bubbles:true}));r.keyboard=document.activeElement?.dataset.action==='min'}await window.pywebview.api.qa_report(r);})()
""")
        if not event.wait(65):raise RuntimeError('QA UI/bridge timeout')
        if not all(result.get(k) is True for k in ['dom','aria','header','dragBinding','keyboard','creative']):raise RuntimeError('Controles ou estratégia ausentes no app real: '+str(result))
        def geometry():
            import ctypes
            from System.Windows.Forms import Screen
            n=shell.native;result['frameless']=(ctypes.windll.user32.GetWindowLongW(ctypes.c_void_p(n.Handle.ToInt64()),-16)&0x00C00000)==0
            result['round']=n.Region is not None and not n.Region.IsVisible(0,0) and n.Region.IsVisible(n.Width//2,n.Height//2)
            result['resizeEdges']=shell.edge(1,1)==(-1,-1) and shell.edge(n.ClientSize.Width-1,n.ClientSize.Height-1)==(1,1)
            result['resizeBounds']=shell.resize_bounds((100,100,1440,900),-100,-100,-1,-1)==(0,0,1540,1000)
        shell._ui(geometry)
        def maximize():
            from System.Windows.Forms import FormWindowState,Screen
            n=shell.native;result['max']=n.WindowState==FormWindowState.Maximized and n.Region is None;result['workarea']=Screen.FromHandle(n.Handle).WorkingArea.Contains(n.Bounds)
        window.run_js("document.querySelector('[data-action=max]').click()");time.sleep(.7);shell._ui(maximize)
        def restored():
            from System.Windows.Forms import FormWindowState
            n=shell.native;result['restore']=n.WindowState==FormWindowState.Normal and n.Region is not None
        window.run_js("document.querySelector('[data-action=max]').click()");time.sleep(.7);shell._ui(restored)
        def mincheck():
            from System.Windows.Forms import FormWindowState
            result['min']=shell.native.WindowState==FormWindowState.Minimized
        window.run_js("document.querySelector('[data-action=min]').click()");time.sleep(.7);shell._ui(mincheck);window.restore();time.sleep(.3)
        # Programmatic native resize and move plus actual hit-test binding; no claim of physical mouse drag.
        target=[]
        def choose_resize():
            from System.Windows.Forms import Screen
            n=shell.native;area=Screen.FromHandle(n.Handle).WorkingArea;scale=float(getattr(n,'_scale',float(getattr(n,'DeviceDpi',96))/96))
            max_w=int((area.Width-32)/scale);max_h=int((area.Height-32)/scale)
            if max_w<900 or max_h<650:raise RuntimeError(f'Área de trabalho insuficiente para resize: {area.Width}x{area.Height}, escala {scale}')
            w=min(1100,max_w);h=min(720,max_h);before=[int(n.Width),int(n.Height)]
            if abs(before[0]-int(w*scale))<8 and abs(before[1]-int(h*scale))<8:
                if w>=930:w-=30
                elif h>=680:h-=30
                elif w+20<=max_w:w+=20
                elif h+20<=max_h:h+=20
                else:raise RuntimeError('Sem margem de redimensionamento no ambiente QA')
            target.extend([w,h,scale]);result['resizeBefore']=before;result['resizeWorkarea']=[int(area.Width),int(area.Height)];result['resizeRequestedLogical']=[w,h];result['resizeScale']=scale
        shell._ui(choose_resize)
        window.resize(target[0],target[1]);time.sleep(.7)
        def resized():
            n=shell.native;after=[int(n.Width),int(n.Height)];result['resizeAfter']=after;expected=[int(target[0]*target[2]),int(target[1]*target[2])]
            result['nativeResize']=after!=result['resizeBefore'] and all(abs(a-b)<=3 for a,b in zip(after,expected)) and n.Region is not None
        shell._ui(resized)
        def screenshot():
            import ctypes
            from System.Drawing import Bitmap,Graphics
            n=shell.native;bmp=Bitmap(n.Width,n.Height);g=Graphics.FromImage(bmp);dc=g.GetHdc()
            try:ctypes.windll.user32.PrintWindow(ctypes.c_void_p(n.Handle.ToInt64()),ctypes.c_void_p(dc.ToInt64()),2)
            finally:g.ReleaseHdc(dc);g.Dispose()
            bmp.Save(str(report)+'.png');bmp.Dispose()
        shell._ui(screenshot);after=engine.detail(pid);result['projectUnchanged']=all(after[k]==before[k] for k in ['project','agents','messages','attempts']);result['providerCalls']=len(attempted);result['dispatch']=bool(engine.queue_status()['running'] or engine.queue_status()['waiting']);result['physicalDragTested']=False
        required=['dom','aria','header','dragBinding','keyboard','creative','frameless','round','resizeEdges','resizeBounds','max','workarea','restore','min','nativeResize','projectUnchanged'];result['ok']=all(result.get(k) is True for k in required) and result['providerCalls']==0 and not result['dispatch'];result['closeRequested']=True;report.write_text(json.dumps(result,indent=2),encoding='utf8');window.run_js("document.querySelector('[data-action=close]').click()")
    except Exception as e:
        result['ok']=False;result['error']=str(e);result['traceback']=traceback.format_exc();report.write_text(json.dumps(result,indent=2),encoding='utf8');window.destroy()
