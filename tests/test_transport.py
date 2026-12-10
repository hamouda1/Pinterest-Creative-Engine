import json,tempfile,unittest,urllib.error,ssl,http.client
from pathlib import Path
from unittest.mock import patch,MagicMock
from PIL import Image
from creative_engine.gemini import Gemini,ProviderError
class TransportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.a=Path(self.tmp.name)/"a.png";Image.new("RGB",(20,20)).save(self.a)
        self.env=patch.dict("os.environ",{"GEMINI_API_KEY":"fake","GEMINI_MODEL":"gemini-3.8-flash"});self.env.start()
    def tearDown(self):self.env.stop();self.tmp.cleanup()
    def response(self,obj):
        r=MagicMock();r.__enter__.return_value=r;r.read.return_value=json.dumps(obj).encode();return r
    def success(self):return self.response({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{}"}]}}]})
    def listing(self):return self.response({"models":[{"name":"models/gemini-3.5-flash-lite","supportedGenerationMethods":["generateContent"]}]})
    def test_timeout_fallback(self):
        with patch("creative_engine.gemini.urllib.request.urlopen",side_effect=[TimeoutError(),self.listing(),self.success()]):
            c=Gemini(True,2,fallback_model="gemini-3.5-flash-lite")
            self.assertEqual(c.ask("x",{"a":self.a},operation="art_direction"),{})
            self.assertEqual(c.calls,2);self.assertEqual(c.events[0]["error"],"timeout")
            self.assertEqual(c.events[0]["operation"],"art_direction")
    def test_disconnect_retry(self):
        with patch("creative_engine.gemini.urllib.request.urlopen",side_effect=[http.client.RemoteDisconnected(),self.success()]),patch("creative_engine.gemini.time.sleep"):
            c=Gemini(True,2,transient_retry=1)
            self.assertEqual(c.ask("x",{"a":self.a}),{})
            self.assertEqual(c.calls,2)
    def test_tls_fails_closed(self):
        err=urllib.error.URLError(ssl.SSLCertVerificationError("test"))
        with patch("creative_engine.gemini.urllib.request.urlopen",side_effect=err) as u:
            c=Gemini(True,3,transient_retry=1,fallback_model="gemini-3.5-flash-lite")
            with self.assertRaisesRegex(ProviderError,"tls_error"):c.ask("x",{"a":self.a})
            self.assertEqual(u.call_count,1)
    def test_budget_prevents_retry(self):
        with patch("creative_engine.gemini.urllib.request.urlopen",side_effect=TimeoutError()) as u:
            c=Gemini(True,1,transient_retry=1,fallback_model="gemini-3.5-flash-lite")
            with self.assertRaisesRegex(ProviderError,"timeout"):c.ask("x",{"a":self.a})
            self.assertEqual(u.call_count,1)
    def test_truncated_response_retry(self):
        r=MagicMock();r.__enter__.return_value=r;r.read.return_value=b"{"
        with patch("creative_engine.gemini.urllib.request.urlopen",side_effect=[r,self.success()]),patch("creative_engine.gemini.time.sleep"):
            c=Gemini(True,2,transient_retry=1)
            self.assertEqual(c.ask("x",{"a":self.a}),{})
            self.assertEqual(c.events[0]["error"],"invalid_response_encoding")
