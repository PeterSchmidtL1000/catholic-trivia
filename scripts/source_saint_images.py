import json, pathlib, urllib.request, urllib.parse, time, re
ROOT=pathlib.Path(__file__).resolve().parent.parent
manifest=json.loads((ROOT/'guess-the-saint.json').read_text())
bank=json.loads((ROOT/'questions.json').read_text())
headers={'User-Agent':'CatholicTrivia/1.0 (https://github.com/PeterSchmidtL1000/catholic-trivia)'}
def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=45) as r: return r.read()
        except Exception:
            if attempt==2: raise
            time.sleep(3*(attempt+1))
def api(host,params):
    return json.loads(get('https://'+host+'/w/api.php?'+urllib.parse.urlencode(dict(params,format='json',formatversion=2))))
def clean(s):
    return re.sub('<[^>]+>','',s or '')
out=ROOT/'saint-images'
out.mkdir(exist_ok=True)
ready={}
visual=json.loads((ROOT/'visual-questions.json').read_text())
manifest['saints'].extend(visual)
for s in manifest['saints']:
    try:
        p=api('en.wikipedia.org',{'action':'query','titles':s['title'],'redirects':1,'prop':'pageprops'})['query']['pages'][0]
        qid=p['pageprops']['wikibase_item']
        entity=json.loads(get('https://www.wikidata.org/wiki/Special:EntityData/'+qid+'.json'))['entities'][qid]
        candidates=entity['claims']['P18']
        for claim in candidates:
            name=claim['mainsnak']['datavalue']['value']
            page=api('commons.wikimedia.org',{'action':'query','titles':'File:'+name,'prop':'imageinfo','iiprop':'url|extmetadata','iiurlwidth':640})['query']['pages'][0]
            info=page['imageinfo'][0]; meta=info.get('extmetadata',{})
            val=lambda k:clean(meta.get(k,{}).get('value',''))
            license=val('LicenseShortName')
            if not (license.startswith(('CC BY','CC0','Public domain','PDM'))): continue
            if 'ND' in license: continue
            url=info.get('thumburl',info['url'])
            ext=pathlib.PurePosixPath(urllib.parse.urlparse(url).path).suffix.lower()
            if ext not in ('.jpg','.jpeg','.png','.webp'): continue
            path=out/(s['id']+ext)
            path.write_bytes(get(url))
            ready[s['id']]={'id':s['id'],'category':s.get('category','Guess the Saint'),'difficulty':s['difficulty'],'type':'standard','question':s.get('question','Which saint is depicted in this image?'),'answers':list(dict.fromkeys(s['answers']+([] if 'category' in s else ['St '+x for x in s['answers']]+['Saint '+x for x in s['answers']]))),'source':info['descriptionurl']+' | '+license+' | '+val('Artist'),'fact':s['fact'],'points':1,'images':['./saint-images/'+path.name],'verification':'reference_pending'}
            break
        time.sleep(.5)
    except Exception as e: print(s['title'],str(e))
questions=list(ready.values())
for b in manifest['brains']:
    if not all(i in ready for i in b['saints']): continue
    items=[ready[i] for i in b['saints']]
    questions.append({'id':b['id'],'category':'Guess the Saint','difficulty':'hard','type':'brainbuster','question':'Identify the three saints pictured, in order.','answers':['; '.join(q['answers'][0] for q in items)],'components':[q['answers'] for q in items],'source':' | '.join(q['source'] for q in items),'fact':' '.join(q['answers'][0]+': '+q['fact'] for q in items),'points':3,'images':[q['images'][0] for q in items],'verification':'reference_pending'})
print('Resolved',len(questions),'of 100 questions')
if len(questions)<85: raise SystemExit('Too few images resolved; no question bank update published.')
bank=[q for q in bank if q['id'] not in {x['id'] for x in questions}]
if set(q['id'] for q in bank)&set(q['id'] for q in questions): raise SystemExit('Question ID collision')
(ROOT/'questions.json').write_text(json.dumps(bank+questions,ensure_ascii=False,indent=2)+'\n')
