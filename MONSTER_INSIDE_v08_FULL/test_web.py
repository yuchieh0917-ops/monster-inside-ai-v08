"""Offline web integration tests. Fake engine only; never calls Groq."""
import os, unittest, io, json
from unittest.mock import patch
import server
class Fake:
    model='mock-only'; trace=[]
    def emotion(self,text,consent): return {'possible_emotions':[{'emotion':'生氣','evidence':'生氣'}],'recommended_monster':None,'clarification_question':''}
    def chat(self,text,**kw): return {'reply':'測試回應','status':'ok','plan':{'mode':'LISTEN'},'retrieved':[],'memory_used':kw['records']}
    def summary(self,history,consent): return {'event':'測試','feelings':['生氣']}
    def tasks(self,text,consent,requested):
        if not requested: raise PermissionError
        return {'tasks':['測試步驟一','測試步驟二']}
class WebTests(unittest.TestCase):
    def call(self,path,p=None,code='test-code'):
        b=json.dumps(p or {}).encode(); status=[]
        env={'PATH_INFO':path,'REQUEST_METHOD':'POST' if p is not None else 'GET','CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(b)),'wsgi.input':io.BytesIO(b),'HTTP_X_DEMO_CODE':code}
        r=b''.join(server.application(env,lambda s,h:status.append(s)))
        return status[0],r
    def setUp(self):
        server._recent.clear();server._daily.clear();self.p=patch.dict(os.environ,{'GROQ_API_KEY':'fake','DEMO_ACCESS_CODE':'test-code'});self.p.start();self.e=patch('server.make_engine',return_value=Fake());self.e.start()
    def tearDown(self): self.e.stop();self.p.stop()
    def test_home(self): self.assertIn(b'MONSTER INSIDE',self.call('/')[1])
    def test_auth(self): self.assertTrue(self.call('/api/emotion',{'consent':True,'text':'生氣'},'wrong')[0].startswith('401'))
    def test_consent(self): self.assertTrue(self.call('/api/emotion',{'text':'生氣'})[0].startswith('403'))
    def test_emotion(self): self.assertEqual(json.loads(self.call('/api/emotion',{'consent':True,'text':'生氣'})[1])['result']['possible_emotions'][0]['emotion'],'生氣')
    def test_memory_off(self): self.assertEqual(json.loads(self.call('/api/chat',{'consent':True,'text':'測試','records':[{'summary':'秘密'}]})[1])['result']['memory_used'],[])
    def test_summary(self): self.assertTrue(self.call('/api/summary',{'consent':True,'history':[]})[0].startswith('200'))
    def test_tasks_permission(self): self.assertTrue(self.call('/api/tasks',{'consent':True,'text':'測試'})[0].startswith('403'))
    def test_quota(self):
        for _ in range(6): self.call('/api/emotion',{'consent':True,'text':'生氣'})
        self.assertTrue(self.call('/api/emotion',{'consent':True,'text':'生氣'})[0].startswith('429'))
if __name__=='__main__':unittest.main()
