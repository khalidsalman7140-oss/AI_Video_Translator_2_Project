"""Optional local audio engines; large models never enter the default image."""
import importlib.util, json, os, shutil, subprocess, sys
from pathlib import Path

def voice_engine():
 import ai_provider
 return os.getenv('TTS_PROVIDER','gemini' if ai_provider.switches()['natural_voice'] else 'espeak').lower()

def installed(module):return importlib.util.find_spec(module) is not None

def synthesize(text,path,lang,voice):
 provider=voice_engine()
 if provider=='gemini':
  import ai_provider
  return ai_provider.synthesize(text,path,lang,voice)
 if provider=='espeak':
  alias={'zh':'cmn','fr':'fr-fr','pt':'pt-br','en':'en-us','no':'nb'}
  args=['espeak-ng','-b','1','-v',alias.get(lang,lang),'-s','155','-p',{'higher':'65','lower':'35'}.get(voice,'50'),'-w',str(path),'--stdin'];data=text.encode()
 elif provider=='piper':
  models=json.loads(os.getenv('PIPER_MODELS_JSON','{}'));model=models.get(lang+':'+voice) or models.get(lang)
  if not shutil.which('piper') or not model or not Path(model).is_file():raise ValueError('voice_model_missing')
  args=['piper','-m',model,'-f',str(path)];data=(text+'\n').encode()
 elif provider=='coqui':
  models=json.loads(os.getenv('COQUI_MODELS_JSON','{}'));model=models.get(lang+':'+voice) or models.get(lang)
  if not shutil.which('tts') or not model:raise ValueError('voice_model_missing')
  args=['tts','--model_name',model,'--text',text,'--out_path',str(path)];data=None
 else:raise ValueError('voice_configuration')
 p=subprocess.run(args,input=data,capture_output=True,timeout=120)
 if p.returncode or not path.is_file():raise ValueError('voice_generation_failed')

def background(folder):
 if os.getenv('DUB_BACKGROUND','replace')!='demucs':return None
 if not installed('demucs'):raise ValueError('separation_not_installed')
 root=folder/'stems';out=folder/'background.wav'
 if out.is_file():return out
 inp=folder/'separation.wav'
 try:
  subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(folder/'upload'),'-vn','-ac','2','-ar','44100',str(inp)],check=True,timeout=180)
  p=subprocess.run([sys.executable,'-m','demucs','--two-stems','vocals','-n','htdemucs','-d',os.getenv('DEMUCS_DEVICE','cpu'),'-o',str(root),str(inp)],capture_output=True,timeout=1800)
  if p.returncode:raise ValueError('separation_failed')
  stem=root/'htdemucs'/'separation'/'no_vocals.wav'
  if not stem.is_file():raise ValueError('separation_failed')
  stem.replace(out);return out
 finally:inp.unlink(missing_ok=True);shutil.rmtree(root,ignore_errors=True)

def label(rows,turns):
 for row in rows:
  best,tag=0,None
  for start,end,speaker in turns:
   score=min(end,row['end_ms'])-max(start,row['start_ms'])
   if score>best:best,tag=score,speaker
  if tag is not None and best>=min(160,(row['end_ms']-row['start_ms'])/2):row['speaker']=tag
 return rows

def diarize(rows,wav):
 model=os.getenv('DIARIZATION_MODEL','').strip()
 if not model:return rows
 if not installed('pyannote'):raise ValueError('diarization_not_installed')
 from pyannote.audio import Pipeline
 pipe=Pipeline.from_pretrained(model,token=os.getenv('HF_TOKEN') or None)
 if pipe is None:raise ValueError('diarization_model_missing')
 result=pipe(str(wav));annotation=getattr(result,'exclusive_speaker_diarization',result)
 turns=[(round(s.start*1000),round(s.end*1000),speaker) for s,_,speaker in annotation.itertracks(yield_label=True)]
 return label(rows,turns)

def select_voice(row,default):
 mapping={}; turns=row.get('speaker')
 if turns:mapping=json.loads(os.getenv('SPEAKER_VOICES_JSON','{}'))
 return mapping.get(turns,default)
