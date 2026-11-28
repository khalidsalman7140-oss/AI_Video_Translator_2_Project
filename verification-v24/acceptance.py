import urllib.request as u, urllib.error,json,time,pathlib,subprocess
base='http://127.0.0.1:18827';h=pathlib.Path('/home/user')
def req(path,data=None,method=None):
 with u.urlopen(u.Request(base+path,data=data,method=method,headers={'Content-Type':'application/octet-stream'}),timeout=30) as r:return json.load(r)
def wait(id):
 for i in range(120):
  q=req('/v1/jobs/'+id)
  if q['status'] in ('done','error','cancelled'):return q
  time.sleep(2)
 raise TimeoutError(id)
for name,path,lang,mode,src in [('english',h/'video-samples/jfk-real-speech.mp4','ar','dub','auto'),('arabic',h/'v22-ar.mp4','en','dub','ar'),('noisy',h/'v22samples/noise.mp4','fr','subs','auto')]:
 data=path.read_bytes(); info=req(f'/v1/uploads?size={len(data)}&target={lang}&mode={mode}&source={src}',b''); id=info['id']; p='/v1/uploads/'+id; n=len(data)//2
 assert req(p+'?offset=0',data[:n],'PATCH')['offset']==n; assert req(p)['offset']==n; assert req(p+f'?offset={n}',data[n:],'PATCH')['offset']==len(data)
 req(p+'/finish',b'');q=wait(id);print(name,json.dumps(q,ensure_ascii=False),flush=True)
 if q['status']!='done':continue
 r=q['result']; assert all(x['end_ms']>x['start_ms'] and (not i or r['segments'][i-1]['end_ms']<=x['start_ms']) for i,x in enumerate(r['segments'])); u.urlretrieve(base+r['video'],h/f'v24-{name}.mp4')
 if name=='english':
  u.urlretrieve(base+'/v1/jobs/'+id+'/report.docx',h/'Khaled_2.4_Sample.docx'); child=req('/v1/jobs/'+id+'/reprocess?target=fr&style=fixed',b'');assert child['reused_transcript']; result=wait(child['id']);assert result['status']=='done' and result['result']['target']=='fr';print('reprocess success, no upload, transcript reused',flush=True)
