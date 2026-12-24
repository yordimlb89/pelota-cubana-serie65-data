"""Deterministic Series 65 import. Run before publishing; no AI calls.
Requires lxml. Use --stats-only to refresh totals without fetching games or standings.
Rejects other tournaments and incomplete team imports before replacing saved data.
"""
import copy,signal,datetime,gzip,hashlib,json,os,pathlib,re,sys,time,unicodedata,urllib.request
from lxml import html
from audit import validate_box,apply_audit
from download_pool import download_batch,ATTEMPT_TIMEOUTS
ROOT=pathlib.Path(__file__).resolve().parent; CACHE=pathlib.Path(os.environ.get('SERIE65_CACHE_DIR', str(ROOT/'.serie65-progress')));CACHE.mkdir(parents=True,exist_ok=True)
BASE='https://www.beisbolcubano.cu/'; NOW=datetime.datetime.now(datetime.timezone.utc).isoformat()
USE_CACHE='--cached' in sys.argv
STATS_ONLY='--stats-only' in sys.argv
CACHE_ROOT=CACHE
STOP=False
DEADLINE=time.monotonic()+75*60
def stop_requested(signum,frame):
 global STOP
 STOP=True
 print('Stopping downloads; keeping the latest checkpoint',flush=True)
signal.signal(signal.SIGTERM,stop_requested)
previous_path=ROOT/'data.json'
previous_data={}
for candidate in ([previous_path] if STATS_ONLY else [previous_path,CACHE_ROOT/'checkpoint.json']):
 try:
  value=json.loads(candidate.read_text())
  if value.get('schema')==1 and value.get('snapshot',{}).get('edition')==65 and isinstance(value.get('reports'),dict) and value['snapshot'].get('updatedAt','')>=previous_data.get('snapshot',{}).get('updatedAt',''):previous_data=value
 except (OSError,ValueError):pass
failures=[]
def failed(key,exc):
 failures.append({'key':key,'error':str(exc)[:500],'checkedAt':NOW})
 print(f'::warning::Pending {key}: {exc}',flush=True)
def atomic_json(path,value):
 tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n');tmp.replace(path)
from zoneinfo import ZoneInfo
if not USE_CACHE:
 CACHE=CACHE/datetime.datetime.now(ZoneInfo('America/New_York')).date().isoformat()
 CACHE.mkdir(parents=True,exist_ok=True)
 if (CACHE/'complete').exists():
  for old in CACHE.glob('*.html'):old.unlink()
  (CACHE/'complete').unlink()
TEAMS={'ART':'Artemisa','IJV':'Isla de la Juventud','PRI':'Pinar del Río','IND':'Industriales','MAY':'Mayabeque','VCL':'Villa Clara','MTZ':'Matanzas','CFG':'Cienfuegos','SSP':'Sancti Spíritus','CMG':'Camagüey','CAV':'Ciego de Ávila','LTU':'Las Tunas','HOL':'Holguín','GRA':'Granma','GTM':'Guantánamo','SCU':'Santiago de Cuba'}
def fetch(key,path,validate=None,refresh=False):
 f=CACHE/(key+'.html')
 def parse(raw):
  d=html.fromstring(raw)
  for x in d.xpath('//script|//style'):x.drop_tree()
  assert 'LXV SERIE NACIONAL' in plain(d).upper(),f'Wrong tournament: {key}'
  if validate is not None:validate(d)
  return d
 if f.exists() and not refresh:
  try:
   d=parse(f.read_bytes())
   print(f'Resuming {key} from saved progress',flush=True)
   return d
  except (AssertionError,ValueError,html.etree.ParserError) as exc:
   print(f'Discarding invalid saved page {key}: {exc}',flush=True)
   f.unlink()
 for attempt, request_timeout in enumerate(ATTEMPT_TIMEOUTS):
  if STOP or time.monotonic()>=DEADLINE:raise RuntimeError('Time budget reached; retry next run')
  try:
   print(f'Fetching {key}, attempt {attempt+1}/2: {BASE+path}',flush=True)
   with urllib.request.urlopen(BASE+path,timeout=request_timeout) as r:raw=r.read()
   d=parse(raw)
   tmp=f.with_suffix('.tmp');tmp.write_bytes(raw);tmp.replace(f)
   return d
  except Exception as exc:
   print(f'Failed {key}: {exc}',flush=True)
   if attempt==1:raise RuntimeError(f'Unable to validate {BASE+path} after 2 attempts: {exc}') from exc
   time.sleep(5*(attempt+1))
def plain(x):return ' '.join(x.text_content().split())
def cell(x):
 text=plain(x)
 if not text:
  links=x.xpath('.//a[contains(@href,"eq=")]/@href')
  if links:text=re.search(r'eq=([^&]+)',links[0])[1]
 return text

def tables(d,team=None,game=None):
 result=[]
 for t in d.xpath('//table'):
  ident=t.get('id',''); rows=t.xpath('./tr|./tbody/tr');data=[r for r in rows if 'dxgvDataRow' in r.get('class','')];heads=[r for r in rows if r.xpath('./td[contains(@class,"dxgvHeader")]|./th')]
  if not data or not heads or '_Total_' in ident:continue
  columns=[cell(c) for c in heads[0]];keep=[i for i,c in enumerate(columns) if c];columns=[columns[i] for i in keep];values=[[cell(r[i]) for i in keep] for r in data if len(r)>=max(keep,default=0)+1]
  if not columns or not values:continue
  group='Bateo' if 'Bateo' in ident else 'Pitcheo' if 'Pitcheo' in ident or '_Pitch_' in ident else 'Defensa' if 'Fildeo' in ident else 'Posiciones' if 'Posiciones' in ident else None
  if not group:continue
  if team:
   columns[0]='Nombre';columns.insert(1,'Equipo');values=[r[:1]+[team]+r[1:] for r in values]
  if game:
   if 'BoxScore' not in ident:continue
   columns[0]='Nombre';label=game['away'] if '_VS_' in ident else game['home']
  else:label='Individual · Serie 65' if team else ('Occidente' if '_Grupos_0_' in ident else 'Oriente') if group=='Posiciones' else 'Colectivo · Serie 65'
  result.append({'columns':columns,'rows':values,'group':group,'label':label})
 return result

def read(p):return json.loads(gzip.decompress(p.read_bytes()))
def write(p,d):p.write_bytes(gzip.compress(json.dumps(d,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
def uid(key):return hashlib.sha256(('snb:65:clasificatoria:'+key).encode()).hexdigest()[:20]
def norm(s):return ''.join(c for c in unicodedata.normalize('NFD',s) if not unicodedata.combining(c)).lower().strip()
# PDF reports are a supplementary verification source; never add their cumulative
# totals to the HTML cumulative tables. Validate edition 65 before using any report.
SUPPLEMENTARY_SOURCE=BASE+'descargar_Info'
def load_calendar():
 calendar=fetch('calendar','general/calendario',refresh=not USE_CACHE);games=[]
 for day in calendar.xpath('//li[starts-with(@id,"Gameday_")]'):
  date=datetime.datetime.strptime(day.get('id')[8:],'%Y%m%d').date().isoformat()
  for a in day.xpath('.//a[contains(@href,"idJuego")]'):
   gid=int(re.search(r'idJuego=(\d+)',a.get('href'))[1]);codes=[plain(s) for s in a.xpath('./span[contains(@class,"visible-xs")]')];assert len(codes)==2
   value=plain(a.xpath('./span[contains(@class,"resultado")]')[0]);score=re.fullmatch(r'(\d+)\s*-\s*(\d+)',value)
   # The official calendar uses 0-0 for unplayed games, not final results.
   if score and int(score[1])==0 and int(score[2])==0:score=None;value=''
   games.append({'id':f'snb65-clasificatoria-{gid}','number':gid,'date':date,'away':codes[0],'home':codes[1],'awayName':TEAMS[codes[0]],'homeName':TEAMS[codes[1]],'score':[int(score[1]),int(score[2])] if score else None,'time':value if not score else '', 'venue':plain(a.xpath('./span[contains(@class,"sede")]')[0]),'reportId':uid('game:'+str(gid)) if score else None,'source':BASE+'estadisticas/BoxScore?idJuego='+str(gid)})
 assert len(games)>300 and len({g['id'] for g in games})==len(games)
 return games
if STATS_ONLY:
 # Use the committed archive only. A stale checkpoint must never replace a game.
 games=copy.deepcopy(previous_data['snapshot']['games'])
 assert games and previous_data['reports'], 'Missing saved Serie 65 archive'
 reviewed_results={}
else:
 try:games=load_calendar()
 except Exception as exc:
  failed('calendar',exc)
  games=copy.deepcopy(previous_data.get('snapshot',{}).get('games',[]))
  if not games:raise
  for g in games:g['reportId']=uid('game:'+str(g['number'])) if g.get('score') is not None else None
 # Verified daily bulletin: explicit game numbers, team roles and final scores.
 # The official calendar may still show these completed games as 0-0.
 # Bulletin PARTE No 43 (dated by actual games, 2026-11-26), checked against
 # beisbolencuba.com/series/serie-nacional-beisbol-2026-2027/clasificatoria/resultados-26-de-noviembre-de-2026.html.
 # Never overwrite a conflicting score or team identity; flag it for review.
 reviewed_results={
  317:('GTM','SSP',[5,1]), 322:('MTZ','IND',[0,7]),
  323:('IJV','MAY',[8,3]), 324:('PRI','VCL',[10,9]),
  329:('CFG','ART',[8,4]), 332:('PRI','VCL',[0,3]),
 }
 reviewed_results.update({321:('CFG','ART',[8,4]),325:('GTM','SSP',[3,5]),326:('SCU','CAV',[7,6]),335:('HOL','CMG',[10,6]),336:('GRA','LTU',[13,14])})
 reviewed_results.update({334:('SCU','CAV',[2,3]),337:('ART','CFG',[5,0]),338:('IND','MTZ',[1,8]),339:('MAY','IJV',[8,2]),340:('VCL','PRI',[3,4]),341:('SSP','GTM',[8,2]),342:('CAV','SCU',[19,3]),343:('CMG','HOL',[16,10]),344:('LTU','GRA',[7,4])})
 # PARTE No 46: printed 346-353 map to web IDs 345-352 by date and teams.
 reviewed_results.update({345:('ART','CFG',[5,12]),346:('IND','MTZ',[13,7]),347:('MAY','IJV',[11,4]),348:('VCL','PRI',[4,5]),349:('SSP','GTM',[11,0]),350:('CAV','SCU',[8,0]),351:('CMG','HOL',[5,4]),352:('LTU','GRA',[7,8])})
 reviewed_results.update({353:('IND','PRI',[3,0]),354:('MAY','CFG',[4,8]),355:('GRA','LTU',[6,16]),356:('CAV','HOL',[1,5])})
 # Parte 57: the postponed third game has a different printed and calendar number.
 parte57=json.loads((ROOT/'reviewed/parte-57.json').read_text())
 final57=parte57['boxscore']['game']
 assert (final57['number'],final57['date'],final57['away'],final57['home'],final57['score'])==(2360,'2026-12-17','LTU','IND',[11,5])
 validate_box(final57,parte57['boxscore']['report']['structured'])
 reviewed_results[2360]=('LTU','IND',[11,5])
 reviewed_dec1=set(range(353,357))
 reviewed_nov29=set(range(345,353))
 reviewed_nov28={334,337,338,339,340,341,342,343,344}
 reviewed_nov27={321,325,326,335,336}
 for game in games:
  reviewed=reviewed_results.get(game['number'])
  if reviewed is None:continue
  away,home,score=reviewed
  if (game['away'],game['home'])!=(away,home) or (game.get('score') is not None and game['score']!=score):
   failed('reviewed-game-'+str(game['number']),ValueError('Teams or score conflict with verified bulletin'))
   continue
  date='2026-12-01' if game['number'] in reviewed_dec1 else '2026-11-29' if game['number'] in reviewed_nov29 else '2026-11-28' if game['number'] in reviewed_nov28 else '2026-11-27' if game['number'] in reviewed_nov27 else '2026-11-26'
  source='Parte No 47 / 1 Dec 2026 (postseason)' if game['number'] in reviewed_dec1 else 'Parte No 46 / 29 Nov 2026 (printed 346-353=web345-352; matched by teams/date)' if game['number'] in reviewed_nov29 else 'Parte No 45 / 28 Nov 2026 (printed 343=official334,344=343,345=344)' if game['number'] in reviewed_nov28 else 'Parte No 44 / 27 Nov 2026' if game['number'] in reviewed_nov27 else 'Parte No 43 / 26 Nov 2026'
  if game['number']==2360:
   date=final57['date']
   source='Parte No 57 / 17 Dec 2026 (373 = 2360) · '+final57['source']
   game.update(phase='postseason',time='13:30',decisions=final57['decisions'],teams=final57['teams'],innings='9.0',status='final',verifiedFinal=True)
  if game['number'] in reviewed_dec1:game['phase']='postseason'
  game.update(score=score[:],date=date,time='13:30' if game['number']==2360 else '',reportId=uid('game:'+str(game['number'])),reviewedResultSource=source)
jobs=[('team-'+code,'estadisticas/estadisticas?eq='+code+'&tipo=1&tab=0') for code in TEAMS]+[('standings','estadisticas/Posiciones.aspx'),('bat','estadisticas/estadisticas?eq=snb&tab=0&tipo=1')]
if STATS_ONLY:jobs=[job for job in jobs if job[0]!='standings']
docs={};individual=[];stale_teams=[]
old_individual=previous_data.get('reports',{}).get(uid('individual'),{}).get('structured',[])
for (key,path),doc,error in download_batch(lambda job: fetch(job[0],job[1],refresh=not USE_CACHE),jobs):
 try:
  if error is not None:raise error
  ts=tables(doc,key[5:] if key.startswith('team-') else None)
  assert ts and all(len(r)==len(t['columns']) for t in ts for r in t['rows']),f'Missing or malformed statistics: {key}'
  if key.startswith('team-'):
   assert {'Bateo','Pitcheo','Defensa'}<=set(t['group'] for t in ts),f'Incomplete team: {key}'
   individual.extend(ts)
  if STATS_ONLY and key=='bat':assert {'Bateo','Pitcheo','Defensa'}<=set(t['group'] for t in ts),'Incomplete collective statistics'
  docs[key]=doc
 except Exception as exc:
  failed(key,exc)
  if key.startswith('team-'):
   code=key[5:];stale_teams.append(code)
   for t in old_individual:
    if 'Equipo' not in t['columns']:continue
    rows=[r for r in t['rows'] if r[t['columns'].index('Equipo')]==code]
    if rows:individual.append({**t,'rows':rows})
assert len({r[1] for t in individual for r in t['rows']})==16,'No complete current or saved baseline for all 16 teams; cached downloads kept'
# Combine matching column blocks, without combining different stat groups.
merged=[]
for t in individual:
 found=next((x for x in merged if x['columns']==t['columns'] and x['group']==t['group']),None)
 if found:found['rows']+=t['rows']
 else:merged.append(t)
finished=[g for g in games if g['score'] is not None]
# Prioritize reviewed games that have not yet yielded a valid boxscore.
finished.sort(key=lambda g:(g['number'] not in reviewed_results or uid('game:'+str(g['number'])) in previous_data.get('reports',{}),g['number']))
previous={g['id']:g for g in previous_data.get('snapshot',{}).get('games',[])}
def box(g):
 saved=previous_data.get('reports',{}).get(uid('game:'+str(g['number'])))
 if saved and previous.get(g['id'],{}).get('score')==g['score'] and (datetime.date.today()-datetime.date.fromisoformat(g['date'])).days>7:
  return g,saved['structured']
 def validate(d):
  assert g['date'][:4] in plain(d), 'Wrong game season'
  validate_box(g,tables(d,game=g))
 d=fetch('game'+str(g['number'])+'-'+'-'.join(map(str,g['score'])),'estadisticas/BoxScore?idJuego='+str(g['number']),validate=validate,refresh=not USE_CACHE)
 return g,tables(d,game=g)
boxes=[]
# The downloads page is independently checked for the current competition.
document_links=[]
if not STATS_ONLY:
 try:
  downloads=fetch('downloads','descargar_Info',refresh=not USE_CACHE)
  document_links=[{'title':plain(a),'url':a.get('href')} for a in downloads.xpath('//a[@href]') if '/BeisbolSN65/' in a.get('href','') and '.pdf' in a.get('href','').lower()]
  assert document_links,'Series 65 download references unavailable'
 except Exception as exc:
  failed('downloads',exc)
  document_links=next((s.get('documents',[]) for s in previous_data.get('sources',[]) if s.get('url')==BASE+'descargar_Info'),[])
records=[];reports={}
def add(key,title,kind,ts,game=None):
 rid=uid(key);entry={'id':rid,'category':'nacional','edition':'65','kind':kind,'phase':'Postemporada' if game and game.get('phase')=='postseason' else 'Clasificatoria','title':title,'pages':0,'updatedAt':NOW,'structured':True,'groups':list(dict.fromkeys(t['group'] for t in ts))}
 if game:entry['game']={'teams':[game['awayName'],game['homeName']],'scores':list(map(str,game['score'])),'date':game['date'],'number':str(game['number'])}
 records.append(entry);reports[rid]={'id':rid,'structured':ts,'updatedAt':NOW,'coverage':'Serie 65 · Clasificatoria. Acumulado oficial al '+NOW[:10]+'. No sumar a otras tablas acumuladas.','source':game['source'] if game else BASE+'general/calendario'}
add('individual','Estadísticas individuales · Serie 65','Estadísticas',merged)
reports[uid('individual')]['teamUpdatedAt']={code:(previous_data.get('reports',{}).get(uid('individual'),{}).get('teamUpdatedAt',{}).get(code,previous_data.get('reports',{}).get(uid('individual'),{}).get('updatedAt','')) if code in stale_teams else NOW) for code in TEAMS}
for key,doc_key,title,kind in [('teams','bat','Estadísticas colectivas · Serie 65','Estadísticas'),('standings','standings','Posiciones · Serie 65','Posiciones y resultados')]:
 if doc_key in docs:add(key,title,kind,tables(docs[doc_key]))
 elif uid(key) in previous_data.get('reports',{}):
  reports[uid(key)]=copy.deepcopy(previous_data['reports'][uid(key)])
  records.extend(copy.deepcopy([r for r in previous_data.get('records',[]) if r['id']==uid(key)]))
# Keep every previously validated boxscore while fetching missing/recent games.
if STATS_ONLY:
 for record in previous_data['records']:
  if record['kind']=='Juegos':
   rid=record['id']
   records.append(copy.deepcopy(record))
   reports[rid]=copy.deepcopy(previous_data['reports'][rid])
else:
 for g in finished:
  rid=uid('game:'+str(g['number']))
  if rid in previous_data.get('reports',{}) and previous.get(g['id'],{}).get('score')==g['score']:
   reports[rid]=copy.deepcopy(previous_data['reports'][rid])
   records.extend(copy.deepcopy([r for r in previous_data.get('records',[]) if r['id']==rid]))

people=sorted({r[0] for t in merged for r in t['rows']})
players=[{'id':'p'+hashlib.sha256(('snb-person:'+norm(name)).encode()).hexdigest()[:20],'name':name,'sourceName':name,'refs':[uid('individual')]} for name in people]
snapshot={'edition':65,'season':'2026–2027','updatedAt':NOW,'source':BASE+'general/calendario','supplementarySource':BASE+'descargar_Info','games':games,'teams':TEAMS,'completed':len(boxes),'players':len(players)}
payload={'schema':1,'snapshot':snapshot,'records':records,'reports':reports,'players':players,'sources':[{'url':BASE+'general/calendario','checkedAt':NOW},{'url':BASE+'descargar_Info','checkedAt':NOW,'documents':document_links}]}
if STATS_ONLY:
 payload['sources']=copy.deepcopy(previous_data['sources'])
 reports[uid('individual')]['source']=BASE+'estadisticas/estadisticas'
 if 'bat' in docs:reports[uid('teams')]['source']=BASE+'estadisticas/estadisticas?eq=snb&tab=0&tipo=1'
# General HTML cumulative tables include playoff appearances once postseason starts.
payload['cumulativeScope']='regular-and-postseason' if any(g['number']>352 and g.get('score') is not None for g in games) else 'regular'
if payload['cumulativeScope']=='regular-and-postseason':
 for record in records:
  if record['kind']=='Estadísticas':
   record['phase']='General'
   reports[record['id']]['coverage']='Serie 65 · Fase regular y postemporada, acumulado general. No sumar nuevamente los boxscores.'
   reports[record['id']]['cumulativeScope']='regular-and-postseason'
assert len({r['id'] for r in records})==len(records)
for report in reports.values():
 for t in report['structured']:
  assert all(len(r)==len(t['columns']) for r in t['rows'])
def checkpoint(final=False):
 known={r['id'] for r in records if r['kind']=='Juegos'}
 snapshot['games']=[{**g,'reportId':g['reportId'] if g['reportId'] in known else None} for g in games]
 snapshot['completed']=len(known)
 pending=[g['id'] for g in finished if uid('game:'+str(g['number'])) not in known]
 payload['updateStatus']={'partial':bool(failures or pending or not final),'pendingGames':pending,'failures':failures,'staleTeams':stale_teams,'checkedAt':NOW}
 if stale_teams:reports[uid('individual')]['coverage']='Serie 65 · Se conservan los últimos datos válidos para: '+', '.join(stale_teams)+'. Los demás equipos se actualizaron en esta consulta. No sumar tablas acumuladas.'
 for report in reports.values():
  for t in report.get('structured',[]):assert all(len(r)==len(t['columns']) for r in t['rows'])
 if not STATS_ONLY:
  atomic_json(ROOT/'data.json',payload)
  atomic_json(CACHE_ROOT/'checkpoint.json',payload)
if not STATS_ONLY:checkpoint()
for game,result,error in download_batch(box,[] if STATS_ONLY else finished):
 try:
  if error is not None and game.get('number')==2360 and game.get('reviewedResultSource') and not previous_data.get('reports',{}).get(final57['reportId']):
   failed(game['id']+'-refresh',error)
   result=(game,parte57['boxscore']['report']['structured'])
  elif error is not None:raise error
  g,ts=result
  assert ts and all(len(r)==len(t['columns']) for t in ts for r in t['rows']),'Invalid boxscore rows'
  rid=uid('game:'+str(g['number']))
  records[:]=[r for r in records if r['id']!=rid]
  add('game:'+str(g['number']),g['awayName']+' vs. '+g['homeName'],'Juegos',ts,g)
  boxes.append((g,ts))
 except Exception as exc:failed(game['id'],exc)
 checkpoint()
if STATS_ONLY:
 assert snapshot['games']==previous_data['snapshot']['games']
 assert {r['id'] for r in records}==set(previous_data['reports']), 'Archive mismatch'
 assert all(reports[r['id']]==previous_data['reports'][r['id']] for r in records if r['kind']=='Juegos')
checkpoint(final=True)
apply_audit(payload)
atomic_json(ROOT/'data.json',payload)
atomic_json(CACHE_ROOT/'checkpoint.json',payload)
if not payload['updateStatus']['partial']:(CACHE/'complete').write_text(NOW)
summary={'updatedAt':NOW,'games':len(games),'boxscores':snapshot['completed'],'pending':len(payload['updateStatus']['pendingGames']),'warnings':len(failures),'players':len(players)}
print(json.dumps(summary),flush=True)
summary['inconsistentTeams']=payload['verification']['inconsistentTeams']
if os.environ.get('GITHUB_STEP_SUMMARY'):
 with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write('## Serie 65\n\n'+json.dumps(summary,ensure_ascii=False)+'\n\nLos pendientes se reintentan en la próxima ejecución.\n')

if payload['updateStatus']['partial']:
 print('::error::Actualización parcial: se preservaron datos válidos; quedan fuentes o balances por verificar.',flush=True)
 sys.exit(2)
