import tempfile,unittest
from pathlib import Path
from PIL import Image,ImageDraw
from creative_engine.vision import analyze,projected,metrics
from creative_engine.optimize import candidates
from creative_engine.layout import validate
from creative_engine.render import html_document,render
class VisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/"a.png"
        im=Image.new("RGB",(600,900),"#eee1cd");d=ImageDraw.Draw(im)
        for x in range(320,560,12):d.rectangle((x,220,x+6,750),fill="#24392b")
        im.save(self.p);self.assets={"a":self.p}
    def tearDown(self):self.tmp.cleanup()
    def test_attention(self):
        a=analyze(self.p)
        self.assertGreater(a["high_attention_zones"][-1]["attention"],a["low_attention_zones"][0]["attention"])
        self.assertTrue(1<=len(a["palette"])<=5)
    def plan(self):
        return {"background":"#ffffff","concept":{"hook":"Make space for order"},"elements":[{"type":"image","source":"a","fit":"cover","x":0,"y":0,"width":1000,"height":1500},{"type":"text","text":"Make space for order","font":"serif","size":70,"color":"#222222","align":"left","x":40,"y":50,"width":550,"height":200}]}
    def test_candidates(self):
        p=self.plan();r=candidates(p,self.assets)
        self.assertGreater(len(r),1);self.assertLessEqual(len(r),5)
        self.assertEqual([x[0] for x in r],sorted(x[0] for x in r))
        self.assertTrue(all(x[1]["concept"]==p["concept"] for x in r))
    def test_svg_and_clip(self):
        p=self.plan();p["elements"][0]["clip"]="arch"
        p["elements"].append({"type":"path","x":10,"y":10,"width":90,"height":90,"points":[[0,0],[50,100],[100,0]],"color":"#112233","closed":False,"stroke_width":2})
        doc=html_document(p,self.assets)
        self.assertIn("<polyline",doc);self.assertIn("clip-path:inset",doc)
        p["elements"][-1]["points"][0]=["bad",0]
        with self.assertRaises(ValueError):validate(p,self.assets)
    def test_autofit(self):
        p=self.plan();p["elements"][1].update(size=100,width=450,height=200)
        diag={}
        render(p,self.assets,Path(self.tmp.name)/"fitted.png",auto_fit=True,diagnostics=diag)
        self.assertGreater(diag["min_contrast_p20"],1)
        self.assertLessEqual(p["elements"][1]["size"],100)
        self.assertTrue((Path(self.tmp.name)/"fitted.png").exists())
    def test_render_best(self):
        from creative_engine.optimize import render_best
        result,report=render_best(self.plan(),self.assets,Path(self.tmp.name)/"best.png")
        self.assertEqual(result["concept"],self.plan()["concept"])
        self.assertGreaterEqual(report["render_metrics"]["min_contrast_p20"],2)
        self.assertGreaterEqual(len(report["attempts"]),1)
