"""Same-origin classroom demo. No database, no request-body logging."""
import os, json, hmac, time, threading, sys
from pathlib import Path
from wsgiref.simple_server import make_server
from ai_engine import Engine
ROOT=Path(__file__).resolve().parent
# v0.8.1: use the same official Groq SDK as the validated Colab notebook.
# The key and input/response bodies are never written to diagnostic logs.
def make_engine():
    from groq import Groq
    return Engine(Groq(api_key=os.environ['GROQ_API_KEY'].strip(),timeout=55.0,max_retries=0))

KNOWN_GROQ_CODES={
    'invalid_api_key','invalid_request_error','model_not_found','model_decommissioned',
    'model_permission_denied','permission_denied','rate_limit_exceeded',
    'json_validate_failed','service_unavailable','unsupported_country_region_territory',
    'authentication_error','authorization_error','server_error','invalid_model',
    'invalid_request','invalid_json','context_length_exceeded','insufficient_quota',
}
def upstream_failure(exc,path):
    status=getattr(exc,'status_code',None)
    cls=type(exc).__name__
    if isinstance(status,int) and 400<=status<=599:
        body=getattr(exc,'body',None)
        detail=body.get('error',body) if isinstance(body,dict) else {}
        code=detail.get('code') if isinstance(detail,dict) else None
        if not isinstance(code,str) or code not in KNOWN_GROQ_CODES:
            code='gateway_html' if isinstance(body,str) and ('<html' in body.lower() or '<!doctype html' in body.lower()) else 'unspecified'
        print(f'[AI v0.8.1] route={path} upstream_http={status} code={code}',file=sys.stderr,flush=True)
        hints={400:'請求或模型參數遭拒絕',401:'API 金鑰認證失敗',403:'服務或帳號權限拒絕',404:'指定模型或 API 資源不存在',413:'請求過大',422:'請求無法處理',429:'已達模型額度或頻率限制'}
        hint=hints.get(status,'Groq 服務暫時無法完成請求')
        return ('429 Too Many Requests' if status==429 else '502 Bad Gateway',
                {'error':f'Groq HTTP {status}（{code}）：{hint}。'})
    if cls in ('APIConnectionError','APITimeoutError'):
        print(f'[AI v0.8.1] route={path} upstream_connection={cls}',file=sys.stderr,flush=True)
        return '502 Bad Gateway',{'error':f'Groq 連線或等待回應逾時（{cls}）。'}
    if isinstance(exc,ModuleNotFoundError) and getattr(exc,'name',None)=='groq':
        print('[AI v0.8.1] Groq SDK dependency missing',file=sys.stderr,flush=True)
        return '502 Bad Gateway',{'error':'Groq SDK 尚未安裝，請確認 requirements.txt 已更新並重新部署。'}
    print(f'[AI v0.8.1] route={path} unknown_backend_error',file=sys.stderr,flush=True)
    return '502 Bad Gateway',{'error':'AI 暫時無法回應（後端未分類錯誤）。'}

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
    code=os.getenv('DEMO_ACCESS_CODE',''); key=os.getenv('GROQ_API_KEY','').strip()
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
    e=None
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
    except Exception as exc:
        status,payload=upstream_failure(exc,path)
        return res(status,payload)
    finally:
        try:
            close=getattr(getattr(e,'client',None),'close',None)
            if callable(close): close()
        except Exception:
            pass

if __name__=='__main__':
    with make_server('127.0.0.1',int(os.getenv('PORT','8000')),application) as s:
        print('http://127.0.0.1:'+str(s.server_port)); s.serve_forever()
