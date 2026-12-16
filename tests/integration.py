"""Run with python tests/integration.py using Playwright and Chromium."""
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import threading,shutil,tempfile
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
    target=Path(tmp)/'Training'
    target.mkdir()
    for asset in ['index.html','sw.js','manifest.json','icon-192.png','icon-512.png']:
        shutil.copy(root/asset,target)
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=tmp))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    ctx=browser.new_context(**pw.devices['iPhone 13'])
    p=ctx.new_page()
    errors=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.goto(f'http://127.0.0.1:{server.server_port}/Training/')
    assert not errors,errors
    p.wait_for_function('!!navigator.serviceWorker.controller')
    p.click('#coachLink',timeout=3000)
    p.click('#buildSession',timeout=3000)
    assert p.locator('#proposal article').count()==4
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    print(p.evaluate("""()=>{
      const check=(v,msg)=>{if(!v) throw Error(msg)}
      const now=new Date(2026,0,1,13);
      const set={kg:'40,5',reps:'10',rpe:'7',done:true};
      const h={title:'Test',records:[],date:now.toISOString(),blocks:[['A',600,2,60,['DB Row · 10']]],sets:{'0-0':[set,{...set,kg:'100',done:false}]},attempts:[{sets:{'0-0':[set]}}]};
      const log=trainingLog([h],now);
      check(log.length===2 && log[0].kg===40.5,'series');
      check(periods(log,now,true)[5].volume===810 && periods(log,now,false)[5].peak===40.5,'charts');
      check(loadGuide(log).includes('41,5') && loadGuide([{...log[0],rpe:10}]).includes('38,4'),'RPE');
      check(!loadGuide([{...log[0],rpe:0}]).includes('41,5'),'missing RPE');
      let count=0;
      for(const minutes of [20,35,50]) for(const level of ['Inicial','Intermedio'])
      for(const goal of ['Fuerza','Hipertrofia','Resistencia']) for(const energy of ['Baja','Normal'])
      for(const gear of ['Peso corporal','Mancuernas','Gimnasio']){
        const {plan}=makeSession(log,{minutes,level,goal,energy,gear},now);
        check(validPlan(plan) && plan.blocks.reduce((v,b)=>v+b[1],0)===60*minutes,'plan');
        for(const v of plan.blocks.slice(1,3).flatMap(b=>b[4])){
          const x=lookup(v);
          check(x && (x.equipment==='Peso corporal'||energy!=='Baja'&&(gear==='Gimnasio'||gear===x.equipment)),v);
        }
        count++;
      }
      localStorage.setItem(historyKey,JSON.stringify([{...h,date:new Date().toISOString()}]));
      refreshCoach();
      check($('stats').textContent.includes('DB Row') && $('body').textContent.includes('2 series'),'map');
      check(validateBackup(backupPayload()).history.length===1,'backup');
      return count+' sessions';
    }"""))
    p.locator('#proposal button').first.click()
    p.locator('#proposal button').last.click()
    assert p.locator('#activeBlock').is_visible()
    server.shutdown()
    server.server_close()
    ctx.set_offline(True)
    p.reload()
    print(p.evaluate("""async()=>{
      library();
      const urls=new Set();
      for(const {name} of LIB){
        const card=[...$('libraryResults').querySelectorAll('details')].find(el=>el.querySelector('summary').textContent===name);
        const im=card?.querySelector('img');
        if(!im||infoCard(name,0,0).querySelector('img')?.src!==im.src)throw Error(name);
        await im.decode();urls.add(im.src);
        card.querySelector('.pilot-anatomy button').click();
        const d=document.querySelector('dialog[open]');
        await d.querySelector('img').decode();
        d.querySelectorAll('button')[1].click();
        if(d.querySelector('img').style.minWidth!==im.naturalWidth+'px')throw Error('zoom '+name);
        d.querySelector('button').click();
      }
      if(urls.size!==62||plans().length===0)throw Error('catalog or plans');
      return [urls.size,await caches.keys()];
    }"""))
    assert not errors,errors
