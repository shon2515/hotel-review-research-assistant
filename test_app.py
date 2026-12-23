import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

class AppTests(unittest.TestCase):
    def test_demo_export(self):
        a=AppTest.from_file(str(Path(__file__).with_name("app.py")),default_timeout=20).run()
        self.assertFalse(a.exception);self.assertFalse(a.error)
        self.assertEqual(a.metric[0].value,"242")
        next(b for b in a.button if b.label=="Prepare Excel workbook").click().run()
        self.assertFalse(a.exception);self.assertFalse(a.error)
        self.assertTrue(any(b.label=="Download Excel workbook" for b in a.get("download_button")))
    def test_clean(self):
        a=AppTest.from_file(str(Path(__file__).with_name("app.py")),default_timeout=20).run()
        next(c for c in a.checkbox if c.label=="Remove repeated rows (heuristic)").check().run()
        self.assertEqual(a.metric[0].value,"241")
        next(c for c in a.checkbox if c.label=="Remove reviews with no text").check().run()
        self.assertEqual(a.metric[0].value,"240")
        next(b for b in a.button if b.label=="Run sentiment analysis").click().run()
        self.assertFalse(a.exception);self.assertFalse(a.error)
        next(b for b in a.button if b.label=="Prepare CSV files").click().run()
        self.assertTrue(any(b.label=="Download sentiment CSV" for b in a.get("download_button")))
if __name__=="__main__":unittest.main()
