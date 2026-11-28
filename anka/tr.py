import json,urllib.request,sys
phr=json.load(open(sys.argv[1])); src=sys.argv[2]; to=sys.argv[3].split(',')
body=json.dumps([{"Text":p} for p in phr]).encode()
q='&'.join('to='+t for t in to)
urls=[(f"https://shqiponja3.cognitiveservices.azure.com/translator/text/v3.0/translate?api-version=3.0&from={src}&{q}",{}),
      (f"https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&from={src}&{q}",{})]
for u,h in urls:
  req=urllib.request.Request(u,data=body,headers={"Content-Type":"application/json","Ocp-Apim-Subscription-Key":"dummy",**h})
  try:
    r=json.load(urllib.request.urlopen(req,timeout=30))
    for p,x in zip(phr,r): print(p,' | ',' | '.join(t['text'] for t in x['translations']))
    break
  except Exception as e: print(u[:60],e, getattr(e,'read',lambda:b'')()[:200])
