import tempfile,json,unittest
from pathlib import Path
from PIL import Image
from creative_engine.references import ensure_profile,FIELDS
class ReferenceCacheTests(unittest.TestCase):
    def test_analyze_once_then_cache_and_invalidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);d=root/"references";d.mkdir()
            for i,c in enumerate(("red","blue")):Image.new("RGB",(20,20),c).save(d/f"{i}.png")
            (d/"manifest.json").write_text(json.dumps({"rights_confirmed":True,"references":[{"path":f"{i}.png","source":"synthetic","rights_evidence":"own test"} for i in range(2)]}))
            calls=[]
            class Mock:
                def ask(self,prompt,assets):
                    calls.append(1);return {k:["Test principle"] for k in FIELDS}
            ensure_profile(root,Mock);ensure_profile(root,Mock)
            self.assertEqual(len(calls),1)
            Image.new("RGB",(20,20),"green").save(d/"1.png")
            ensure_profile(root,Mock);self.assertEqual(len(calls),2)
