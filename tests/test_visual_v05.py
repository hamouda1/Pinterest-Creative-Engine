import copy,tempfile,unittest,json
from pathlib import Path
from PIL import Image
from test_pipeline import PLAN,GOOD
from creative_engine.layout import validate
from creative_engine.render import html_document,render
from creative_engine.references import validate_profile,analyze,FIELDS
from creative_engine.quality import review_verdict
class VisualTests(unittest.TestCase):
    def test_extended_scene(self):
        p=copy.deepcopy(PLAN)
        p["elements"][0].update(focus_x=12,focus_y=80)
        p["elements"].insert(1,{"type":"gradient","x":0,"y":0,"width":1000,"height":1000,"color":"#121212","end_color":"#121212","angle":180,"opacity":0.4,"end_opacity":0})
        p["elements"][2].update(font="editorial-serif",italic=True,tracking=2,leading=1.1,valign="middle")
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/"a.png";Image.new("RGB",(30,30),"white").save(a)
            html=html_document(p,{"a":a})
            self.assertIn("object-position:12% 80%",html);self.assertIn("linear-gradient",html);self.assertIn("justify-content:center",html)
            render(p,{"a":a},Path(tmp)/"out.png")
    def test_injection(self):
        p=copy.deepcopy(PLAN);p["elements"][1]["font"]="serif;position:fixed"
        with self.assertRaises(ValueError):validate(p,{"a":None})
    def test_profile(self):
        p={k:["Useful principle"] for k in FIELDS}
        self.assertEqual(validate_profile(p),p)
        p["photography"]=[]
        with self.assertRaises(ValueError):validate_profile(p)
    def test_schema_diagnostic(self):
        p=copy.deepcopy(GOOD);del p["scores"]["click_intent"]
        with self.assertRaisesRegex(ValueError,"click_intent"):review_verdict(p)
    def test_reference_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i,c in enumerate(("red","blue")):Image.new("RGB",(30,30),c).save(root/f"{i}.png")
            m=root/"refs.json";m.write_text(json.dumps({"rights_confirmed":True,"references":[{"path":f"{i}.png","source":"synthetic test","rights_evidence":"own test"} for i in range(2)]}))
            class Mock:
                def ask(self,prompt,assets):
                    if len(assets)!=2:raise ValueError("Missing references")
                    return {k:["Test principle"] for k in FIELDS}
            self.assertEqual(len(analyze(Mock(),m)["reference_hashes"]),2)
