import re,os,sys,json,urllib.request
k=re.search(r'(?m)^GEMINI_API_KEY=(.*)$',open(os.path.expanduser('~/.config/watch/.env')).read()).group(1).strip()
model,url,q,out=sys.argv[1:5]
st,en=(sys.argv[5],sys.argv[6]) if len(sys.argv)>6 else (None,None)
body={"contents":[{"parts":[dict({"file_data":{"file_uri":url}},**({"video_metadata":{"start_offset":st,"end_offset":en}} if st else {})),{"text":q}]}],"generationConfig":{"mediaResolution":"MEDIA_RESOLUTION_LOW"}}
r=urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse',data=json.dumps(body).encode(),headers={'x-goog-api-key':k,'Content-Type':'application/json'})
txt=[]
try:
  with urllib.request.urlopen(r,timeout=900) as resp:
    for line in resp:
      line=line.decode().strip()
      if line.startswith('data:'):
        d=json.loads(line[5:])
        for c in d.get('candidates',[]):
          for p in c.get('content',{}).get('parts',[]):
            if 'text' in p and not p.get('thought'): txt.append(p['text'])
except urllib.error.HTTPError as e: print('HTTP',e.code,e.read()[:600].decode()); 
except Exception as e: print('ERR',type(e).__name__,e)
open(out,'w').write(''.join(txt)); print('chars',len(''.join(txt)))
