import copy,unittest
from creative_engine.art_direction import geometry_gate,validate_direction,CONCEPT,enforce_direction
from creative_engine.quality import validate_evidence,CRITERIA
from test_pipeline import GOOD
def make_plan(y,h,w,x,headline,body,ty):
    return {"concept":{"hook":headline},"elements":[{"type":"image","x":x,"y":y,"width":w,"height":h},{"type":"text","text":headline,"x":60,"y":ty,"width":880,"height":100},{"type":"text","text":body,"x":60,"y":ty+120,"width":880,"height":100}]}
class CreativeRegressionTests(unittest.TestCase):
    def test_reject_original_blog_header(self):
        p=make_plan(340,1110,920,40,"Clear pantry storage made simple","Decanting grains and pasta into clear glass jars keeps everyday essentials visible and easy to grab.",110)
        with self.assertRaisesRegex(ValueError,"Creative regression"):geometry_gate(p)
    def test_reject_reversed_blog_header(self):
        p=make_plan(50,950,900,50,"See pantry staples clearly","Organize grains, oats, and pasta in glass jars with simple labels for an effortless, accessible shelf.",1070)
        with self.assertRaisesRegex(ValueError,"Creative regression"):geometry_gate(p)
    def test_accept_immersive_geometry(self):
        p=make_plan(0,1500,1000,0,"Give your staples a home","Clear jars, simple labels",80)
        self.assertEqual(geometry_gate(p)["photo_box_coverage"],1)
    def test_reject_short_copy_same_generic_geometry(self):
        p=make_plan(0,1050,1000,0,"Give your staples a home","Clear jars, simple labels",1100)
        with self.assertRaisesRegex(ValueError,"isolated"):geometry_gate(p)
    def test_reviewer_requires_observations(self):
        with self.assertRaises(ValueError):validate_evidence(GOOD)
        r=copy.deepcopy(GOOD);r["evidence"]={k:"Specific visible observation for "+k for k in CRITERIA};r["biggest_weakness"]="A visible weakness exists"
        self.assertEqual(validate_evidence(r),r)
