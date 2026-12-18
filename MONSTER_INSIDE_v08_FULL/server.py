"""Same-origin classroom demo. No database, no request-body logging."""
import os, json, hmac, time, threading, urllib.request, urllib.error
from pathlib import Path
from types import SimpleNamespace
from wsgiref.simple_server import make_server
from ai_engine import Engine
ROOT=Path(__file__).resolve().parent
class HTTPGroq:
    def __init__(self,key):
        self.key=key; self.chat=SimpleNamespace(completions=SimpleNamespace(create=self.create))
    def create(self,**kwargs):
        req=urllib.request.Request('https://api.groq.com/openai/v1/chat/completions',data=json.dumps(kwargs).encode(),headers={'Authorization':'Bearer '+self.key,'Content-Type':'application/json'},method='POST')
        with urllib.request.urlopen(req,timeout=55) as r: d=json.load(r)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=d['choices'][0]['message']['content']))],usage=SimpleNamespace(total_tokens=d.get('usage',{}).get('total_tokens')))

def make_engine(): return Engine(HTTPGroq(os.environ['GROQ_API_KEY']))
# Single worker, bounded quota in memory; resets after restart. Not production auth.
_lock=threading.Lock(); _recent=[]; _daily=[]
def quota():
    now=time.monotonic()
    with _lock:
        _recent[:]=[x for x in _recent if now-x<60]; _daily[:]=[x for x in _daily if now-x<86400]
        if len(_recent)>=6 or len(_daily)>=100: return False
        _recent.append(now); _daily.append(now); return True

def respond(start,status,payload,kind='application/json; charset=utf-8'):
    if not isinstance(payload,bytes): payload=json.dumps(payload,ensure_ascii=False).encode()
    start(status,[('Content-Type',kind),('Content-Length',str(len(payload))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('X-Frame-Options','DENY')]); return [payload]

def application(env,start):
    path=env.get('PATH_INFO',''); method=env.get('REQUEST_METHOD','GET')
    def res(status,p): return respond(start,status,p)
    if method=='GET' and path in ('/','/index.html'): return respond(start,'200 OK',(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
    if method=='GET' and path=='/health': return res('200 OK',{'status':'ok','ai_configured':bool(os.getenv('GROQ_API_KEY') and os.getenv('DEMO_ACCESS_CODE'))})
    if method!='POST' or path not in ('/api/emotion','/api/chat','/api/summary','/api/tasks'): return res('404 Not Found',{'error':'找不到此功能'})
    code=os.getenv('DEMO_ACCESS_CODE',''); key=os.getenv('GROQ_API_KEY','')
    if not code or not key: return res('503 Service Unavailable',{'error':'AI 尚未設定，原本網站仍可使用。'})
    if not hmac.compare_digest(env.get('HTTP_X_DEMO_CODE','').encode(),code.encode()): return res('401 Unauthorized',{'error':'展示碼不正確。'})
    if not env.get('CONTENT_TYPE','').startswith('application/json'): return res('415 Unsupported Media Type',{'error':'格式錯誤'})
    try:
        n=int(env.get('CONTENT_LENGTH') or 0)
        if not 0<n<=100000: return res('413 Payload Too Large',{'error':'輸入太長'})
        p=json.loads(env['wsgi.input'].read(n)); assert isinstance(p,dict)
    except (ValueError,AssertionError,UnicodeError): return res('400 Bad Request',{'error':'資料格式錯誤'})
    if p.get('consent') is not True: return res('403 Forbidden',{'error':'請先同意虛構案例與外部傳輸說明。'})
    if not quota(): return res('429 Too Many Requests',{'error':'已達展示使用上限，請稍後再試。'})
    try:
        e=make_engine()
        if path=='/api/emotion': out=e.emotion(p.get('text'),consent=True)
        elif path=='/api/chat': out=e.chat(p.get('text'),mode=p.get('mode','AUTO'),history=p.get('history'),context=p.get('context'),records=p.get('records') if p.get('allow_memory') is True else [],allow_memory=p.get('allow_memory') is True,consent=True,version='B4')
        elif path=='/api/summary': out=e.summary(p.get('history'),consent=True)
        else: out=e.tasks(p.get('text'),consent=True,requested=p.get('requested') is True)
        # No raw prompts or history in response; only bounded diagnostics.
        tech={'model':e.model,'calls':len(e.trace),'seconds':round(sum(t['seconds'] for t in e.trace),2),'tokens':sum(t.get('tokens') or 0 for t in e.trace)}
        return res('200 OK',{'result':out,'tech':tech})
    except PermissionError: return res('403 Forbidden',{'error':'尚未取得必要同意。'})
    except (ValueError,TypeError,AttributeError,KeyError): return res('400 Bad Request',{'error':'輸入或模型輸出格式不符，請重試或使用原本的手動功能。'})
    except urllib.error.HTTPError as exc:
        return res('429 Too Many Requests' if exc.code==429 else '502 Bad Gateway',{'error':'Groq 額度已達上限。' if exc.code==429 else '模型連線未成功，請確認後端設定。'})
    except Exception: return res('502 Bad Gateway',{'error':'AI 暫時無法回應，請稍後再試。'})

if __name__=='__main__':
    with make_server('127.0.0.1',int(os.getenv('PORT','8000')),application) as s:
        print('http://127.0.0.1:'+str(s.server_port)); s.serve_forever()
