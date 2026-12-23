# Smart Hotel Review Research Assistant

Prepare hotel review datasets for research and explore ratings, review sentiment and keywords.

## V1 + V2

- Import CSV or XLSX files; automatic Booking/Kaggle-style column mapping with manual adjustment.
- Standardize 5-point or 10-point ratings, preserve original values, parse review dates and report data-quality issues.
- Optional removal of missing-text reviews and repeated records, with filters by hotel, location and date.
- Interactive rating dashboard, monthly review counts, hotel summaries and searchable review preview.
- English VADER sentiment analysis, deterministic random sampling and descriptive keyword frequencies.
- Export filtered reviews, scored subset and research provenance to CSV or Excel.

## Run locally

```bash
python -m pip install -r requirements.txt
python -m unittest discover -v
python -m streamlit run app.py
```

## Dataset

The app starts with 242 entirely **fictional** demo records. To use an actual dataset, obtain a copy you are authorized to analyze, such as the historical
[515K Hotel Reviews Data in Europe](https://www.kaggle.com/datasets/jiashenliu/515k-hotel-reviews-data-in-europe).
Check the dataset provenance, licence, permitted research use, and your institution's ethics requirements.
No Booking.com, Agoda, Tripadvisor or other live website scraping or login is implemented. An authorized API adapter can be added later, subject to the provider's terms and research permission.

For a large local file, increase the Streamlit upload limit, then select the desired maximum input rows:

```bash
python -m streamlit run app.py --server.maxUploadSize 300
```

The app reads only the mapped columns, up to the selected first-N rows (default 100,000, maximum 550,000). Partial loads are not random samples.
Full-size exports can be memory intensive; use CSV for larger data. Excel is limited to 25,000 filtered rows. A public deployment should retain the smaller default upload limit.

## Research notes

VADER 3.3.2 scores English review text using compound thresholds of +0.05 and −0.05. Standalone review text takes precedence; otherwise positive and negative fields are joined, with exact "No Positive"/"No Negative" placeholders removed. At most 20,000 nonempty reviews are scored per run, sampled uniformly from the filtered input with seed 42 when needed. Texts longer than 3,000 characters are truncated only for scoring and flagged; original text remains in exports. VADER labels are heuristic and require validation before use as research variables. Keyword frequencies are not topic modelling.

Repeated rows are candidate duplicates, not confirmed identical review IDs. Removal is optional. Rating scales are chosen per dataset; mixed scales should be separated first. Direct reviewer identity fields are excluded by the default mapping, but review text may contain personal information. Never publish personal or restricted data, nor upload it to a public demo. This prototype is not a statistical inference or causal analysis system.

## Stack

Python · Streamlit · Pandas · VADER Sentiment · XlsxWriter · OpenPyXL
