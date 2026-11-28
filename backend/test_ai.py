import unittest,tempfile,wave,base64,io
from unittest.mock import patch
from pathlib import Path
from zipfile import ZipFile
import ai_provider as a
from video_report import make
class TestAI(unittest.TestCase):
 def test_evidence_uses_real_offsets(self):
  with patch.object(a,'structured',return_value={'answer':'نص','points':['فكرة'],'evidence':[8,0,8,999]}):
   self.assertEqual(a.answer([(0,123,'speech'),(8,4100,'more')],'','ar')['times_ms'],[4100,123])
 def test_translation_never_drops_rows(self):
  with patch.object(a,'structured',return_value={'translations':['أ']}):
   with self.assertRaisesRegex(ValueError,'ai_invalid_response'):a.translate_rows(['a','b'],'en','ar')
 def test_pcm(self):
  with tempfile.TemporaryDirectory() as d, patch.object(a,'call',return_value=[{'inlineData':{'mimeType':'audio/L16;codec=pcm;rate=24000','data':base64.b64encode(b'\x00\x02'*240).decode()}}]):
   p=Path(d)/'x.wav';a.synthesize('مرحبا',p,'ar','default')
   with wave.open(str(p)) as r:self.assertEqual((r.getnframes(),r.getframerate()),(240,24000))
 def test_docx(self):
  with ZipFile(io.BytesIO(make('أ & ب',[{'start_ms':1000,'original':'<spoken>','translation':'ترجمة'}],{'answer':'شرح','points':['نقطة'],'times_ms':[1000]}))) as z:
   s=z.read('word/document.xml').decode();self.assertIn('&lt;spoken&gt;',s);self.assertIn('شرح',s)
if __name__=='__main__':unittest.main()
