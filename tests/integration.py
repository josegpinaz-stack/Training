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
    p.click('#profileLink',timeout=3000)
    p.fill('[name=nickname]','Ana')
    p.fill('[name=age]','34')
    p.fill('[name=weight]','67.5')
    p.fill('[name=height]','172')
    p.fill('[name=notes]','Evitar sentadillas')
    p.select_option('#baseChoices [name=goal]','HYROX')
    p.select_option('#pickMove','Air Squats')
    p.click('#avoid')
    p.select_option('#pickMove','DB Row')
    p.click('#prefer')
    p.click('#addMark')
    p.locator('#benchmarks input').first.fill('5 km')
    p.locator('#benchmarks input').last.fill('23 min')
    p.evaluate("document.querySelectorAll('#trainingDays button')[(new Date().getDay()+6)%7].click()")
    p.click('#athleteForm .primary')
    assert p.evaluate("readProfile().weight===67.5 && favorites().includes('DB Row')"),errors
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    print(p.evaluate('''()=>{
      const check=(v,msg)=>{if(!v)throw Error(msg)};
      const now=new Date(),day=localDay(now),next=new Date(now),week=new Date(now);
      next.setDate(next.getDate()+1);week.setDate(week.getDate()+7);
      dailySession(now);dailySession(now);
      const today=plans().filter(p=>p.autoDate===day);
      check(today.length===1 && today[0].title.includes('HYROX'),'automatic');
      check(!JSON.stringify(today[0].blocks).includes('Air Squats'),'exclusions');
      dailySession(next);
      check($('dailyCard').textContent.includes('Descanso'),'rest day');
      dailySession(week);dailySession(week);
      check(plans().filter(p=>p.autoDate===localDay(week)).length===1,'new week');
      dailySession(now);
      return 'automatic OK';
    }'''))
    p.select_option('#baseChoices [name=goal]','Perder grasa')
    p.select_option('#baseChoices [name=minutes]','60')
    p.click('#athleteForm .primary')
    assert 'Perder grasa · 60 min' in p.locator('#dailyCard').text_content()
    p.click('#profileStatus button')
    p.click('#buildSession')
    assert 'por ronda' in p.locator('#proposal').inner_text()
    assert 'Cardio moderado' in p.locator('#proposal').inner_text()
    p.select_option('#preferences [name=minutes]','20')
    assert p.evaluate("backupPayload().coach.marks[0].result==='23 min'")
    p.click('#buildSession')
    assert 'Air Squats' not in p.locator('#proposal').inner_text()
    p.reload()
    p.click('#tabs [data-go=home]')
    p.click('#profileLink')
    assert p.input_value('[name=notes]')=='Evitar sentadillas'
    assert p.input_value('#baseChoices [name=minutes]')=='20'
    p.click('#tabs [data-go=home]')
    p.click('#coachLink',timeout=3000)
    p.click('#buildSession',timeout=3000)
    assert p.locator('#proposal article').count()==5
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
      for(const minutes of [20,35,50,60]) for(const level of ['Inicial','Intermedio','Avanzado'])
      for(const goal of ['Fuerza','Hipertrofia','Resistencia','HYROX','Perder grasa']) for(const energy of ['Baja','Normal'])
      for(const gear of ['Peso corporal','Mancuernas','Gimnasio']){
        const {plan}=makeSession(log,{minutes,level,goal,energy,gear},now);
        check(validPlan(plan) && plan.blocks.reduce((v,b)=>v+b[1],0)===60*minutes,'plan');
        for(const [,seconds,rounds,rest,list] of plan.blocks.slice(1,3)){
          const perMove=(seconds-rest*(rounds-1))/rounds/list.length;
          check(perMove>=40 && perMove<=65,'round timing');
        }
        if(goal==='Perder grasa' && energy==='Normal') check(plan.blocks.some(b=>b[0]==='Cardio moderado'),'cardio');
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
    p.once('dialog',lambda dialog: dialog.accept())
    p.click('#next')
    assert 'por ronda' in p.locator('#clockLabel').inner_text()
    assert p.locator('#clock').inner_text() in p.locator('#clockLabel').inner_text()
    print(p.evaluate("""()=>{
      const check=(v,msg)=>{if(!v) throw Error(msg)};
      const now=new Date(), next=new Date();
      next.setDate(now.getDate()+1);
      const session={date:localDay(now),title:'Primera',blocks:[['A',600,2,60,['DB Row'],'rounds']]};
      const batch=[session,{...session,title:'Segunda',date:localDay(next)}];
      const count=plans().length;
      $('routineInput').value=JSON.stringify({sessions:batch});
      importPlan();importPlan();
      check(plans().length===count+2 && $('dailyCard').textContent.includes('Primera'),'import');
      const active=title;
      dailySession(next);
      check($('dailyCard').textContent.includes('Segunda')&&title===active,'rollover');
      let rejected=false;
      try{importSchedule([session,session])}catch{rejected=true}
      check(rejected&&plans().length===count+2,'duplicate');
      return 'calendar OK';
    }"""))
    server.shutdown()
    server.server_close()
    ctx.set_offline(True)
    p.reload()
    p.wait_for_selector('#dailyCard')
    assert 'Primera' in p.locator('#dailyCard').inner_text()
    print(p.evaluate("""async()=>{
      library();
      const urls=new Set();
      for(const {name} of LIB){
        const card=[...$('libraryResults').querySelectorAll('details')].find(el=>el.querySelector('summary').textContent.replace('★ ','')===name);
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
    print(p.evaluate("""()=>{
      const next=new Date();
      next.setDate(next.getDate()+14);
      s.e=120;
      const previous=title;
      dailySession(next);
      dailySession(next);
      if(plans().filter(p=>p.autoDate===localDay(next)).length!==1 ||
          title!==previous || s.e!==120 || !$('dailyCard').textContent.includes('en curso')) throw Error('offline session');
      return 'offline automatic OK';
    }"""))
    assert not errors,errors
