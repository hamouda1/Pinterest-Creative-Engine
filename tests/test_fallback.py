import json,tempfile,unittest,urllib.error
from pathlib import Path
from unittest.mock import patch,MagicMock
from PIL import Image
from creative_engine.gemini import Gemini,ProviderError
class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.a=Path(self.tmp.name)/"a.png";Image.new("RGB",(20,20)).save(self.a)
    def tearDown(self):self.tmp.cleanup()
    def response(self,obj):
        r=MagicMock();r.__enter__.return_value=r;r.read.return_value=json.dumps(obj).encode();return r
    def error(self,code):return urllib.error.HTTPError("https://example.invalid",code,"error",{},None)
    def success(self):return self.response({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{}"}]}}]})
    def listing(self,available=True):return self.response({"models":[{"name":"models/gemini-3.5-flash-lite","supportedGenerationMethods":["generateContent"]}] if available else []})
    def test_switch(self):
        with patch.dict("os.environ",{"GEMINI_API_KEY":"fake","GEMINI_MODEL":"gemini-3.8-flash"}),patch("creative_engine.gemini.urllib.request.urlopen",side_effect=[self.error(503),self.listing(),self.success()]) as url:
            g=Gemini(True,3,fallback_model="gemini-3.5-flash-lite")
            self.assertEqual(g.ask("x",{"a":self.a}),{})
            self.assertEqual(g.calls,2);self.assertEqual(g.active_model,"gemini-3.5-flash-lite")
            self.assertIn("gemini-3.5-flash-lite:generateContent",url.call_args_list[-1].args[0].full_url)
            self.assertEqual([e.get("http") for e in g.events if e["stage"]=="generation"],[503,200])
    def test_unavailable_fallback(self):
        with patch.dict("os.environ",{"GEMINI_API_KEY":"fake","GEMINI_MODEL":"gemini-3.8-flash"}),patch("creative_engine.gemini.urllib.request.urlopen",side_effect=[self.error(503),self.listing(False)]):
            g=Gemini(True,3,fallback_model="gemini-3.5-flash-lite")
            with self.assertRaises(ProviderError):g.ask("x",{"a":self.a})
            self.assertEqual(g.calls,1)
    def test_never_switch_on_quota(self):
        with patch.dict("os.environ",{"GEMINI_API_KEY":"fake","GEMINI_MODEL":"gemini-3.8-flash"}),patch("creative_engine.gemini.urllib.request.urlopen",side_effect=self.error(429)) as url:
            g=Gemini(True,3,fallback_model="gemini-3.5-flash-lite")
            with self.assertRaises(ProviderError):g.ask("x",{"a":self.a})
            self.assertEqual(url.call_count,1)
    def test_never_exceed_budget(self):
        with patch.dict("os.environ",{"GEMINI_API_KEY":"fake","GEMINI_MODEL":"gemini-3.8-flash"}),patch("creative_engine.gemini.urllib.request.urlopen",side_effect=[self.error(503),self.listing(),self.error(503)]):
            g=Gemini(True,2,transient_retry=1,fallback_model="gemini-3.5-flash-lite")
            with self.assertRaises(ProviderError):g.ask("x",{"a":self.a})
            self.assertEqual(g.calls,2)
