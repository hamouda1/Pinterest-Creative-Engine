import copy,unittest,tempfile
from pathlib import Path
from PIL import Image
from creative_engine.layout import validate
from creative_engine.gemini import plan_design
from creative_engine.demo import demo
from creative_engine.render import html_document
class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.plan={"background":"#FFFFFF","elements":[{"type":"image","source":"a","fit":"contain","x":0,"y":0,"width":1000,"height":1000},{"type":"text","text":"Pantry ideas","font":"serif","size":70,"color":"#222222","align":"left","x":20,"y":1050,"width":960,"height":300}]}
    def test_valid(self): self.assertEqual(validate(self.plan,{"a":None}),self.plan)
    def test_invalid_source(self):
        with self.assertRaises(ValueError): validate(self.plan,{})
    def test_bounds(self):
        self.plan["elements"][1]["x"]=90
        with self.assertRaises(ValueError): validate(self.plan,{"a":None})
    def test_unknown_field(self):
        self.plan["elements"][1]["onclick"]="alert(1)"
        with self.assertRaises(ValueError): validate(self.plan,{"a":None})
    def test_api_gate(self):
        with self.assertRaises(PermissionError): plan_design({}, {})
    def test_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"a.png"; Image.new("RGB",(10,10)).save(path)
            self.plan["elements"][1]["text"]="<script>alert(1)</script>"
            result=html_document(self.plan,{"a":path})
            self.assertNotIn("<script>",result)
            self.assertIn("&lt;script&gt;",result)
    def test_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo(Path(tmp))
            for i in range(1,4):
                with Image.open(Path(tmp)/f"concept-{i}.png") as im: self.assertEqual(im.size,(1000,1500))
if __name__=="__main__": unittest.main()
