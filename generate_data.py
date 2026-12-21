"""Generate a realistic, simulated Indian e-commerce orders dataset.

The dataset is synthetic and created for portfolio / learning purposes.
A fixed random seed makes the project fully reproducible.
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
N = 12_000

categories = {
    # category: (probability, mean unit price in INR, base margin, return rate)
    "Electronics": (0.22, 14500, 0.12, 0.06),
    "Fashion": (0.28, 1800, 0.32, 0.18),
    "Home & Kitchen": (0.18, 3200, 0.26, 0.09),
    "Beauty": (0.14, 950, 0.38, 0.05),
    "Sports": (0.10, 2600, 0.28, 0.11),
    "Books": (0.08, 550, 0.22, 0.03),
}
cities = ["Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Chennai",
          "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow"]
city_p = [0.16, 0.15, 0.14, 0.11, 0.09, 0.09, 0.08, 0.07, 0.06, 0.05]
channels = ["App", "Website", "Marketplace"]
channel_p = [0.52, 0.31, 0.17]

# Dates across 2023-2025, with extra weight in the Oct-Dec festive season.
dates = pd.date_range("2023-01-01", "2025-12-31", freq="D")
weights = np.where(dates.month.isin([10, 11]), 2.1,
                   np.where(dates.month == 12, 1.6, 1.0))
weights = weights * np.linspace(0.75, 1.35, len(dates))  # growth over time
weights = weights / weights.sum()
order_dates = rng.choice(dates, size=N, p=weights)

cat_names = list(categories)
cat_p = [categories[c][0] for c in cat_names]
chosen_cat = rng.choice(cat_names, size=N, p=cat_p)

customer_ids = rng.integers(1000, 5200, size=N)  # repeats -> repeat customers
quantity = rng.choice([1, 2, 3, 4], size=N, p=[0.68, 0.20, 0.08, 0.04])
discount_pct = rng.choice([0, 5, 10, 15, 20, 25, 30, 40, 50], size=N,
                          p=[0.18, 0.14, 0.20, 0.16, 0.13, 0.08, 0.06, 0.03, 0.02])

rows = []
for i in range(N):
    cat = chosen_cat[i]
    _, mean_price, base_margin, return_rate = categories[cat]
    unit_price = max(99, rng.lognormal(mean=np.log(mean_price), sigma=0.45))
    gross = unit_price * quantity[i]
    revenue = gross * (1 - discount_pct[i] / 100)
    # Heavy discounting eats into margin.
    margin = base_margin - max(0, discount_pct[i] - 20) * 0.012 + rng.normal(0, 0.03)
    profit = revenue * margin
    delivery_days = int(np.clip(rng.normal(4, 1.8), 1, 12))
    # Slow delivery and deep discounts slightly raise return probability.
    p_return = return_rate + (0.05 if delivery_days >= 7 else 0)
    returned = rng.random() < p_return
    if returned:
        revenue, profit = 0.0, -0.08 * gross  # refund + reverse-logistics cost

    year = pd.Timestamp(order_dates[i]).year
    # UPI share grows year on year.
    upi_p = {2023: 0.34, 2024: 0.46, 2025: 0.57}[year]
    payment = rng.choice(["UPI", "Credit Card", "Debit Card", "COD", "Net Banking"],
                         p=[upi_p, 0.20, 0.10, max(0.03, 0.22 - (year - 2023) * 0.07),
                            1 - upi_p - 0.20 - 0.10 - max(0.03, 0.22 - (year - 2023) * 0.07)])
    rows.append({
        "order_id": f"ORD{100000 + i}",
        "order_date": pd.Timestamp(order_dates[i]).date(),
        "customer_id": f"CUST{customer_ids[i]}",
        "city": rng.choice(cities, p=city_p),
        "category": cat,
        "channel": rng.choice(channels, p=channel_p),
        "payment_method": payment,
        "quantity": int(quantity[i]),
        "unit_price_inr": round(unit_price, 2),
        "discount_pct": int(discount_pct[i]),
        "revenue_inr": round(revenue, 2),
        "profit_inr": round(profit, 2),
        "delivery_days": delivery_days,
        "returned": bool(returned),
    })

df = pd.DataFrame(rows).sort_values("order_date").reset_index(drop=True)
# Introduce a small amount of realistic messiness for the cleaning step.
df.loc[rng.choice(df.index, 60, replace=False), "city"] = np.nan
df.to_csv("data/ecommerce_orders.csv", index=False)
print(f"Wrote {len(df):,} orders to data/ecommerce_orders.csv")
print(df.head())
