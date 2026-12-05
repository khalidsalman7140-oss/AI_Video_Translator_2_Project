import asyncio, hmac, json, os, pathlib, shutil, subprocess, tempfile, threading, time, uuid, re
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from render_video import finish
import ai_provider as ai
<<<<<<< HEAD
=======
import engine_router as engines
import audio_engines as audio_engines
import studio_agents as agents
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
from video_report import make as make_report, MIME as WORD_MIME
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
from youtube_source import canonical, fetch
from urllib.error import URLError
from fetch_models import ensure
from starlette.staticfiles import StaticFiles
from faster_whisper import WhisperModel
import ctranslate2, sentencepiece as sp

ROOT=pathlib.Path(os.getenv('MODEL_DIR',pathlib.Path(__file__).parent/'models'))
KEY=os.getenv('APP_TOKEN','').strip()
MAX=int(os.getenv('MAX_UPLOAD_MB','200'))*1024*1024
MAX_SECONDS=int(os.getenv('MAX_VIDEO_SECONDS','1800'))
TTL=int(os.getenv('JOB_TTL_SECONDS','7200'))
LANG=json.loads((pathlib.Path(__file__).parent/'routes.json').read_text())['languages']
SAFE={'mp4','m4v','mov','mkv','webm','avi','3gp','mpeg','mpg','ts'}
app=FastAPI(title='AI Video Translator',docs_url=None,redoc_url=None,openapi_url=None)
lock=threading.Lock(); jobs={}; pool=ThreadPoolExecutor(max_workers=1)
whisper=None
ASR_DIR=pathlib.Path(os.getenv("ASR_MODEL_DIR",str(ROOT/"whisper")))
YOUTUBE=os.getenv("ENABLE_YOUTUBE","0")=="1"
LOW_MEMORY=os.getenv("LOW_MEMORY","0")=="1"

def trim_memory():
 if LOW_MEMORY:
  import gc,ctypes
  gc.collect()
  try:ctypes.CDLL(None).malloc_trim(0)
  except AttributeError:pass

def protect(r):
 if KEY and not hmac.compare_digest(r.headers.get('authorization','').encode(),('Bearer '+KEY).encode()):raise HTTPException(401,'unauthorized')


def media(folder):
 src=folder/'upload'; wav=folder/'audio.wav'
 a=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file','-show_entries','format=format_name,duration:stream=codec_type','-of','json',str(src)],capture_output=True,text=True,timeout=25)
 try:
  m=json.loads(a.stdout); fmt=m['format']['format_name']; duration=float(m['format']['duration']); kinds={x['codec_type'] for x in m.get('streams',[])}
 except (ValueError,KeyError,TypeError):raise ValueError('invalid_video')
 if not any(x in fmt.split(',') for x in ('mov','matroska','webm','avi','mpeg','mpegts','3gp')) or 'video' not in kinds:raise ValueError('invalid_video')
 if 'audio' not in kinds:raise ValueError('no_audio')
 if not 0<duration<=MAX_SECONDS+0.05:raise ValueError('duration_limit')
 a=subprocess.run(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file','-threads','1','-i',str(src),'-map','0:a:0','-vn','-t',str(MAX_SECONDS),'-ac','1','-ar','16000','-c:a','pcm_s16le',str(wav)],capture_output=True,timeout=150)
 if a.returncode or not wav.exists() or wav.stat().st_size<3200:raise ValueError('audio_decode_failed')
 return wav,duration

def translate(rows,src,dst):
 if src==dst:return rows
 route=[(src,dst)] if 'en' in (src,dst) else [(src,'en'),('en',dst)]
 for a,b in route:
  d=ensure(f'{a}_{b}')
  tok=sp.SentencePieceProcessor(model_file=str(d/'sentencepiece.model'))
  tr=ctranslate2.Translator(str(d/'model'),device='cpu',compute_type='int8',inter_threads=1,intra_threads=int(os.getenv('CPU_THREADS','2')))
  try:
   for i in range(0,len(rows),16):
    batch=rows[i:i+16]; pieces=[tok.encode(x,out_type=str) for x in batch]
    if any(len(x)>450 for x in pieces):raise ValueError('sentence_too_long')
    res=tr.translate_batch(pieces,beam_size=2,max_decoding_length=350)
    rows[i:i+16]=[tok.decode(o.hypotheses[0]).replace("▁"," ").replace("  "," ").strip() for o in res]
  finally:tr.unload_model();del tr;trim_memory()
 return rows

def write(id,**kw):
 with lock:
  if id in jobs:jobs[id].update(kw)

<<<<<<< HEAD
def work(id,folder,target,mode,youtube=None,style='mint',voice='default',source=None,cached=None):
=======
def work(id,folder,target,mode,youtube=None,style='mint',voice='default',source=None,cached=None,approved=None):
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
 global whisper
 try:
  checked(id,status='running')
  if youtube:
   write(id,status='running',stage='youtube',progress=2)
   fetch(youtube,folder,MAX,MAX_SECONDS)
  if cached is not None:
   rows,src,certainty,duration=json.loads(cached)
  else:
   write(id,status='running',stage='audio',progress=5)
   wav,duration=media(folder)
   write(id,stage='transcribing',progress=12)
<<<<<<< HEAD
   if whisper is None:whisper=WhisperModel(str(ASR_DIR),device='cpu',compute_type='int8',cpu_threads=int(os.getenv('CPU_THREADS','2')),num_workers=1,local_files_only=True)
   from speech_quality import transcribe
   rows,src,certainty=transcribe(whisper,wav,duration,lambda v: checked(id,progress=v),mode=='music',source)
   if LOW_MEMORY:
    whisper=None;trim_memory()
=======
   if os.getenv("ASR_PROVIDER","whisper")=="groq":
    rows,src,certainty=engines.groq_asr(wav,duration,source,lambda v:checked(id,progress=v))
   else:
    if whisper is None:whisper=WhisperModel(str(ASR_DIR),device='cpu',compute_type='int8',cpu_threads=int(os.getenv('CPU_THREADS','2')),num_workers=1,local_files_only=True)
    from speech_quality import transcribe
    rows,src,certainty=transcribe(whisper,wav,duration,lambda v: checked(id,progress=v),mode=='music',source)
   if LOW_MEMORY:
    whisper=None;trim_memory()
   rows=audio_engines.diarize(rows,wav)
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
   (folder/'transcript.json').write_text(json.dumps((rows,src,certainty,duration),ensure_ascii=False),encoding='utf-8')
  if not rows:raise ValueError('no_speech')
  if src not in LANG and target!=src:raise ValueError('unsupported_source:'+src)
  checked(id,stage='translating',progress=84)
  originals=[x['original'] for x in rows]
<<<<<<< HEAD
  use_ai=ai.switches()['context_translation']
  translated=ai.translate_rows(originals,src,target) if use_ai else translate(originals,src,target)
  if any(not y for y in translated):raise ValueError('translation_empty')
=======
  use_ai=engines.text_provider()!='local' and os.getenv('AI_TRANSLATE','0')=='1'
  translated=approved if approved is not None else (ai.translate_rows(originals,src,target) if use_ai else translate(originals,src,target))
  qa=agents.review(rows,translated)
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
  from speech_quality import subtitle_text
  for x,y in zip(rows,translated):x['translation']=subtitle_text(y)
  if any(not x['translation'] for x in rows):raise ValueError('translation_empty')
  finish(folder,rows,target,duration,mode,lambda stage,progress:checked(id,stage=stage,progress=progress),style,voice)
<<<<<<< HEAD
  checked(id,status='done',stage='complete',progress=100,result={'video':'/v1/jobs/'+id+'/video','source':src,'target':target,'language_confidence':round(certainty,3),'duration_ms':round(duration*1000),'segments':rows,'mode':mode,'translation_engine':'gemini' if use_ai else 'argos','audio_engine':('gemini' if ai.switches()['natural_voice'] else 'espeak') if mode=='dub' else 'original'},finished=time.time())
=======
  checked(id,status='done',stage='complete',progress=100,result={'video':'/v1/jobs/'+id+'/video','source':src,'target':target,'language_confidence':round(certainty,3) if certainty is not None else None,'duration_ms':round(duration*1000),'segments':rows,'mode':mode,'translation_engine':'reviewed' if approved is not None else (engines.text_provider() if use_ai else 'argos'),'audio_engine':audio_engines.voice_engine() if mode=='dub' else 'original','qa':qa},finished=time.time())
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
 except Cancelled:write(id,status='cancelled',finished=time.time())
 except ValueError as e:
  code=str(e);write(id,status='error',error=code if re.fullmatch(r'[a-z_]+(?::[a-z]{2,3})?',code) else 'processing_error',finished=time.time())
 except URLError:write(id,status='error',error='model_unavailable',finished=time.time())
 except subprocess.TimeoutExpired:write(id,status='error',error='decode_timeout',finished=time.time())
 except Exception:
  import logging;logging.getLogger('video').exception('job failed');write(id,status='error',error='processing_error',finished=time.time())
 finally:
  if LOW_MEMORY and whisper is not None:whisper=None;trim_memory()
  for n in ('audio.wav','dub.wav','utterance.wav','badge.png','captions.ass'):(folder/n).unlink(missing_ok=True)
  with lock:
   if jobs.get(id,{}).get('status')!='done':shutil.rmtree(folder,ignore_errors=True)

def purge():
 now=time.time()
 for j in list(jobs):
  if jobs[j]['status'] not in ('queued','running') and now-jobs[j].get('finished',jobs[j].get('_touched',now))>TTL and not jobs[j].get('_writing'):
   old=jobs.pop(j);shutil.rmtree(old['_folder'],ignore_errors=True)

@app.get('/healthz')
def health():
 ok=(ASR_DIR/'model.bin').is_file() and all((ROOT/p/'model/model.bin').is_file() for p in ('en_ar','ar_en','en_fr','fr_en'))
 return JSONResponse({'status':'ok' if ok else 'models_missing'},status_code=200 if ok else 503)
@app.get('/v1/capabilities')
def capabilities(r:Request):
<<<<<<< HEAD
 protect(r);return {'languages':LANG,'max_bytes':MAX,'max_seconds':MAX_SECONDS,'poll_seconds':4,'version':'2.4','reprocess':True,'source_override':True,**ai.switches(), 'word_report':True,'resumable':True,'music':True,'youtube_import':YOUTUBE}
=======
 protect(r);return {'languages':LANG,'max_bytes':MAX,'max_seconds':MAX_SECONDS,'poll_seconds':4,'version':'2.7','review_dub':True,'reprocess':True,'source_override':True,'ai_analysis':True,'analysis_provider':engines.text_provider(),'context_translation':engines.text_provider()!='local' and os.getenv('AI_TRANSLATE','0')=='1','natural_voice':audio_engines.voice_engine()!='espeak','tts_provider':audio_engines.voice_engine(),'background_mode':os.getenv('DUB_BACKGROUND','replace'),'word_report':True,'resumable':True,'music':True,'youtube_import':YOUTUBE}
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
class Cancelled(Exception):pass
def checked(job,**values):
 with lock:
  if jobs[job].get('_cancel'):raise Cancelled()
  jobs[job].update(values)

def reserve():
 folder=pathlib.Path(tempfile.mkdtemp(prefix='video-translate-'))
 try:
  with lock:
   purge()
   if sum(x['status'] in ('uploading','queued','running') for x in jobs.values())>=2:raise HTTPException(429,'busy_try_later',headers={'Retry-After':'10'})
   if len(jobs)>=12:
<<<<<<< HEAD
    oldest=min((k for k,v in jobs.items() if 'finished' in v),key=lambda k:jobs[k]['finished'])
=======
    oldest=min((k for k,v in jobs.items() if 'finished' in v),key=lambda k:jobs[k]['finished'],default=None)
    if oldest is None:raise HTTPException(429,'busy_try_later',headers={'Retry-After':'10'})
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
    shutil.rmtree(jobs.pop(oldest)['_folder'],ignore_errors=True)
   job=uuid.uuid4().hex;jobs[job]={'status':'uploading','progress':0,'stage':'upload','_folder':folder,'_touched':time.time()}
  return job,folder
 except BaseException:
  shutil.rmtree(folder,ignore_errors=True);raise

@app.post('/v1/jobs/youtube',status_code=202)
async def submit_youtube(request:Request,target:str='ar',mode:str='subs'):
 protect(request)
 if not YOUTUBE:raise HTTPException(503,'youtube_disabled')
 if mode not in ('subs','dub','music'):raise HTTPException(400,'invalid_mode')
 if target not in LANG:raise HTTPException(400,'unsupported_target')
 try:
  data=bytearray()
  async with asyncio.timeout(10):
   async for chunk in request.stream():
    data.extend(chunk)
    if len(data)>4096:raise ValueError('invalid_youtube_url')
  payload=json.loads(data)
  url=canonical(payload['url'])
  if payload.get('authorized') is not True:raise HTTPException(400,'youtube_permission')
 except (ValueError,TypeError,KeyError,TimeoutError):raise HTTPException(400,'invalid_youtube_url')
 job,folder=reserve()
 write(job,status='queued',stage='waiting');pool.submit(work,job,folder,target,mode,url)
 return {'id':job,'status':'queued'}

@app.post('/v1/jobs',status_code=202)
async def submit(request:Request,target:str='ar',mode:str='subs'):
 protect(request)
 if mode not in ('subs','dub','music'):raise HTTPException(400,'invalid_mode')
 if target not in LANG:raise HTTPException(400,'unsupported_target')
 if request.headers.get('content-type','').split(';')[0] not in ('application/octet-stream','video/mp4','video/quicktime','video/webm','video/x-matroska'):raise HTTPException(415,'unsupported_content_type')
 try:length=int(request.headers.get('content-length','0'))
 except ValueError:raise HTTPException(400,'invalid_length')
 if length>MAX:raise HTTPException(413,'upload_limit')
 id,folder=reserve()
 try:
  n=0
  async with asyncio.timeout(600):
   with (folder/'upload').open('wb') as f:
    async for chunk in request.stream():
     n+=len(chunk)
     if n>MAX:raise HTTPException(413,'upload_limit')
     f.write(chunk)
  if not n:raise HTTPException(400,'empty_video')
  write(id,status='queued',stage='waiting');pool.submit(work,id,folder,target,mode);return {'id':id,'status':'queued'}
 except BaseException as e:
  shutil.rmtree(folder,ignore_errors=True)
  with lock:jobs.pop(id,None)
  if isinstance(e,TimeoutError):raise HTTPException(408,'upload_timeout') from None
  raise
@app.get('/v1/jobs/{id}')
def read(id:str,r:Request):
 protect(r)
 with lock:
  purge();v=jobs.get(id)
  if v is None:raise HTTPException(404,'job_expired')
  return JSONResponse({k:x for k,x in v.items() if not k.startswith('_')},headers={'Cache-Control':'no-store'})
@app.delete('/v1/jobs/{id}',status_code=204)
def erase(id:str,r:Request):
 protect(r)
 with lock:
  v=jobs.get(id)
  if not v:return
  if v['status'] in ('running','queued') or v.get('_writing'):v['_cancel']=True
  else:jobs.pop(id,None);shutil.rmtree(v['_folder'],ignore_errors=True)

@app.get('/v1/jobs/{id}/video')
def video(id:str,r:Request,download:bool=False):
 protect(r)
 with lock:
  purge();v=jobs.get(id)
  if not v or v['status']!='done':raise HTTPException(404,'video_expired')
  path=v['_folder']/'result.mp4'
 return FileResponse(path,media_type='video/mp4',filename='Khaled-Translated.mp4' if download else None,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
CHUNK=1024*1024
@app.post('/v1/uploads',status_code=201)
def upload_start(r:Request,size:int,target:str='ar',mode:str='subs',style:str='mint',voice:str='default',source:str='auto'):
 protect(r)
 if source!='auto' and source not in LANG:raise HTTPException(400,'invalid_options')
 if not 0<size<=MAX:raise HTTPException(413,'upload_limit')
 if target not in LANG or mode not in ('subs','dub','music') or style not in ('mint','minimal','fixed','none','large') or voice not in ('default','higher','lower'):raise HTTPException(400,'invalid_options')
 job,folder=reserve();(folder/'upload').touch()
 write(job,_size=size,_offset=0,_target=target,_mode=mode,_style=style,_voice=voice,_source=None if source=='auto' else source,_touched=time.time())
 return {'id':job,'offset':0,'chunk_bytes':CHUNK}

def uploading(job):
 j=jobs.get(job)
 if not j:raise HTTPException(404,'job_expired')
 if '_size' not in j:raise HTTPException(409,'invalid_upload')
 return j

@app.get('/v1/uploads/{job}')
def upload_status(job:str,r:Request):
 protect(r)
 with lock:
  purge();j=uploading(job)
  return {'offset':j['_offset'],'size':j['_size'],'status':j['status'],'chunk_bytes':CHUNK}

@app.patch('/v1/uploads/{job}')
async def upload_chunk(job:str,r:Request,offset:int):
 protect(r)
 with lock:
  purge();j=uploading(job)
  if j['status']!='uploading' or j.get('_writing') or offset!=j['_offset']:raise HTTPException(409,'offset_conflict')
  j['_touched']=time.time();j['_writing']=True;limit=min(CHUNK,j['_size']-offset)
 try:
  data=bytearray()
  async with asyncio.timeout(100):
   async for chunk in r.stream():
    if len(data)+len(chunk)>limit:raise HTTPException(413,'chunk_limit')
    data.extend(chunk)
  if not data:raise HTTPException(400,'empty_chunk')
  with lock:
   if j.get('_cancel'):raise HTTPException(409,'cancelled')
   with (j['_folder']/'upload').open('r+b') as f:f.seek(offset);f.write(data);f.truncate()
   j.update(_offset=offset+len(data),_touched=time.time(),progress=(offset+len(data))*100//j['_size'])
   return {'offset':j['_offset']}
 except TimeoutError:raise HTTPException(408,'upload_timeout') from None
 finally:
  with lock:
   j['_writing']=False
   if j.get('_cancel'):jobs.pop(job,None);shutil.rmtree(j['_folder'],ignore_errors=True)

@app.post('/v1/uploads/{job}/finish',status_code=202)
def upload_finish(job:str,r:Request):
 protect(r)
 with lock:
  j=uploading(job)
  if j['status']!='uploading':return {'id':job,'status':j['status']}
  if j.get('_writing') or j['_offset']!=j['_size']:raise HTTPException(409,'upload_incomplete')
  j.update(status='queued',stage='waiting',progress=0);pool.submit(work,job,j['_folder'],j['_target'],j['_mode'],None,j['_style'],j['_voice'],j.get('_source'))
 return {'id':job,'status':'queued'}

def report_job(id,r):
 protect(r)
 with lock:
  purge();j=jobs.get(id)
  if not j or j['status']!='done':raise HTTPException(404,'job_expired')
  return j

@app.post('/v1/jobs/{id}/ask')
async def ask_video(id:str,r:Request):
 j=report_job(id,r)
<<<<<<< HEAD
 if not ai.enabled():raise HTTPException(503,'ai_not_configured')
=======
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
 try:
  raw=bytearray()
  async with asyncio.timeout(15):
   async for chunk in r.stream():
    if len(raw)+len(chunk)>8192:raise ValueError('invalid_question')
    raw.extend(chunk)
  params=json.loads(raw); question=params.get('question',''); lang=params.get('lang','ar')
  if not isinstance(question,str) or len(question)>800 or lang not in ('ar','en'):raise ValueError('invalid_question')
 except (ValueError,TypeError,AttributeError,TimeoutError):raise HTTPException(400,'invalid_question') from None
 if not question.strip() and lang in j.get('_summaries',{}):return j['_summaries'][lang]
 rows=[(i,row['start_ms'],row['original']) for i,row in enumerate(j['result']['segments'])]
 if sum(len(x[2]) for x in rows)>90000:raise HTTPException(413,'transcript_too_long')
<<<<<<< HEAD
 try:result=await run_in_threadpool(ai.answer,rows,question.strip(),lang)
=======
 try:result=await run_in_threadpool(agents.analyze,rows,question.strip(),lang,j['_folder']/'upload',j['result']['duration_ms'])
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
 except ValueError as e:raise HTTPException(429 if str(e) in ('ai_busy','ai_quota') else 502,str(e)) from None
 if not question.strip():
  with lock:j.setdefault('_summaries',{})[lang]=result
 return result

@app.get('/v1/jobs/{id}/report.docx')
def word_video(id:str,r:Request,lang:str='ar'):
 j=report_job(id,r); result=j['result'];doc=make_report(f"{result['source']} → {result['target']}",result['segments'],j.get('_summaries',{}).get(lang))
 return Response(doc,media_type=WORD_MIME,headers={'Content-Disposition':'attachment; filename="Khaled-Video-Report.docx"','Cache-Control':'no-store'})

@app.post('/v1/jobs/{id}/reprocess',status_code=202)
def reprocess(id:str,r:Request,target:str='ar',mode:str='subs',voice:str='default',style:str='mint'):
 protect(r)
 if target not in LANG or mode not in ('subs','dub','music') or voice not in ('default','higher','lower') or style not in ('mint','minimal','fixed','none','large'):raise HTTPException(400,'invalid_options')
 import os
 job,folder=reserve()
 try:
  with lock:
   old=jobs.get(id)
   if not old or old['status']!='done':raise HTTPException(404,'job_expired')
   old_folder=old['_folder']; cache=old_folder/'transcript.json'
   if not cache.is_file() or not (old_folder/'upload').is_file():raise HTTPException(404,'source_expired')
   cached=cache.read_text(encoding='utf-8') if (mode=='music')==(old['result'].get('mode')=='music') else None
   os.link(old_folder/'upload',folder/'upload')
   if cached is not None:(folder/'transcript.json').write_text(cached,encoding='utf-8')
  write(job,status='queued',stage='waiting')
  pool.submit(work,job,folder,target,mode,None,style,voice,None,cached)
  return {'id':job,'status':'queued','reused_transcript':cached is not None}
 except BaseException:
  with lock:jobs.pop(job,None)
  shutil.rmtree(folder,ignore_errors=True);raise

<<<<<<< HEAD
=======
@app.post('/v1/jobs/{id}/review-dub',status_code=202)
async def review_dub(id:str,r:Request):
 old=report_job(id,r); result=old['result']; original=result['segments']
 try:
  body=bytearray()
  async with asyncio.timeout(12):
   async for chunk in r.stream():
    if len(body)+len(chunk)>220000:raise ValueError()
    body.extend(chunk)
  data=json.loads(body); texts=data['translations']; originals=data['originals']
  if not all(isinstance(a,list) and len(a)==len(original) and all(isinstance(x,str) and x.strip() and len(x)<=3000 for x in a) for a in (texts,originals)):raise ValueError()
 except (ValueError,TypeError,KeyError,TimeoutError):raise HTTPException(400,'invalid_review') from None
 job,folder=reserve()
 try:
  from speech_quality import subtitle_text
  rows=[dict(start_ms=x['start_ms'],end_ms=x['end_ms'],speaker=x.get('speaker'),original=subtitle_text(text)) for x,text in zip(original,originals)]
  cached=json.dumps((rows,result['source'],result['language_confidence'],result['duration_ms']/1000),ensure_ascii=False)
  with lock:
   if not (old['_folder']/'upload').is_file():raise HTTPException(404,'source_expired')
   os.link(old['_folder']/'upload',folder/'upload')
  (folder/'transcript.json').write_text(cached,encoding='utf-8')
  write(job,status='queued',stage='waiting');pool.submit(work,job,folder,result['target'],'dub',None,'mint','default',None,cached,texts)
  return {'id':job,'status':'queued'}
 except BaseException:
  with lock:jobs.pop(job,None)
  shutil.rmtree(folder,ignore_errors=True);raise

@app.get('/android.apk')
def android_download():
 path=pathlib.Path(__file__).parent/'release'/'Khaled_Video_Translator.apk'
 if not path.is_file():raise HTTPException(404,'apk_not_packaged')
 return FileResponse(path,media_type='application/vnd.android.package-archive',filename='Khaled_Video_Translator.apk')

>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
app.mount('/',StaticFiles(directory=pathlib.Path(__file__).parent/'web',html=True),name='desktop')
