import unittest
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import pandas as pd
from research import *
from sample import sample_reviews

class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.raw=pd.DataFrame({"Hotel_Name":["A","A","B","B"],"Review_Date":["8/3/2017","8/3/2017","bad",""],"Reviewer_Score":["8","8","11",""],"Positive_Review":["Great service","Great service","No Positive","No Positive"],"Negative_Review":["No Negative","No Negative","Terrible room","No Negative"],"Reviewer_Name":["Private"]*4})
        self.mapping=suggest_mapping(self.raw.columns)
        self.df=prepare(self.raw,self.mapping,"Test")
    def test_mapping(self):
        self.assertEqual(self.mapping["Hotel"],"Hotel_Name")
        self.assertEqual(self.mapping["Rating"],"Reviewer_Score")
        self.assertIsNone(self.mapping["Review text"])
        self.assertNotIn("Reviewer_Name",self.df)
    def test_placeholder(self):
        self.assertEqual(self.df["Text for analysis"].tolist(),["Great service","Great service","Terrible room",""])
        self.assertEqual(self.df["Word count"].tolist(),[2,2,2,0])
    def test_ratings(self):
        self.assertEqual(self.df.loc[0,"Rating 0–10"],8)
        self.assertTrue(pd.isna(self.df.loc[2,"Rating 0–10"]))
        q=quality(self.df)
        self.assertEqual(q["Invalid nonblank rating"],1)
        self.assertEqual(q["Missing rating"],1)
    def test_scale(self):
        r=pd.DataFrame({"rating":["4.5","6"],"review":["good","bad"]})
        d=prepare(r,suggest_mapping(r.columns),"Test",5)
        self.assertEqual(d.loc[0,"Rating 0–10"],9)
        self.assertTrue(pd.isna(d.loc[1,"Rating 0–10"]))
    def test_date(self):
        self.assertEqual(self.df.loc[0,"Review date"],pd.Timestamp("2017-08-03"))
        self.assertEqual(quality(self.df)["Unparsed nonblank date"],1)
    def test_clean(self):
        self.assertEqual(quality(self.df)["Repeated rows (heuristic)"],1)
        self.assertEqual(len(clean(self.df,True,True)),2)
        self.assertEqual(len(self.df),4)
    def test_csv_import(self):
        data=self.raw.to_csv(index=False).encode()
        cols=header(data,"test.csv")
        self.assertIn("Hotel_Name",cols)
        raw,limited=read_data(data,"test.csv",self.mapping,limit=2)
        self.assertTrue(limited)
        self.assertEqual(len(raw),2)
        self.assertNotIn("Reviewer_Name",raw)
    def test_xlsx_import(self):
        out=BytesIO()
        self.raw.to_excel(out,index=False,engine="xlsxwriter")
        raw,limited=read_data(out.getvalue(),"test.xlsx",self.mapping,limit=10)
        self.assertFalse(limited)
        self.assertEqual(len(raw),4)
    def test_invalid_map(self):
        with self.assertRaises(ValueError):prepare(self.raw,{},"Test")
    def test_sentiment(self):
        scored=analyze_sentiment(self.df,10)
        self.assertEqual(len(scored),3)
        self.assertEqual(scored.iloc[0].Sentiment,"Positive")
        self.assertEqual(scored.iloc[2].Sentiment,"Negative")
    def test_sampling(self):
        d=prepare(sample_reviews(),suggest_mapping(sample_reviews().columns),"Demo")
        a=analyze_sentiment(d,20)
        b=analyze_sentiment(d,20)
        self.assertEqual(len(a),20)
        self.assertEqual(a["Source row"].tolist(),b["Source row"].tolist())
    def test_empty_sentiment(self):
        d=self.df.iloc[3:]
        self.assertEqual(len(analyze_sentiment(d,10)),0)
    def test_keywords(self):
        k=keywords(["Clean staff clean room","Clean service"])
        self.assertEqual(k.iloc[0].tolist(),["clean",3])
    def test_csv_formula(self):
        d=pd.DataFrame({"Review":["=1+2"," @SUM(A1)","normal"],"Rating":[-1,2,3]})
        t=csv_bytes(d).decode("utf-8-sig")
        self.assertIn("'=1+2",t);self.assertIn("' @SUM(A1)",t);self.assertIn(",-1",t)
    def test_excel_export(self):
        df=pd.DataFrame({"Review":["=1+2","https://example.com"],"Rating":[3,4]})
        result=excel_bytes(df,pd.DataFrame({"Sentiment":["Neutral"]}),{"Source":"Test"})
        with ZipFile(BytesIO(result)) as z:
            self.assertIn("xl/worksheets/sheet3.xml",z.namelist())
            xml=z.read("xl/worksheets/sheet1.xml")
            ns={"x":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            root=ET.fromstring(xml)
            self.assertFalse(root.findall(".//x:f",ns))
            self.assertFalse(root.findall(".//x:hyperlink",ns))
        with self.assertRaises(ValueError):excel_bytes(pd.DataFrame({"Review":["x"*32768]}),pd.DataFrame(),{})
if __name__=="__main__":unittest.main()
