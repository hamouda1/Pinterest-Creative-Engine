import unittest,tempfile
from pathlib import Path
from PIL import Image
from creative_engine.catalog import match,index_catalog
class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        Image.new("RGB",(30,30)).save(self.root/"a.png")
        self.rows=[{"asin":"B012345678","board_id":"123","board_name":"Pantry","title":"Example","images":["https://example.invalid/a.jpg"]}]
        self.permissions=[{"asin":"B012345678","board_id":"123","rights_confirmed":True,"source_type":"own_photo","source":"own camera","rights_evidence":"operator-owned photo","facts":["Illustrative verified fact"],"local_images":["a.png"]}]
    def tearDown(self):self.tmp.cleanup()
    def test_match(self):
        r=match(self.rows,self.permissions,self.root,self.root/"out")
        self.assertEqual(len(r),1);self.assertTrue((r[0].parent/"provenance.json").exists())
    def test_not_authorized(self):
        self.permissions[0]["source_type"]="amazon_url"
        with self.assertRaises(ValueError):match(self.rows,self.permissions,self.root,self.root/"out")
    def test_unknown_board(self):
        self.permissions[0]["board_id"]="124"
        with self.assertRaises(ValueError):match(self.rows,self.permissions,self.root,self.root/"out")
    def test_ambiguous(self):
        with self.assertRaises(ValueError):index_catalog(self.rows+[dict(self.rows[0],title="Other")])
