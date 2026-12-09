import copy,json,tempfile,unittest
from pathlib import Path
from PIL import Image
from creative_engine.pipeline import batch,load_product
from creative_engine.quality import review_verdict
from creative_engine.gemini import BudgetError,ProviderError,Gemini
from creative_engine.handoff import approve
from unittest.mock import patch
PLAN={"background":"#FFFFFF","elements":[{"type":"image","source":"a","fit":"contain","x":0,"y":0,"width":1000,"height":1000},{"type":"text","text":"Pantry ideas","font":"serif","size":70,"color":"#222222","align":"left","x":20,"y":1050,"width":960,"height":300}]}
GOOD={"scores":{"composition":8,"readability":8,"product_fidelity":9,"editorial_value":8,"truthfulness":9,"product_prominence":9,"click_intent":8,"non_ad_aesthetic":8},"blockers":[],"feedback":"","verdict":"accept"}
class Fake:
    model="mock"
    def __init__(self,verdicts=None,max_calls=10):
        self.calls=0;self.max_calls=max_calls;self.usage={};self.verdicts=list(verdicts or [GOOD])
    def design(self,*args):
        self.calls+=1;return copy.deepcopy(PLAN)
    def review(self,*args):
        self.calls+=1;return copy.deepcopy(self.verdicts.pop(0))
def renderer(plan,assets,path):
    Image.new("RGB",(1000,1500),"white").save(path)
class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        Image.new("RGB",(30,30)).save(self.root/"a.png")
        self.product=self.root/"product.json"
        self.data={"rights_confirmed":True,"product":{"title":"Example","facts":["Illustration"]},"assets":{"a":"a.png"}}
        self.product.write_text(json.dumps(self.data))
        self.out=self.root/"out"
    def tearDown(self): self.tmp.cleanup()
    def run_batch(self,fake,corrections=1):
        return batch([self.product],self.out,fake,1,corrections,renderer)
    def test_accept_and_resume(self):
        f=Fake();rows=self.run_batch(f)
        self.assertEqual(rows[0]["status"],"review_passed");self.assertEqual(f.calls,2)
        self.assertEqual(self.run_batch(f),rows);self.assertEqual(f.calls,2)
    def test_revision(self):
        bad=copy.deepcopy(GOOD);bad["blockers"]=["text too small"]
        f=Fake([bad,GOOD]);row=self.run_batch(f)[0]
        self.assertEqual(row["status"],"review_passed");self.assertEqual(f.calls,4)
    def test_reject(self):
        bad=copy.deepcopy(GOOD);bad["scores"]["truthfulness"]=2
        self.assertEqual(self.run_batch(Fake([bad]),0)[0]["status"],"rejected")
    def test_budget(self):
        f=Fake(max_calls=1)
        with self.assertRaises(BudgetError): self.run_batch(f)
        self.assertEqual(f.calls,0)
        self.assertTrue((self.out/"batch-summary.json").exists())
    def test_rights(self):
        self.data["rights_confirmed"]=False;self.product.write_text(json.dumps(self.data))
        with self.assertRaises(ValueError): load_product(self.product)
    def test_handoff_and_tamper(self):
        self.run_batch(Fake())
        folder=next(self.out.glob("*/variant-1"))
        target=approve(folder,self.root/"approved","product1","board1","reviewer",True)
        self.assertTrue((target/"manifest.json").exists())
        (folder/"design.png").write_bytes(b"tampered")
        with self.assertRaises(ValueError): approve(folder,self.root/"other","product1","board1","reviewer",True)
    def test_review_schema(self):
        with self.assertRaises(ValueError): review_verdict({"verdict":"accept"})
    def test_provider_budget(self):
        with patch.dict("os.environ",{"GEMINI_API_KEY":"fake"}):
            g=Gemini(True,1);g.calls=1
            with self.assertRaises(BudgetError): g.ask("x",{})
    def test_reject_export(self):
        bad=copy.deepcopy(GOOD);bad["verdict"]="revise"
        self.run_batch(Fake([bad]),0)
        with self.assertRaises(ValueError): approve(next(self.out.glob("*/variant-1")),self.root/"approved","p","b","r",True)
