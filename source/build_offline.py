import json,base64,sys,os
root=sys.argv[1]; out=sys.argv[2]
files=['tests/index.json','data/cards.json','data/part1.json','data/descriptors.json','data/task2.json','data/letters.json']
cat=json.load(open(os.path.join(root,'tests/index.json')))
files+= [c['file'] for c in cat]
data={}
for f in files:
    d=json.load(open(os.path.join(root,f)))
    if f.startswith('tests/') and isinstance(d,dict):
        for pt in d.get('parts',[]):
            for g in pt.get('groups',[]) or []:
                img=g.get('image')
                if img and not img.startswith('data:'):
                    g['image']='data:image/svg+xml;base64,'+base64.b64encode(open(os.path.join(root,img),'rb').read()).decode()
    data[f]=d
html=open(os.path.join(root,'index.html'),encoding='utf-8').read()
blob=json.dumps(data,ensure_ascii=False).replace('<','\\u003c')
tag='<script>window.__GTM_DATA='+blob+';</script>\n'
marker='<script type="module">'
assert html.count(marker)==1
html=html.replace(marker,tag+marker)
html=html.replace('<title>IELTS GT mock tests</title>','<title>IELTS GT mock tests (offline copy)</title>')
open(out,'w',encoding='utf-8').write(html)
print(len(html))
