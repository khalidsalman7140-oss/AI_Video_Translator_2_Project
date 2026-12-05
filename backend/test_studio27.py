import os, unittest
from unittest.mock import patch
from studio_agents import local, review, analyze
from engine_router import chat
from audio_engines import label, select_voice

class StudioTests(unittest.TestCase):
 def test_local_evidence(self):
  rows=[(0,40,'Water keeps plants alive'),(1,2000,'Cars drive quickly')]
  self.assertEqual(local(rows,'plants','en')['times_ms'],[40]);self.assertEqual(local(rows,'rocket','en')['points'],[])
 def test_review_rejects_overlap(self):
  with self.assertRaisesRegex(ValueError,'invalid_timing'):review([{'start_ms':1,'end_ms':60},{'start_ms':40,'end_ms':80}],['a','b'])
 def test_turn_assignment(self):
  rows=[dict(start_ms=5,end_ms=940),dict(start_ms=1000,end_ms=2400)]
  self.assertEqual([r['speaker'] for r in label(rows,[(0,940,'one'),(1000,2400,'two')])],['one','two'])
  with patch.dict(os.environ,{'SPEAKER_VOICES_JSON':'{"two":"lower"}'}):self.assertEqual(select_voice(rows[1],'default'),'lower')
 def test_provider_contract_and_evidence(self):
  with patch.dict(os.environ,{'TEXT_PROVIDER':'ollama','TEXT_MODEL':'configured'}),patch('engine_router.request',return_value={'choices':[{'message':{'content':'{"answer":"text"}'}}]}) as api:
   self.assertEqual(chat('instruction',{})['answer'],'text');self.assertTrue(api.call_args.args[0].endswith('/v1/chat/completions'))
  with patch('studio_agents.text_provider',return_value='groq'),patch('studio_agents.chat',return_value={'answer':'text','evidence':[1,8],'frame_ms':[100]}):
   self.assertEqual(analyze([(1,10,'a')],'question','en',None,120)['times_ms'],[10])
