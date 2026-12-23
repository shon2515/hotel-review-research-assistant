"""Hotel review preparation and descriptive NLP for research."""
from collections import Counter
from functools import lru_cache
from io import BytesIO
import hashlib
import re
import unicodedata
import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

FIELDS={
    "Hotel":("hotel_name","hotel","property_name","property","accommodation_name"),
    "City":("city","hotel_city","location"),
    "Country":("country","hotel_country"),
    "Review date":("review_date","date","published_date","reviewdate"),
    "Rating":("reviewer_score","review_score","rating","score","overall_rating"),
    "Positive review":("positive_review","positive","pros"),
    "Negative review":("negative_review","negative","cons"),
    "Review text":("review_text","review","text","content","comment","review_body"),
    "Traveler type":("traveler_type","traveller_type","travel_type"),
}
MAX_ROWS=550_000
MAX_SENTIMENT=20_000
MAX_EXCEL=25_000

def _key(value):
    return re.sub(r"[^a-z0-9]+","_",str(value).strip().lower()).strip("_")

def suggest_mapping(columns):
    by_key={_key(c):c for c in columns}
    return {field:next((by_key[a] for a in aliases if a in by_key),None) for field,aliases in FIELDS.items()}

def header(data, filename, encoding="utf-8-sig", sep=","):
    stream=BytesIO(data)
    if filename.lower().endswith(".xlsx"):
        return pd.read_excel(stream,nrows=0,engine="openpyxl").columns.tolist()
    return pd.read_csv(stream,nrows=0,encoding=encoding,sep=sep).columns.tolist()

def read_data(data,filename,mapping,limit=100_000,encoding="utf-8-sig",sep=","):
    if not 1<=limit<=MAX_ROWS:
        raise ValueError("Invalid row limit.")
    cols=list(dict.fromkeys(c for c in mapping.values() if c is not None))
    if not cols:
        raise ValueError("Map at least one column.")
    args=dict(usecols=cols,nrows=limit+1,dtype=str,keep_default_na=False)
    if filename.lower().endswith(".xlsx"):
        df=pd.read_excel(BytesIO(data),engine="openpyxl",**args)
    else:
        df=pd.read_csv(BytesIO(data),encoding=encoding,sep=sep,**args)
    limited=len(df)>limit
    return df.iloc[:limit].copy(),limited

def prepare(raw,mapping,source,scale=10,dayfirst=False):
    if scale not in (5,10):
        raise ValueError("Rating scale must be 5 or 10.")
    if not any(mapping.get(f) is not None for f in ("Positive review","Negative review","Review text")):
        raise ValueError("Map at least one review text field.")
    if len(raw)==0:raise ValueError("The file contains no data rows.")
    choices=[c for c in mapping.values() if c is not None]
    if len(choices)!=len(set(choices)):raise ValueError("A source column must not be mapped to multiple fields.")
    df=pd.DataFrame(index=raw.index)
    for field in FIELDS:
        col=mapping.get(field)
        if col is not None:
            if col not in raw.columns:raise ValueError(f"Column not found: {col}")
            df[field]=raw[col].fillna("").astype(str).str.strip()
        else:df[field]=""
    df.insert(0,"Source row",range(1,len(df)+1))
    df.insert(1,"Source",str(source))
    for field,placeholder in [("Positive review","no positive"),("Negative review","no negative")]:
        df.loc[df[field].str.casefold()==placeholder,field]=""
    # Prefer a mapped standalone text; otherwise combine the two Booking fields.
    combined=(df["Positive review"]+" "+df["Negative review"]).str.strip()
    df["Text for analysis"]=df["Review text"].where(df["Review text"]!="",combined)
    df["Rating original"]=df["Rating"]
    rating=pd.to_numeric(df["Rating"],errors="coerce")
    valid=rating.between(0,scale,inclusive="both")
    df["Rating 0–10"]=(rating.where(valid)*10/scale).round(4)
    df["Rating valid"]=valid
    df["Rating scale"]=scale
    df["Date original"]=df["Review date"]
    parsed=pd.to_datetime(df["Review date"],errors="coerce",format="mixed",dayfirst=dayfirst,utc=True)
    df["Review date"]=parsed.dt.tz_localize(None).dt.normalize()
    df.drop(columns=["Rating"],inplace=True)
    df["Word count"]=df["Text for analysis"].str.count(r"\S+")
    return df.reset_index(drop=True)

DUP_COLS=["Source","Hotel","City","Country","Date original","Rating original","Text for analysis","Traveler type"]
def quality(df):
    return {
        "Rows":len(df),
        "Missing review text":int(df["Text for analysis"].eq("").sum()),
        "Missing hotel":int(df["Hotel"].eq("").sum()),
        "Missing rating":int(df["Rating original"].eq("").sum()),
        "Invalid nonblank rating":int((~df["Rating valid"] & df["Rating original"].ne("")).sum()),
        "Missing date":int(df["Date original"].eq("").sum()),
        "Unparsed nonblank date":int((df["Date original"].ne("") & df["Review date"].isna()).sum()),
        "Repeated rows (heuristic)":int(df.duplicated(DUP_COLS).sum()),
    }

def clean(df,drop_empty=False,dedup=False):
    if drop_empty:df=df[df["Text for analysis"].ne("")]
    if dedup:df=df.drop_duplicates(DUP_COLS)
    return df.copy()

@lru_cache(maxsize=1)
def analyzer():
    return SentimentIntensityAnalyzer()

def sentiment_label(score):
    return "Positive" if score>=0.05 else ("Negative" if score<=-0.05 else "Neutral")

def analyze_sentiment(df,limit=MAX_SENTIMENT,seed=42):
    if not 1<=limit<=MAX_SENTIMENT:raise ValueError("Invalid sentiment sample size.")
    available=df.loc[df["Text for analysis"].ne("")].copy()
    if len(available)>limit:available=available.sample(n=limit,random_state=seed).sort_values("Source row")
    if available.empty:
        available["VADER compound"]=pd.Series(dtype=float)
        available["Sentiment"]=pd.Series(dtype=str)
        available["Sentiment truncated"]=pd.Series(dtype=bool)
        return available
    model=analyzer()
    # Limit excessively long texts for predictable runtime; flag every truncation.
    available["Sentiment truncated"]=available["Text for analysis"].str.len()>3000
    scores=[model.polarity_scores(t[:3000])["compound"] for t in available["Text for analysis"]]
    available["VADER compound"]=scores
    available["Sentiment"]=[sentiment_label(s) for s in scores]
    return available

STOP=set("a an the to of and in is it was were be been are for with on at as that this we our i my they their you your had have has but or not very so from by room hotel stay rooms stayed night nights really would could there here all more just also one no me us than too".split())

def keywords(series,n=20):
    counts=Counter()
    for s in series:
        counts.update(w for w in re.findall(r"[a-z]+(?:'[a-z]+)?",s.lower()) if len(w)>=3 and w not in STOP)
    return pd.DataFrame(counts.most_common(n),columns=["Word","Count"])

def dataset_hash(data):
    return hashlib.sha256(data).hexdigest()

def csv_bytes(df):
    # Escape formula-like values for spreadsheet clients; numeric columns remain numeric.
    out=df.copy()
    def safe(v):
        if not isinstance(v,str):return v
        probe=unicodedata.normalize("NFKC",v).lstrip(" \t\r\n\ufeff\u200b")
        return "'"+v if probe.startswith(("=","+","-","@")) or v.startswith(("\t","\r","\n")) else v
    for c in out.select_dtypes(include=["object","string"]):
        out[c]=out[c].map(safe)
    return out.to_csv(index=False,date_format="%Y-%m-%d").encode("utf-8-sig")

def excel_bytes(reviews, sentiment, meta):
    if len(reviews)>MAX_EXCEL or len(sentiment)>MAX_EXCEL:
        raise ValueError("Excel export is limited to 25,000 review rows; use CSV for larger datasets.")
    def safe_frame(df):
        for c in df.select_dtypes(include=["object","string"]):
            if df[c].map(lambda v:isinstance(v,str) and len(v)>32767).any():
                raise ValueError("A cell exceeds Excel's text length limit. Use CSV instead.")
        return df
    output=BytesIO()
    with pd.ExcelWriter(output,engine="xlsxwriter",engine_kwargs={"options":{"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False}},datetime_format="yyyy-mm-dd") as writer:
        sheets={"Reviews":safe_frame(reviews),"Sentiment":safe_frame(sentiment),"Research notes":pd.DataFrame(list(meta.items()),columns=["Item","Value"])}
        for name,df in sheets.items():
            df.to_excel(writer,sheet_name=name,index=False)
            ws=writer.sheets[name];ws.freeze_panes(1,0)
            if len(df):ws.autofilter(0,0,len(df),len(df.columns)-1)
            for i,c in enumerate(df.columns):
                ws.set_column(i,i,48 if "review" in c.lower() or "text" in c.lower() or c=="Value" else max(15,min(28,len(c)+3)))
    return output.getvalue()
