import re,unicodedata,wave

def normalize(s):
 return re.sub(r'[^\w\s]',' ',''.join(c for c in unicodedata.normalize('NFKC',s.casefold()) if unicodedata.category(c)!='Mn')).split()

def timing(items,duration_ms,reject_overlap_duplicates=True):
 rows=[]
 for lo,hi,text in sorted(items,key=lambda item:item[0]):
  text=' '.join(text.split());lo=max(0,lo);hi=min(duration_ms,hi)
  if not text or hi<=lo:continue
  if rows:
   prev=rows[-1]
   if reject_overlap_duplicates and lo<prev['end_ms'] and normalize(text)==normalize(prev['original']):continue
   lo=max(lo,prev['end_ms'])
  if hi>lo:rows.append(dict(start_ms=lo,end_ms=hi,original=text))
 return rows

def transcribe(model,path,duration,progress,music=False,source=None):
 import numpy as np
 with wave.open(str(path),'rb') as f:
  chunks=[]
  while raw:=f.readframes(16000*10):chunks.append(np.frombuffer(raw,dtype='<i2'))
 if not chunks:raise ValueError('no_speech')
 audio=np.concatenate(chunks).astype(np.float32);del chunks;audio/=32768
 if np.max(np.abs(audio))<.001:raise ValueError('no_speech')
 segments,info=model.transcribe(audio,language=source,beam_size=3,vad_filter=not music,vad_parameters={'min_silence_duration_ms':450,'speech_pad_ms':250},condition_on_previous_text=False,word_timestamps=True,language_detection_segments=3,hallucination_silence_threshold=2 if not music else None)
 if not source and not music and info.language_probability<.55:raise ValueError("uncertain_language")
 data=[]
 for x in segments:
  words=[w for w in (x.words or []) if w.end>w.start];group=[]
  def flush():
   if group:data.append((round(group[0].start*1000),round(group[-1].end*1000),''.join(w.word for w in group)));group.clear()
  for w in words:
   if group and (w.start-group[-1].end>1.15 or w.end-group[0].start>11):flush()
   group.append(w)
   if re.search(r'[.!?؟。！？]$',w.word.strip()) and w.end-group[0].start>=.6:flush()
  flush()
  if not words:data.append((round(x.start*1000),round(x.end*1000),x.text))
  progress(min(79,12+int(67*x.end/duration)))
 if not music and any(re.search(r"(?:^|\s)([^\s]+)(?:\s+\1){3,}(?:\s|$)",t) for _,_,t in data):raise ValueError("asr_repetition")
 return timing(data,round(duration*1000),not music),info.language,info.language_probability

def wer(reference,hypothesis):
 a,b=normalize(reference),normalize(hypothesis);cost=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  nxt=[i]
  for j,y in enumerate(b,1):nxt.append(min(cost[j]+1,nxt[-1]+1,cost[j-1]+(x!=y)))
  cost=nxt
 return cost[-1]/max(1,len(a))


def subtitle_text(text):
 # Remove invisible directional overrides; leave Arabic in logical order for libass.
 text=unicodedata.normalize('NFC',text)
 text=re.sub(r'[\u202a-\u202e\u2066-\u2069\ufeff]', '',text)
 return ' '.join(text.replace('{','(').replace('}',')').replace('\\','/').split())
