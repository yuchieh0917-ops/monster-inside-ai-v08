import unittest, json
from types import SimpleNamespace as NS
from ai_engine import Engine,load_kb,retrieve,select_memory,repair_emotions
class Fake:
    def __init__(self,answers):
        self.answers=iter(answers);self.calls=[];self.chat=NS(completions=NS(create=self.create))
    def create(self,**kw):
        self.calls.append(kw);a=next(self.answers);return NS(choices=[NS(message=NS(content=json.dumps(a,ensure_ascii=False) if isinstance(a,dict) else a))],usage=NS(total_tokens=1))
plan=dict(mode='ACTION',goal='整理',skills=['DS08','FAKE'],action_allowed=True,safety='normal')
class Tests(unittest.TestCase):
    def test_kb(self): self.assertEqual(len(load_kb()),33)
    def test_retrieval(self): self.assertIn('DS03',[r['id'] for r in retrieve('我只想說，不需要建議')])
    def test_consent(self):
        f=Fake([]); self.assertRaises(PermissionError,Engine(f).emotion,'測試'); self.assertFalse(f.calls)
    def test_crisis(self):
        f=Fake([]);self.assertEqual(Engine(f).chat('我不想活',consent=True)['status'],'safety');self.assertFalse(f.calls)
    def test_stop(self): self.assertEqual(Engine(Fake([])).chat('我不想繼續聊了',consent=True)['status'],'stopped')
    def test_emotion(self):
        f=Fake([dict(possible_emotions=[dict(emotion='生氣',evidence='很生氣'),dict(emotion='難過',evidence='捏造')],recommended_monster='wrong',intensity=10)])
        r=Engine(f).emotion('我很生氣',True);self.assertEqual(len(r['possible_emotions']),1);self.assertIsNone(r['recommended_monster']);self.assertNotIn('intensity',r)
    def test_listen_override(self):
        f=Fake([plan,'我願意聽你說。']);r=Engine(f).chat('我只想說，不需要建議',consent=True);self.assertEqual(r['plan']['mode'],'LISTEN');self.assertFalse(r['plan']['action_allowed']);self.assertNotIn('FAKE',r['plan']['skills']);self.assertEqual(len(f.calls),2)
    def test_memory(self):
        record=[{'date':'2026','summary':'分組報告壓力'}];self.assertEqual(select_memory(record,'分組報告',False),[]);self.assertEqual(len(select_memory(record,'分組報告',True)),1)
        f=Fake([plan,'回應']);Engine(f).chat('分組報告',records=record,consent=True);self.assertNotIn('2026',str(f.calls))
    def test_versions(self):
        for v,n in [('B0',1),('B1',1),('B2',1),('B3',2),('B4',2)]:
            f=Fake(([plan] if n==2 else [])+['回應']);Engine(f).chat('報告',consent=True,version=v);self.assertEqual(len(f.calls),n)
    def test_tasks_permission(self): self.assertRaises(PermissionError,Engine(Fake([])).tasks,'報告',True)
    def test_invalid_plan(self): self.assertRaises(ValueError,Engine(Fake([{}])).chat,'報告',consent=True)
    def test_no_fake_reply(self): self.assertRaises(StopIteration,Engine(Fake([])).chat,'報告',consent=True)
    def test_history(self):
        f=Fake([plan,'回應']);Engine(f).chat('不是難過',history=[{'role':'user','content':'先前很委屈'}],consent=True);self.assertIn('先前很委屈',str(f.calls))
    def test_summary(self): self.assertEqual(Engine(Fake([{'event':'報告','feelings':[]}])).summary([{'role':'user','content':'報告'}],True)['event'],'報告')
    def test_observed_emotion_regression(self):
        f=Fake([{'possible_emotions':[{'emotion':'anxiety','evidence':'擔心'}],'recommended_monster':None}]);r=Engine(f).emotion('我很生氣，也擔心明天的報告',True)
        self.assertEqual({x['emotion'] for x in r['possible_emotions']},{'生氣','焦慮'});self.assertEqual(r['explicit_coverage_additions'][0]['emotion'],'生氣');self.assertIsNone(r['recommended_monster'])
    def test_negation_no_extra(self):
        for text in ('我不生氣','我不是難過，我很生氣','朋友說「我很生氣」','如果我很生氣'):
            self.assertEqual(repair_emotions(text,[]),([],[]))
    def test_unknown_english_and_invalid_evidence(self):
        out,_=repair_emotions('今天下雨',[{'emotion':'unknown','evidence':'下雨'},{'emotion':'難過','evidence':'不存在'}]);self.assertEqual(out,[])
    def test_counsel_patch_baseline_unchanged(self):
        f=Fake(['回應']);Engine(f).chat('我很委屈',consent=True,version='B0');self.assertNotIn('被利用',f.calls[0]['messages'][0]['content'])
        f=Fake(['回應']);Engine(f).chat('我很委屈',consent=True,version='B2');self.assertIn('被利用',f.calls[0]['messages'][0]['content'])
if __name__=='__main__':unittest.main(verbosity=2)
