import unittest,copy
from test_pipeline import PLAN,GOOD
from creative_engine.editorial import validate_concept,BRIEF
from creative_engine.layout import validate
from creative_engine.quality import review_verdict
class EditorialTests(unittest.TestCase):
    def test_concept(self):
        p=copy.deepcopy(PLAN)
        p["concept"]={"audience":"US readers","intent":"organize pantry","reader_need":"find things","hook":"Pantry ideas","click_reason":"consider organization ideas","visual_strategy":"large product photo","primary_asset":"a"}
        self.assertEqual(validate_concept(validate(p,{"a":None}),{"a":None}),p)
        p["concept"]["hook"]="Wrong title"
        with self.assertRaises(ValueError):validate_concept(p,{"a":None})
    def test_generic_pretty_pin_rejected(self):
        r=copy.deepcopy(GOOD)
        r["scores"]["click_intent"]=6
        self.assertFalse(review_verdict(r))
    def test_small_product_rejected(self):
        r=copy.deepcopy(GOOD);r["scores"]["product_prominence"]=7
        self.assertFalse(review_verdict(r))
    def test_ad_rejected(self):
        r=copy.deepcopy(GOOD);r["scores"]["non_ad_aesthetic"]=7
        self.assertFalse(review_verdict(r))
    def test_brief_not_template(self):
        self.assertIn("not a fixed arrangement",BRIEF)
        self.assertIn("provisional test targets",BRIEF)
