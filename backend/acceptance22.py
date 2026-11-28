import json,time,urllib.request as u,urllib.error,pathlib,subprocess,argparse
from speech_quality import wer
p=argparse.ArgumentParser();p.add_argument('samples',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);a=p.parse_args();a.output.mkdir(exist_ok=True,parents=True)
base='http://127.0.0.1:18823'
def req(path,method='GET',data=None):
 with u.urlopen(u.Request(base+path,method=method,data=data,headers={'Content-Type':'application/octet-stream'}),timeout=90) as r:return json.load(r)
def expect(code,fn):
 try:fn();raise AssertionError('expected '+str(code))
 except urllib.error.HTTPError as e:assert e.code==code
report=[]
for name,target,mode,ref in [('jfk-real-speech.mp4','ar','dub','And so my fellow Americans ask not what your country can do for you ask what you can do for your country'),('ar.mp4','en','dub','هذا اختبار لترجمة الفيديو أريد أن أتعلم كيف تعمل الترجمة الذكية'),('noise.mp4','fr','subs','And so my fellow Americans ask not what your country can do for you ask what you can do for your country'),('music.mp4','fr','music',None),('jfk-20min.mp4','ar','subs',None)]:
 data=(a.samples/name).read_bytes();t=time.monotonic();info=req(f'/v1/uploads?size={len(data)}&target={target}&mode={mode}&voice=higher','POST');path='/v1/uploads/'+info['id'];n=len(data)//4; n=min(n,524288);assert req(path+'?offset=0','PATCH',data[:n])['offset']==n;expect(409,lambda:req(path+'?offset=0','PATCH',data[:n]));expect(409,lambda:req(path+'/finish','POST'));assert req(path)['offset']==n
 while n<len(data):n=req(path+f'?offset={n}','PATCH',data[n:n+1048576])['offset']
 up=round(time.monotonic()-t,3);req(path+'/finish','POST');job='/v1/jobs/'+info['id'];deadline=time.monotonic()+660
 while time.monotonic()<deadline:
  q=req(job)
  if q['status'] in ('done','error'):break
  time.sleep(2)
 row={'file':name,'expected':'ordered transcript and translated MP4','upload_seconds_local':up,'bytes':len(data),'resume_confirmed':True,'elapsed_seconds':round(time.monotonic()-t,2),'actual':q['status']}
 if q['status']=='done':
  r=q['result']; segments=r['segments']; assert all(x['start_ms']<x['end_ms'] and (i==0 or segments[i-1]['end_ms']<=x['start_ms']) for i,x in enumerate(segments)); out=a.output/(name+'-output.mp4');u.urlretrieve(base+r['video'],out);row.update(source=r['source'],segments=len(segments),original=' '.join(x['original'] for x in segments[:4]),translated=' '.join(x['translation'] for x in segments[:4]),probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name:format=duration','-of','json',str(out)])))
  if ref: row['WER']=round(wer(ref,' '.join(x['original'] for x in segments)),4)
 else:row['error']=q.get('error')
 report.append(row);(a.output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(row,ensure_ascii=False),flush=True)
