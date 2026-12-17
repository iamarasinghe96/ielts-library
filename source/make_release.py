#!/usr/bin/env python3
"""Build the self-updating release.

usage: make_release.py <site dir> <out dir>
writes:
  <out>/app/app.html      the full app (what the loader runs)
  <out>/app/version.txt   build id; the loader compares it with its cached copy
  <out>/IELTS GT Mock.html  the small loader people keep on their computer
                            (it also carries a copy of the app, used if GitHub can't be reached)
"""
import os, sys, subprocess, datetime, html as H

site, out = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
build = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=11))).strftime('%Y%m%d-%H%M%S')
os.makedirs(os.path.join(out, 'app'), exist_ok=True)
tmp = os.path.join(out, 'app', '_tmp.html')
subprocess.run([sys.executable, os.path.join(here, 'build_offline.py'), site, tmp], check=True, stdout=subprocess.DEVNULL)
app = open(tmp, encoding='utf-8').read(); os.remove(tmp)
app = app.replace('<title>IELTS GT mock tests (offline copy)</title>', '<title>IELTS GT mock tests</title>')
mark = f'<script>window.__APP_BUILD="{build}";</script>'
i = app.index('<head>') + len('<head>')
app = app[:i] + mark + app[i:]
open(os.path.join(out, 'app', 'app.html'), 'w', encoding='utf-8').write(app)
open(os.path.join(out, 'app', 'version.txt'), 'w').write(build + '\n')

REPO = 'iamarasinghe96/ielts-library'
loader = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>IELTS GT mock tests</title>
<style>body{font:17px/1.5 system-ui,Segoe UI,Arial,sans-serif;color:#111;background:#fff;margin:0;display:grid;place-items:center;min-height:100vh}#m{color:#555}</style>
</head><body><p id="m">Loading the latest version…</p>
<script type="text/plain" id="fallback" data-build="__BUILD__">__APP64__</script>
<script>
(async()=>{
  const API='https://api.github.com/repos/__REPO__/contents/app/';
  const say=t=>{const m=document.getElementById('m');if(m)m.textContent=t};
  const wait=(p,ms)=>Promise.race([p,new Promise((_,no)=>setTimeout(()=>no(Error('timeout')),ms))]);
  const db=()=>new Promise((ok,no)=>{const r=indexedDB.open('gtm-shell',1);r.onupgradeneeded=()=>r.result.createObjectStore('kv');r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)});
  const get=async k=>{const d=await db();return new Promise(ok=>{const q=d.transaction('kv').objectStore('kv').get(k);q.onsuccess=()=>ok(q.result);q.onerror=()=>ok(null)})};
  const put=async(k,v)=>{const d=await db();return new Promise(ok=>{const t=d.transaction('kv','readwrite');t.objectStore('kv').put(v,k);t.oncomplete=ok;t.onerror=ok})};
  const raw=async(name,ms)=>{const r=await wait(fetch(API+name+'?ref=main&t='+Date.now(),{headers:{Accept:'application/vnd.github.raw'},cache:'no-store'}),ms);if(!r.ok)throw Error('HTTP '+r.status);return r.text()};
  const fb=document.getElementById('fallback');
  const local={build:fb.dataset.build,html:new TextDecoder().decode(Uint8Array.from(atob(fb.textContent.trim()),c=>c.charCodeAt(0)))};
  let best=local;
  try{const c=await get('app');if(c&&c.html&&c.build>best.build)best=c}catch{}
  try{
    const v=(await raw('version.txt',6000)).trim();
    if(v&&v!==best.build&&v>best.build){
      say('Updating to the latest version…');
      const html=await raw('app.html',30000);
      if(html.includes('window.__APP_BUILD="'+v+'"')){best={build:v,html};try{await put('app',best)}catch{}}
    }
  }catch(e){/* offline or GitHub busy: use the newest copy we have */}
  const html=best.html.replace('<head>','<head><script>window.__FROM_LIB=true;<\/script>');
  document.open();document.write(html);document.close();
})();
</script>
</body></html>
'''
loader = (loader.replace('__REPO__', REPO).replace('__BUILD__', build)
          .replace('__APP64__', __import__('base64').b64encode(app.encode('utf-8')).decode()))
open(os.path.join(out, 'IELTS GT Mock.html'), 'w', encoding='utf-8').write(loader)
print('build', build, 'app', len(app), 'loader', len(loader))
