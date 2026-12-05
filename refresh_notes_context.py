"""Verified play-by-play context for notes. Each successful game is saved immediately."""
import concurrent.futures,datetime,html,json,re,unicodedata,urllib.request
from pathlib import Path
FEED='https://raw.githubusercontent.com/yordimlb89/pelota-cubana-serie65-data/main/data.json'
OUT=Path('notes-context/65.json')
def get(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PCUSA-GameNotes/1.0'}),timeout=35) as r:return r.read()
def norm(s):return ''.join(c for c in unicodedata.normalize('NFD',s) if not unicodedata.combining(c)).lower().strip()
def short_name(name):
 name=name.split(' - ')[0];words=name.split();i=next((i for i,w in enumerate(words) if any(c.islower() for c in w)),None)
 if i is None:return None
 surname=words[:i];given=words[i:];prefix=[]
 for w in surname:
  prefix.append(w)
  if w not in ['DE','DEL','LA','LAS','LOS']:break
 return norm(given[0][0]+'. '+' '.join(prefix)) if prefix and given else None
def parse(raw,g,feed):
 text=html.unescape(re.sub('<[^>]+>',' ',re.sub(r'<(script|style)\b[^>]*>.*?</\1>',' ',raw,flags=re.S|re.I)))
 text=' '.join(text.split());assert 'LXV SERIE NACIONAL' in text.upper() and g['date'][:4] in text,'Wrong season'
 halves=[]
 for m in re.finditer(r'Inning\s+(\d+)\s*\((alta|baja)\)(.*?)\b(\d+) Carreras,\s*(\d+) Hits,\s*(\d+) Errores',text,re.S|re.I):
  halves.append({'inning':int(m[1]),'side':0 if m[2].lower()=='alta' else 1,'runs':int(m[4]),'hits':int(m[5]),'text':m[3]})
 assert halves,'No play by play';halves.sort(key=lambda x:(x['inning'],x['side']))
 unique={}
 for h in halves:
  k=(h['inning'],h['side'])
  assert k not in unique or unique[k]==h,'Conflicting duplicated halves'
  unique[k]=h
 halves=list(unique.values())
 indices=[(h['inning']-1)*2+h['side'] for h in halves]
 all_halves=indices==list(range(len(halves)))
 assert [sum(h['runs'] for h in halves if h['side']==i) for i in [0,1]]==g['score'],'Score mismatch'
 first=next((h for h in halves if h['runs']>0),None);assert first,'No runs'
 first_index=(first['inning']-1)*2+first['side'];assert all(i in indices for i in range(first_index+1)),'Missing early inning'
 tables=feed['reports'].get(g['reportId'],{}).get('structured',[]);reached={};onbase_complete=[]
 for side,team in enumerate([g['away'],g['home']]):
  t=next((t for t in tables if t['group']=='Bateo' and t['label']==team),None);opp=[g['home'],g['away']][side]
  pt=next((t for t in tables if t['group']=='Pitcheo' and t['label']==opp),None)
  if not t or not pt:continue
  rows=[dict(zip(t['columns'],r)) for r in t['rows'] if not r[0].lower().startswith('total')]
  if sum(int(r['H']) for r in rows)!=sum(h['hits'] for h in halves if h['side']==side):continue
  aliases={}
  for r in rows:
   alias=short_name(r['Nombre']);aliases.setdefault(alias,[]).append(r['Nombre'].split(' - ')[0])
  body=' '.join(h['text'] for h in halves if h['side']==side)
  # Only complete walk/HBP event totals can certify a zero; abbreviated names must be unique.
  events=re.findall(r'([A-ZÁÉÍÓÚÑ]\.\s+(?:(?:De|Del|La|Los|Las)\s+)*[A-ZÁÉÍÓÚÑ][\wáéíóúñü-]*)\s+recibe\s+(Base por Bolas(?: Intencional)?|Pelotazo)',body,re.I)
  pitch=[dict(zip(pt['columns'],r)) for r in pt['rows'] if not r[0].lower().startswith('total')]
  complete=all_halves and sum('Bol' in e[1] for e in events)==sum(int(r['BB']) for r in pitch) and sum('Pelotazo' in e[1] for e in events)==sum(int(r['DB']) for r in pitch)
  touched=set()
  for name,event in events:
   matches=aliases.get(norm(name),[])
   if len(matches)!=1:complete=False
   else:touched.add(matches[0])
  reached[team]={r['Nombre'].split(' - ')[0]:True if int(r['H'])>0 or r['Nombre'].split(' - ')[0] in touched else False if complete else None for r in rows}
  if complete:onbase_complete.append(team)
 return {'number':g['number'],'date':g['date'],'away':g['away'],'home':g['home'],'score':g['score'],'firstScoringTeam':[g['away'],g['home']][first['side']],'inningsComplete':all_halves,'innings':[{'inning':h['inning'],'side':h['side'],'runs':h['runs']} for h in halves],'reached':reached,'onbaseComplete':onbase_complete,'source':g['source'],'verifiedAt':datetime.datetime.now(datetime.timezone.utc).isoformat()}
def play_by_play(raw,g):
 # Only final official pages; match date and explicit visitor/home logos.
 clean=lambda s:' '.join(html.unescape(re.sub('<[^>]+>',' ',s)).split())
 text=clean(re.sub(r'<(script|style)\b[^>]*>.*?</\1>',' ',raw,flags=re.S|re.I))
 assert re.search(r'class="fs_text_info_BS"[^>]*>\s*Terminado\s*</div>',raw,re.I),'Game not final'
 assert 'LXV SERIE NACIONAL' in text.upper(),'Wrong edition'
 months=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre']
 y,m,d=map(int,g['date'].split('-'))
 assert re.search(r'\b0?'+str(d)+r',\s*'+months[m-1]+r',\s*'+str(y)+r'\b',text,re.I),'Wrong date'
 for role,team in [('LogoEqV',g['away']),('LogoEqHC',g['home'])]:
  found=re.search(r'id="MainContent_ctl00_'+role+r'"[^>]*src="[^"]*/([A-Za-z]+)\.png"',raw,re.I)
  assert found and found[1].upper()==team,'Wrong team/role'
 blocks=[]
 source_spans=bool(re.search(r'<h3\b[^>]*>\s*<span\s+class="sede"',raw,re.I))
 for match in re.finditer(r'<h2\b[^>]*>(.*?)</h2>(.*?)(?=<h2\b|$)',raw,re.S|re.I):
  h=re.search(r'Inning\s+(\d+)\s*\((alta|baja)\)',clean(match[1]),re.I)
  if not h:continue
  # Source actions carry sede spans; exclude subsequent footer/widget headings.
  actions=[clean(x) for x in re.findall(r'<h3\b[^>]*>\s*<span\s+class="sede"[^>]*>(.*?)</span>\s*</h3>',match[2],re.S|re.I)]
  if not source_spans:actions=[clean(x) for x in re.findall(r'<h3\b[^>]*>(.*?)</h3>',match[2],re.S|re.I)]
  summary=next((re.fullmatch(r'(\d+) Carreras,\s*(\d+) Hits,\s*(\d+) Errores',a) for a in actions if re.fullmatch(r'(\d+) Carreras,\s*(\d+) Hits,\s*(\d+) Errores',a)),None)
  end=actions.index(summary[0]) if summary else len(actions);plays=actions[:end]
  assert plays,'Empty inning'
  blocks.append({'inning':int(h[1]),'side':0 if h[2].lower()=='alta' else 1,'runs':int(summary[1]) if summary else None,'hits':int(summary[2]) if summary else None,'errors':int(summary[3]) if summary else None,'plays':plays})
 assert blocks,'No play by play'
 # Remove desktop/mobile copies ONLY when their entire ordered block sequences match.
 # Repeated actions and repeated inning labels within one source copy remain intact.
 if len(blocks)%2==0:
  half=len(blocks)//2;left,right=blocks[:half],blocks[half:]
  if [(b['inning'],b['side']) for b in left]==[(b['inning'],b['side']) for b in right]:
   assert left==right,'Conflicting inning copies'
   blocks=left
 counts={}
 for b in blocks:
  key=(b['inning'],b['side']);counts[key]=counts.get(key,0)+1
 for i,b in enumerate(blocks):
  if counts[(b['inning'],b['side'])]>1:b['sourceFragment']=i
 return sorted(blocks,key=lambda b:(b['inning'],b['side']))

def narrative_issues(plays,g):
 issues=[]
 if any(h['runs'] is None for h in plays):issues.append('missing-summary')
 if any(h['inning']<1 or h['side'] not in [0,1] for h in plays):issues.append('invalid-inning')
 if len({(h['inning'],h['side']) for h in plays})!=len(plays):issues.append('duplicate-inning-fragments')
 if [(h['inning']-1)*2+h['side'] for h in plays]!=list(range(len(plays))):issues.append('missing-inning')
 if not issues and [sum(h['runs'] for h in plays if h['side']==i) for i in [0,1]]!=g['score']:issues.append('score-mismatch')
 return issues

"""Independent official scoreboard; no reconstruction from narrative or final totals."""
import re,hashlib
from lxml import html as lxml_html

def extract_line_score(raw,g):
 d=lxml_html.fromstring(raw);clean=lambda x:' '.join(x.text_content().split())
 text=' '.join(d.text_content().split());assert 'LXV SERIE NACIONAL' in text.upper(),'Wrong edition'
 assert d.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," fs_text_info_BS ") and normalize-space(.)="Terminado"]'),'Game not final'
 months=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];y,m,day=map(int,g['date'].split('-'))
 assert re.search(r'\b0?'+str(day)+r',\s*'+months[m-1]+r',\s*'+str(y)+r'\b',text,re.I),'Wrong date'
 for role,team in [('LogoEqV',g['away']),('LogoEqHC',g['home'])]:
  found=d.xpath('//*[@id="MainContent_ctl00_'+role+'"]/@src');assert len(found)==1 and re.search(r'/'+team+r'\.png$',found[0],re.I),'Wrong team/role'
 copies=[];literal=[]
 for container in d.xpath('//div[div/div[contains(concat(" ",normalize-space(@class)," ")," f-left ")]]'):
  rows=[[clean(c)for c in row.xpath('./div[contains(concat(" ",normalize-space(@class)," ")," f-left ")]')]for row in container.xpath('./div')]
  if len(rows)!=3 or not rows[0] or rows[0]!=[str(i+1)for i in range(len(rows[0]))]:continue
  # Explicit team abbreviations appear in the sibling scoreboard column; their order is away/home.
  roles=container.getparent().xpath('.//span[contains(concat(" ",normalize-space(@class)," ")," topBarSiglasScore ")]');roles=[clean(v)for v in roles]
  assert roles==[g['away'],g['home']],f'Wrong scoreboard roles {roles}'
  assert all(len(r)==len(rows[0])for r in rows),'Unequal scoreboard columns'
  parsed=[]
  for r in rows[1:]:
   assert all(re.fullmatch(r'\d+',v)or v in ['','-','X','x']for v in r),'Unknown scoreboard cell'
   parsed.append([int(v)if re.fullmatch(r'\d+',v)else None for v in r])
  assert all(v is not None for v in parsed[0]),'Unplayed visitor inning'
  missing=[i for i,v in enumerate(parsed[1])if v is None]
  assert not missing or missing==[len(parsed[1])-1] and g['score'][1]>g['score'][0],'Unresolved home inning'
  assert [sum(v for v in r if v is not None)for r in parsed]==g['score'],'Scoreboard does not reconcile with final'
  copies.append(parsed);literal.append(rows)
 assert copies,'No independent scoreboard'
 assert all(c==copies[0]for c in copies),'Conflicting scoreboard copies'
 away,home=copies[0];halves=[{'inning':i+1,'side':s,'runs':row[i]}for i in range(len(away))for s,row in enumerate([away,home])if row[i]is not None]
 assert [(h['inning']-1)*2+h['side']for h in halves]==list(range(len(halves))),'Noncontiguous played halves'
 return {'source':'official-scoreboard','url':g['source'],'sourceSha256':hashlib.sha256(raw.encode()).hexdigest(),'date':g['date'],'away':g['away'],'home':g['home'],'score':g['score'],'innings':list(range(1,len(away)+1)),'awayRuns':away,'homeRuns':home,'halves':halves,'verifiedCopies':len(copies),'originalCells':literal,'complete':True}

# A new incomplete source must not retain calculations from an older narrative.
DERIVED_CONTEXT = ('firstScoringTeam','inningsComplete','innings','reached','onbaseComplete')
def refreshed_game(raw, g, feed, prior):
 plays=play_by_play(raw,g)
 same=all(prior.get(k)==g.get(k) for k in ('number','date','away','home','score'))
 result=prior.copy() if same else {}
 result.update({k:g[k] for k in ('number','date','away','home','score','source')})
 for key in DERIVED_CONTEXT:result.pop(key,None)
 try:
  result.update(parse(raw,g,feed));result.pop('contextError',None)
 except AssertionError as e:result['contextError']=str(e)
 try:
  result['lineScore']=extract_line_score(raw,g);result.pop('lineScoreError',None)
 except AssertionError as e:
  # The prior independent, verified scoreboard is still evidence for the same game.
  if not (same and prior.get('lineScore',{}).get('complete')):result.pop('lineScore',None)
  result['lineScoreError']=str(e)
 issues=narrative_issues(plays,g)
 result.update(playByPlay=plays,playByPlayIssues=issues,verifiedAt=datetime.datetime.now(datetime.timezone.utc).isoformat())
 result['sourceSha256']=hashlib.sha256(raw.encode()).hexdigest()
 line=result.get('lineScore') or {}
 official={(h['inning'],h['side']):h['runs'] for h in line.get('halves',[])}
 comparisons=[]
 for h in plays:
  expected=official.get((h['inning'],h['side']))
  status='unknown' if expected is None else 'missing-summary' if h['runs'] is None else 'match' if h['runs']==expected else 'conflict'
  comparisons.append({'inning':h['inning'],'side':h['side'],'narrativeRuns':h['runs'],'scoreboardRuns':expected,'status':status})
 if any(h['status']=='conflict' for h in comparisons):issues.append('scoreboard-half-mismatch')
 if official and set(official)!={(h['inning'],h['side']) for h in plays}:issues.append('scoreboard-half-missing')
 result['narrativeAudit']={'version':1,'halves':comparisons,'scoreboardComplete':bool(line.get('complete')),'derivedContextValid':'contextError' not in result}
 return result

def main():
 feed=json.loads(get(FEED));feed=feed.get('feed',feed)
 old=json.loads(OUT.read_text()) if OUT.exists() else {'schema':1,'edition':65,'games':{}}
 jobs=[g for g in feed['snapshot']['games'] if g.get('score') and len(g['score'])==2 and g['score'][0]!=g['score'][1] and g.get('reportId') and (str(g['number']) not in old['games'] or 'playByPlay' not in old['games'][str(g['number'])] or 'lineScore' not in old['games'][str(g['number'])] or old['games'][str(g['number'])].get('narrativeAudit',{}).get('version')!=1 or old['games'][str(g['number'])].get('playByPlayIssues') or old['games'][str(g['number'])]['score']!=g['score'] or old['games'][str(g['number'])].get('date')!=g['date'] or g['date']>=(datetime.datetime.now(datetime.timezone.utc).date()-datetime.timedelta(days=3)).isoformat())]
 errors=[]
 def work(g):
  raw=get(g['source']).decode('utf-8')
  result=refreshed_game(raw,g,feed,old['games'].get(str(g['number']),{}))
  return g,result
 def save():
  old['checkedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat();old['failures']=errors;OUT.parent.mkdir(parents=True,exist_ok=True);tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(old,ensure_ascii=False,separators=(',',':'))+'\n');tmp.replace(OUT)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  tasks={pool.submit(work,g):g for g in jobs}
  for task in concurrent.futures.as_completed(tasks):
   g=tasks[task]
   try:_,v=task.result();old['games'][str(g['number'])]=v;save();print('Verified',g['number'],flush=True)
   except Exception as e:errors.append({'game':g['number'],'error':str(e)});print('Pending',g['number'],str(e),flush=True)
 save();print('Context',len(old['games']),'verified;',len(errors),'pending',flush=True)
if __name__=='__main__':main()
