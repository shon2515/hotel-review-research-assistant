"""Deterministic, entirely fictional demo in Kaggle-style columns."""
import random
import pandas as pd

def sample_reviews():
    rng=random.Random(42)
    examples=[
        ("The staff were wonderful and very helpful. Excellent breakfast.","No Negative",9.4),
        ("Great location and comfortable beds.","The Wi-Fi was slow and unreliable.",7.8),
        ("No Positive","The bathroom was dirty and the staff were rude.",3.2),
        ("Beautiful room, excellent service and delicious food.","No Negative",9.8),
        ("The room was clean.","The room was noisy at night and the price was too high.",6.2),
        ("The hotel is near the station.","Check-in took a long time.",7.0),
        ("No Positive","Terrible service and uncomfortable bed.",2.5),
        ("Friendly staff and a very peaceful stay.","No Negative",9.0),
        ("Breakfast was good and facilities were excellent.","The shower was small.",8.5),
        ("There was a desk and a window.","No Negative",6.5),
    ]
    hotels=[("Harbor View (fictional)","Busan","South Korea"),("River Park (fictional)","Seoul","South Korea"),("City Garden (fictional)","London","United Kingdom"),("Central Court (fictional)","Paris","France")]
    rows=[]
    for i in range(240):
        hotel,city,country=rng.choice(hotels)
        p,n,score=rng.choice(examples)
        rows.append({"Hotel_Name":hotel,"City":city,"Country":country,"Review_Date":(pd.Timestamp("2025-01-01")+pd.Timedelta(days=rng.randrange(360))).strftime("%Y-%m-%d"),
                     "Reviewer_Score":score,"Positive_Review":p,"Negative_Review":n,"Traveler_Type":rng.choice(["Family","Couple","Solo","Business"])})
    rows.append(rows[3].copy())
    rows.append({"Hotel_Name":hotels[0][0],"City":"Busan","Country":"South Korea","Review_Date":"","Reviewer_Score":"","Positive_Review":"No Positive","Negative_Review":"No Negative","Traveler_Type":"Solo"})
    return pd.DataFrame(rows)
