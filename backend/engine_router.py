"""Server-side provider routing. No credentials or provider URLs accepted from clients."""
import base64, json, os, re, urllib.error, urllib.request, uuid
from pathlib import Path
from speech_quality import timing

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs): return None

def request(url,body,headers):
 req=urllib.request.Request(url,data=body,headers=headers,method='POST')
 try:
  with urllib.request.build_opener(NoRedirect()).open(req,timeout=100) as response:
   raw=response.read(4*1024*1024+1)
  if len(raw)>4*1024*1024:raise ValueError('ai_invalid_response')
  return json.loads(raw)
 except urllib.error.HTTPError as e:raise ValueError('ai_quota' if e.code==429 else 'ai_unavailable') from None
 except OSError:raise ValueError('ai_unavailable') from None
 except (ValueError,UnicodeError):raise ValueError('ai_invalid_response') from None

def text_provider():
 import ai_provider as gemini
 return os.getenv('TEXT_PROVIDER','gemini' if gemini.enabled() else 'local').strip().lower()

def chat(instruction,data,images=()):
 p=text_provider()
 if p=='gemini':
  import ai_provider as gemini
  if not images:return gemini.structured(instruction,data)
  parts=[{'text':json.dumps(data,ensure_ascii=False)}]
  for ts,img in images:parts.extend([{'text':f'Frame {ts} ms'}, {'inlineData':{'mimeType':'image/jpeg','data':base64.b64encode(img).decode()}}])
  output=gemini.call(os.getenv('GEMINI_VISION_MODEL','gemini-2.5-flash'),{'systemInstruction':{'parts':[{'text':instruction}]},'contents':[{'parts':parts}], 'generationConfig':{'responseMimeType':'application/json'}})
  try:return json.loads(''.join(x.get('text','') for x in output if not x.get('thought')))
  except (ValueError,TypeError):raise ValueError('ai_invalid_response') from None
 if images:raise ValueError('vision_not_configured')
 account=os.getenv('CLOUDFLARE_ACCOUNT_ID','')
 entries={'groq':('https://api.groq.com/openai/v1','GROQ_API_KEY'), 'openrouter':('https://openrouter.ai/api/v1','OPENROUTER_API_KEY'),'cloudflare':(f'https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1','CLOUDFLARE_API_TOKEN'),'ollama':(os.getenv('OLLAMA_URL','http://127.0.0.1:11434').rstrip('/')+'/v1','OLLAMA_API_KEY')}
 if p not in entries:raise ValueError('ai_not_configured')
 if p=='cloudflare' and not re.fullmatch('[a-fA-F0-9]{32}',account):raise ValueError('ai_configuration')
 endpoint,keyname=entries[p];key=os.getenv(keyname,'');model=os.getenv('TEXT_MODEL','').strip()
 if not model or (p!='ollama' and not key):raise ValueError('ai_not_configured')
 headers={'Content-Type':'application/json'}
 if key:headers['Authorization']='Bearer '+key
 body={'model':model,'stream':False,'messages':[{'role':'system','content':instruction+' Return only a valid JSON object.'},{'role':'user','content':json.dumps(data,ensure_ascii=False)}]}
 result=request(endpoint+'/chat/completions',json.dumps(body).encode(),headers)
 try:return json.loads(result['choices'][0]['message']['content'])
 except (KeyError,IndexError,ValueError,TypeError):raise ValueError('ai_invalid_response') from None

LANG={'arabic':'ar','english':'en','french':'fr','spanish':'es','german':'de','italian':'it','portuguese':'pt','russian':'ru','chinese':'zh','japanese':'ja','korean':'ko','hindi':'hi','indonesian':'id','turkish':'tr','polish':'pl','dutch':'nl','ukrainian':'uk','vietnamese':'vi','thai':'th','swedish':'sv','persian':'fa','greek':'el','czech':'cs'}
def groq_asr(wav,duration,source,progress):
 import subprocess
 key=os.getenv('GROQ_API_KEY','');model=os.getenv('GROQ_ASR_MODEL','whisper-large-v3')
 if not key:raise ValueError('ai_not_configured')
 # Use bounded, independently decodable pieces, with an exact start offset.
 part=Path(wav).with_name('groq-part.flac');items=[];detected=source
 try:
  for start in range(0,max(1,int(duration+.999)),240):
   subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(start),'-i',str(wav),'-t','240',str(part)],check=True,timeout=80)
   boundary='khaled'+uuid.uuid4().hex
   fields={'model':model,'response_format':'verbose_json','temperature':'0','timestamp_granularities[]':'segment'}
   if source:fields['language']=source
   parts=[f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k,v in fields.items()]
   parts.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio.flac"\r\nContent-Type: audio/flac\r\n\r\n'.encode(),part.read_bytes(),f'\r\n--{boundary}--\r\n'.encode()])
   d=request('https://api.groq.com/openai/v1/audio/transcriptions',b''.join(parts),{'Content-Type':'multipart/form-data; boundary='+boundary,'Authorization':'Bearer '+key})
   try:
    label=d.get('language','').strip().lower(); code=LANG.get(label,label)
    if not detected and code:detected=code
    if not source and detected and code and detected!=code:raise ValueError('uncertain_language')
    items.extend((round((start+x['start'])*1000),round((start+x['end'])*1000),x['text']) for x in d['segments'])
   except (KeyError,TypeError,AttributeError):raise ValueError('ai_invalid_response') from None
   progress(min(79,12+int(67*min(duration,start+240)/duration)))
 finally:part.unlink(missing_ok=True)
 if not detected:raise ValueError('uncertain_language')
 return timing(items,round(duration*1000)),detected,None
