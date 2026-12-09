import json,tempfile,unittest,copy,urllib.error
from pathlib import Path
from unittest.mock import patch,MagicMock
from PIL import Image
from creative_engine.gemini import Gemini,ProviderError
from creative_engine.intake import prepare
from creative_engine.pipeline import batch
from creative_engine.worker import tick
from test_pipeline import Fake,GOOD,renderer
class OperationalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        Image.new("RGB",(30,30)).save(self.root/"a.png")
        self.record={"asin":"B012345678","board_id":"123","title":"Example","facts":["Illustrative asset"],"local_images":["a.png"],"rights_confirmed":True}
    def tearDown(self):self.tmp.cleanup()
    def test_intake(self):
        p=prepare(self.record,self.root,self.root/"private"/"inputs")
        self.assertEqual(json.loads(p.read_text())["product"]["asin"],"B012345678")
    def test_intake_escape(self):
        self.record["local_images"]=["../a.png"]
        with self.assertRaises(ValueError):prepare(self.record,self.root,self.root/"out")
    def test_no_input(self):
        self.assertEqual(tick(self.root/"empty")["status"],"no_pending_inputs")
    def test_transient_retry(self):
        response=MagicMock()
        response.__enter__.return_value=response
        response.read.return_value=json.dumps({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{}"}]}}]}).encode()
        err=urllib.error.HTTPError("https://example.invalid",503,"unavailable",{},None)
        with patch.dict("os.environ",{"GEMINI_API_KEY":"fake"}),patch("creative_engine.gemini.urllib.request.urlopen",side_effect=[err,response]),patch("creative_engine.gemini.time.sleep"):
            g=Gemini(True,2,transient_retry=1)
            self.assertEqual(g.ask("test",{"a":self.root/"a.png"}),{})
            self.assertEqual(g.calls,2)
    def test_quota_no_retry(self):
        err=urllib.error.HTTPError("https://example.invalid",429,"quota",{},None)
        with patch.dict("os.environ",{"GEMINI_API_KEY":"fake"}),patch("creative_engine.gemini.urllib.request.urlopen",side_effect=err):
            g=Gemini(True,2,transient_retry=1)
            with self.assertRaises(ProviderError):g.ask("test",{"a":self.root/"a.png"})
            self.assertEqual(g.calls,1)
    def test_resume_review(self):
        p=prepare(self.record,self.root,self.root/"inputs")
        # Existing fake uses asset 'a'; adapt it to intake's photo ID.
        class C(Fake):
            def design(self,*args):
                plan=super().design(*args);plan["elements"][0]["source"]="photo_1";return plan
        class Fail(C):
            def review(self,*args):
                self.calls+=1;raise ProviderError("simulated 503")
        f=Fail()
        with self.assertRaises(ProviderError):batch([p],self.root/"renders",f,1,1,renderer)
        c=C()
        r=batch([p],self.root/"renders",c,1,1,renderer)
        self.assertEqual(c.calls,1)
        self.assertEqual(r[0]["status"],"review_passed")
