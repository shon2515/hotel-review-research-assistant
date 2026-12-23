"""Smart Hotel Review Research Assistant V2."""
from pathlib import Path
import hashlib
import logging
import pandas as pd
import streamlit as st
from research import (FIELDS, MAX_ROWS, MAX_SENTIMENT, MAX_EXCEL, suggest_mapping, header,
    read_data, prepare, quality, clean, analyze_sentiment, keywords, dataset_hash, csv_bytes, excel_bytes)
from sample import sample_reviews

st.set_page_config(page_title="Smart Hotel Review Research Assistant",page_icon="🏨",layout="wide")
st.markdown("""
<style>
.block-container{max-width:1370px;padding-top:2.1rem;padding-bottom:3rem}
[data-testid="stMetric"]{border:1px solid rgba(24,52,71,.15);border-radius:12px;padding:16px}
[data-testid="stSidebar"]{border-right:1px solid rgba(24,52,71,.10)}
h1{letter-spacing:-.035em}
</style>
""",unsafe_allow_html=True)
st.sidebar.title("Hotel Research")
st.sidebar.caption("Review data · text analytics")
st.title("Smart Hotel Review Research Assistant")
st.caption("Prepare hotel reviews for research. Explore ratings, text sentiment and frequently mentioned words.")
source_mode=st.sidebar.radio("Data source",["Sample data","Upload CSV / Excel"])
demo=source_mode=="Sample data"
if demo:
    raw_sample=sample_reviews()
    filename="synthetic_demo.csv"
    payload=raw_sample.to_csv(index=False).encode("utf-8")
    source="Synthetic demo"
    columns=raw_sample.columns.tolist()
    st.sidebar.download_button("Download sample CSV",payload,filename,"text/csv")
    st.info("Fictional demo data — not actual hotel reviews.")
    encoding="utf-8-sig";sep=",";limit=100_000
else:
    uploaded=st.sidebar.file_uploader("Review dataset",type=["csv","xlsx"])
    if uploaded is None:
        st.info("Upload a permitted review dataset or explore the built-in sample.")
        st.stop()
    payload=uploaded.getvalue();filename=uploaded.name
    source=st.sidebar.text_input("Data source / dataset name",value="Booking.com dataset")
    if not source.strip():source="User-provided dataset"
    st.sidebar.caption("Only upload data you are authorized to use. Avoid personal or confidential material, especially on public deployments.")
    if filename.lower().endswith(".csv"):
        encoding=st.sidebar.selectbox("CSV encoding",["utf-8-sig","cp1252","latin-1","cp949"])
        delim=st.sidebar.selectbox("CSV delimiter",["Comma","Semicolon","Tab"])
        sep={"Comma":",","Semicolon":";","Tab":"\t"}[delim]
    else:encoding="utf-8-sig";sep=","
    limit=st.sidebar.number_input("Maximum input rows (first N)",min_value=1000,max_value=MAX_ROWS,value=100_000,step=1000)
    try:columns=header(payload,filename,encoding,sep)
    except Exception:
        st.error("Could not read file headers. Check the format, encoding and delimiter.");st.stop()
digest=dataset_hash(payload)
auto=suggest_mapping(columns)
with st.sidebar.expander("Column mapping",expanded=not demo):
    st.caption("Booking/Kaggle column names are detected automatically. Adjust if needed.")
    choices=[None]+columns
    mapping={}
    for name in FIELDS:
        mapping[name]=st.selectbox(name,choices,index=choices.index(auto[name]),format_func=lambda v:"Not available" if v is None else str(v),key=f"map_{digest}_{name}")
scale=st.sidebar.selectbox("Original rating scale",[10,5],index=0)
dayfirst=st.sidebar.checkbox("Day-first dates (DD/MM/YYYY)",value=False)
signature=(digest,source,tuple(mapping.items()),scale,dayfirst,encoding,sep,limit)
load=st.sidebar.button("Prepare dataset",type="primary",width="stretch")
saved=st.session_state.get("prepared")
if load or (demo and (not saved or saved[0]!=signature)):
    st.session_state.pop("prepared",None);st.session_state.pop("sentiment",None);st.session_state.pop("excel",None);saved=None
    try:
        with st.spinner("Preparing review dataset..."):
            if demo:raw=raw_sample;limited=False
            else:raw,limited=read_data(payload,filename,mapping,int(limit),encoding,sep)
            data=prepare(raw,mapping,source,scale,dayfirst)
        saved=(signature,data,limited)
        st.session_state["prepared"]=saved
    except ValueError as e:st.error(str(e))
    except Exception:
        logging.exception("Import error");st.error("Dataset could not be prepared. Verify the selected columns and file format.")
if not saved or saved[0]!=signature:
    st.info("Confirm the column mapping and click Prepare dataset.")
    st.stop()
data=saved[1]
if saved[2]:st.warning(f"Input limited to the first {len(data):,} rows. This is not a random sample of the full source.")
st.sidebar.divider()
st.sidebar.subheader("Cleaning and filters")
drop_empty=st.sidebar.checkbox("Remove reviews with no text",value=False)
dedup=st.sidebar.checkbox("Remove repeated rows (heuristic)",value=False,help="Identical content may represent distinct reviews; keep unchecked unless justified.")
base=clean(data,drop_empty,dedup)
hotel=st.sidebar.text_input("Hotel contains",value="")
city=st.sidebar.text_input("City contains",value="")
country=st.sidebar.text_input("Country contains",value="")
selected=base
for col,value in [("Hotel",hotel),("City",city),("Country",country)]:
    if value.strip():selected=selected[selected[col].str.contains(value.strip(),case=False,regex=False,na=False)]
date_on=st.sidebar.checkbox("Filter review date")
date_range=None
if date_on:
    dates=base["Review date"].dropna()
    if dates.empty:st.sidebar.warning("No valid dates available.")
    else:
        start=st.sidebar.date_input("From",value=dates.min().date())
        end=st.sidebar.date_input("To",value=dates.max().date())
        date_range=(start,end)
        if start>end:st.warning("Start date must precede end date.");st.stop()
        selected=selected[selected["Review date"].between(pd.Timestamp(start),pd.Timestamp(end))]
rated=selected["Rating 0–10"].dropna()
m=st.columns(4)
m[0].metric("Reviews",f"{len(selected):,}")
m[1].metric("Known hotel names",f"{selected.loc[selected.Hotel.ne(''),'Hotel'].nunique():,}")
m[2].metric("Mean rating / 10",f"{rated.mean():.2f}" if len(rated) else "—")
m[3].metric("Reviews with text",f"{selected['Text for analysis'].ne('').sum():,}")
st.caption(f"Loaded: {len(data):,} · After cleaning: {len(base):,} · Filtered: {len(selected):,} rows. Rating means use valid ratings only.")

filter_sig=(signature,drop_empty,dedup,hotel,city,country,date_on,date_range)
tabs=st.tabs(["Overview","Data quality","Sentiment & keywords","Review explorer","Export"])
with tabs[0]:
    st.subheader("Rating and review activity")
    l,r=st.columns(2)
    with l:
        st.markdown("**Rating distribution (0–10)**")
        if rated.empty:st.info("No valid ratings.")
        else:
            bins=pd.cut(rated,[-.001,2,4,6,8,10],labels=["0–2","2–4","4–6","6–8","8–10"])
            st.bar_chart(bins.value_counts(sort=False).rename("Reviews"))
    with r:
        st.markdown("**Monthly review counts**")
        dates=selected["Review date"].dropna()
        if dates.empty:st.info("No valid dates.")
        else:st.line_chart(dates.dt.to_period("M").astype(str).value_counts().sort_index().rename("Reviews"))
    st.subheader("Most reviewed hotels")
    hotels=selected[selected.Hotel.ne("")].groupby("Hotel").agg(Reviews=("Source row","size"),Rated=("Rating 0–10","count"),Mean_rating=("Rating 0–10","mean")).sort_values("Reviews",ascending=False).head(15)
    if len(hotels):
        st.dataframe(hotels.round(2),width="stretch")
    else:st.info("No hotel names mapped.")
    st.caption("Hotel names are not globally unique property identifiers. Grouping by name can combine different properties.")
with tabs[1]:
    st.subheader("Dataset quality")
    q=pd.DataFrame({"Metric":quality(data).keys(),"Loaded":quality(data).values(),"Filtered":quality(selected).values()})
    st.dataframe(q,hide_index=True,width="stretch")
    st.caption("Repeated rows are heuristic matches, not proven duplicate reviews. Missing and invalid ratings remain unscored.")
with tabs[2]:
    st.subheader("English review sentiment")
    st.info("VADER is a lexicon-based English text model, not a validated measure of customer satisfaction. For thesis use, validate on manually labelled reviews. Mixed-language text may be unreliable.")
    english=st.checkbox("Confirm that the review text is suitable for English sentiment analysis",value=demo)
    count=int(selected["Text for analysis"].ne("").sum())
    limit_n=st.number_input("Maximum reviews to score (random sample, seed 42)",1,MAX_SENTIMENT,value=min(1000,max(1,count)),step=1)
    run=st.button("Run sentiment analysis",type="primary",disabled=not english or count==0)
    sent_sig=(filter_sig,int(limit_n),english)
    sentiment_saved=st.session_state.get("sentiment")
    if run or (demo and english and count and not sentiment_saved):
        with st.spinner("Scoring review text..."):
            try:
                scored=analyze_sentiment(selected,int(limit_n))
                sentiment_saved=(sent_sig,scored)
                st.session_state["sentiment"]=sentiment_saved
            except Exception:
                logging.exception("Sentiment error");st.error("Sentiment analysis failed.")
    sentiment_current=sentiment_saved is not None and sentiment_saved[0]==sent_sig and english
    sentiment=sentiment_saved[1] if sentiment_current else None
    if sentiment is None:st.caption("Run sentiment analysis after changing filters or sample size.")
    elif not sentiment.empty:
        counts=sentiment.Sentiment.value_counts().reindex(["Positive","Neutral","Negative"],fill_value=0)
        st.caption(f"Scored {len(sentiment):,} of {count:,} reviews with text. Positive ≥ 0.05; negative ≤ −0.05; otherwise neutral. Truncated texts: {int(sentiment['Sentiment truncated'].sum())}.")
        a,b=st.columns(2)
        with a:st.bar_chart(counts.rename("Reviews"))
        with b:
            st.dataframe(pd.DataFrame({"Count":counts,"Share (%)":(100*counts/len(sentiment)).round(2)}),width="stretch")
        st.subheader("Frequent English words")
        p,n=st.columns(2)
        with p:
            st.markdown("**Positive-labelled reviews**")
            kw=keywords(sentiment.loc[sentiment.Sentiment.eq("Positive"),"Text for analysis"])
            if len(kw):st.bar_chart(kw.set_index("Word"))
            else:st.caption("No words available.")
        with n:
            st.markdown("**Negative-labelled reviews**")
            kw=keywords(sentiment.loc[sentiment.Sentiment.eq("Negative"),"Text for analysis"])
            if len(kw):st.bar_chart(kw.set_index("Word"))
            else:st.caption("No words available.")
        st.caption("Word counts are descriptive, not topics or causal factors. Sentiment and ratings are separate measures.")
with tabs[3]:
    st.subheader("Review explorer")
    search=st.text_input("Search review text")
    view=selected if not search else selected[selected["Text for analysis"].str.contains(search,case=False,regex=False,na=False)]
    display_cols=["Source row","Hotel","City","Country","Review date","Rating 0–10","Positive review","Negative review","Review text","Text for analysis"]
    st.caption(f"{len(view):,} matches; preview limited to the first 500 rows. Search affects preview only.")
    st.dataframe(view[display_cols].head(500),hide_index=True,width="stretch",height=430)
with tabs[4]:
    st.subheader("Research exports")
    meta={
        "Data source":source,"Input filename":filename,"Input SHA-256":digest,"Loaded rows":len(data),"Input row cap":limit,
        "Input truncated":str(saved[2]),"Original rating scale":scale,"Day-first":str(dayfirst),"Column mapping":str(mapping),
        "Remove empty":str(drop_empty),"Remove repeats":str(dedup),"Hotel filter":hotel,"City filter":city,"Country filter":country,"Date filter":str(date_range),
        "Filtered rows":len(selected),"Sentiment method":"VADER 3.3.2 (English heuristic); thresholds ±0.05" if sentiment is not None else "Not run",
        "Scored rows":len(sentiment) if sentiment is not None else 0,"Sentiment sample seed":42,
        "Sentiment text cap":3000,"Sentiment sample cap":int(limit_n),"Scope":"Static imported data; no live scraping. Demo is synthetic." if demo else "Imported user-supplied data; rights and suitability must be verified.",
        "Privacy":"Direct reviewer identity fields are not mapped; free text may still contain personal information."
    }
    st.caption("Filtered dataset and scored sentiment subset are exported separately. CSV formula-like strings are prefixed with an apostrophe. Review text for personal information before sharing.")
    x,y=st.columns(2)
    export_sig=(filter_sig,sent_sig if sentiment is not None else None)
    excel_key=("xlsx",export_sig)
    csv_key=("csv",export_sig)
    if x.button("Prepare CSV files",width="stretch"):
        with st.spinner("Building CSV..."):
            st.session_state["csv"]=(csv_key,csv_bytes(selected),csv_bytes(sentiment) if sentiment is not None else None,csv_bytes(pd.DataFrame(meta.items(),columns=["Item","Value"])))
    cached=st.session_state.get("csv")
    if cached and cached[0]==csv_key:
        x.download_button("Download reviews CSV",cached[1],"hotel_reviews.csv","text/csv",width="stretch")
        if cached[2] is not None:x.download_button("Download sentiment CSV",cached[2],"hotel_sentiment.csv","text/csv",width="stretch")
        x.download_button("Download research notes CSV",cached[3],"research_notes.csv","text/csv",width="stretch")
    if len(selected)>MAX_EXCEL:
        y.info("Excel limit: 25,000 filtered rows. Use CSV for larger datasets.")
    elif y.button("Prepare Excel workbook",width="stretch",type="primary"):
        try:
            with st.spinner("Building workbook..."):
                st.session_state["excel"]=(excel_key,excel_bytes(selected,sentiment if sentiment is not None else pd.DataFrame(columns=["Source row","Sentiment","VADER compound"]),meta))
        except ValueError as e:st.error(str(e))
        except Exception:
            logging.exception("Export error");st.error("Excel export failed. Review data length or use CSV.")
    cached=st.session_state.get("excel")
    if cached and cached[0]==excel_key:
        y.download_button("Download Excel workbook",cached[1],"hotel_review_research.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",width="stretch")
st.divider()
st.caption("Research prototype V2 · No live scraping or external model API. Verify rights, data quality and model validity before publication.")
