"""E-commerce sales analysis: cleaning, KPIs, segmentation, charts, Excel export.

Run from the project folder:
    python generate_data.py   # creates data/ecommerce_orders.csv
    python analysis.py        # creates outputs/ charts + Excel workbook
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams.update({"figure.figsize": (9, 4.8), "axes.spines.top": False,
                     "axes.spines.right": False, "font.size": 10})
BLUE, TEAL, ORANGE = "#2563eb", "#0d9488", "#f59e0b"

# ---------- Load & clean ----------
df = pd.read_csv("data/ecommerce_orders.csv", parse_dates=["order_date"])
print(f"Raw shape: {df.shape}")
print("Missing values:\n", df.isna().sum()[df.isna().sum() > 0])

df = df.drop_duplicates(subset="order_id")
df["city"] = df["city"].fillna("Unknown")
df["returned"] = df["returned"].astype(bool)
df["year"] = df["order_date"].dt.year
df["month"] = df["order_date"].dt.to_period("M").dt.to_timestamp()
df["profit_margin_pct"] = (df["profit_inr"] / df["revenue_inr"].replace(0, pd.NA) * 100)

completed = df[~df["returned"]]

# ---------- Headline KPIs ----------
kpis = pd.DataFrame([{
    "total_orders": len(df),
    "completed_orders": len(completed),
    "unique_customers": df["customer_id"].nunique(),
    "total_revenue_inr": round(completed["revenue_inr"].sum()),
    "total_profit_inr": round(df["profit_inr"].sum()),
    "avg_order_value_inr": round(completed["revenue_inr"].mean()),
    "return_rate_pct": round(df["returned"].mean() * 100, 2),
    "avg_delivery_days": round(df["delivery_days"].mean(), 2),
}])
print("\nKPIs\n", kpis.T)

# ---------- Breakdowns ----------
by_category = (df.groupby("category")
               .agg(orders=("order_id", "count"), revenue_inr=("revenue_inr", "sum"),
                    profit_inr=("profit_inr", "sum"), return_rate_pct=("returned", "mean"))
               .assign(return_rate_pct=lambda x: (x["return_rate_pct"] * 100).round(1),
                       profit_margin_pct=lambda x: (x["profit_inr"] / x["revenue_inr"] * 100).round(1))
               .sort_values("revenue_inr", ascending=False).round(0))

monthly = (completed.groupby("month")
           .agg(revenue_inr=("revenue_inr", "sum"), orders=("order_id", "count"))
           .reset_index())
monthly["revenue_3m_avg"] = monthly["revenue_inr"].rolling(3).mean()

by_city = (completed.groupby("city")["revenue_inr"].sum()
           .sort_values(ascending=False).head(10))

discount = (df.assign(discount_band=pd.cut(
                df["discount_pct"], [-1, 0, 10, 20, 30, 100],
                labels=["0%", "1-10%", "11-20%", "21-30%", "30%+"]))
            .groupby("discount_band", observed=True)
            .agg(orders=("order_id", "count"), revenue_inr=("revenue_inr", "sum"),
                 profit_inr=("profit_inr", "sum"))
            .assign(profit_margin_pct=lambda x: (x["profit_inr"] / x["revenue_inr"] * 100).round(1)))

payment_by_year = (pd.crosstab(df["year"], df["payment_method"], normalize="index") * 100).round(1)

# RFM-style customer segmentation
snapshot = df["order_date"].max() + pd.Timedelta(days=1)
rfm = (completed.groupby("customer_id")
       .agg(recency_days=("order_date", lambda s: (snapshot - s.max()).days),
            frequency=("order_id", "count"), monetary_inr=("revenue_inr", "sum"))
       .reset_index())
rfm["segment"] = pd.cut(rfm["frequency"], [0, 1, 2, 4, 100],
                        labels=["One-time", "Repeat (2)", "Loyal (3-4)", "Champion (5+)"])
segments = (rfm.groupby("segment", observed=True)
            .agg(customers=("customer_id", "count"), revenue_inr=("monetary_inr", "sum"),
                 avg_customer_value_inr=("monetary_inr", "mean")).round(0))

print("\nBy category\n", by_category)
print("\nDiscount bands\n", discount)
print("\nCustomer segments\n", segments)

# ---------- Charts ----------
fig, ax = plt.subplots()
ax.plot(monthly["month"], monthly["revenue_inr"] / 1e5, color=BLUE, alpha=0.45, label="Monthly revenue")
ax.plot(monthly["month"], monthly["revenue_3m_avg"] / 1e5, color=BLUE, lw=2.5, label="3-month average")
ax.set(title="Monthly revenue (₹ lakh) — festive-season peaks are visible",
       ylabel="Revenue (₹ lakh)"); ax.legend(); fig.tight_layout()
fig.savefig("outputs/charts/01_monthly_revenue.png", dpi=180); plt.close(fig)

fig, ax = plt.subplots()
by_category["revenue_inr"].div(1e7).plot.bar(ax=ax, color=TEAL)
ax.set(title="Revenue by category (₹ crore)", ylabel="Revenue (₹ crore)", xlabel="")
plt.setp(ax.get_xticklabels(), rotation=20, ha="right"); fig.tight_layout()
fig.savefig("outputs/charts/02_revenue_by_category.png", dpi=180); plt.close(fig)

fig, ax = plt.subplots()
discount["profit_margin_pct"].plot.bar(ax=ax, color=ORANGE)
ax.axhline(0, color="grey", lw=0.8)
ax.set(title="Profit margin falls sharply at discounts above 20%",
       ylabel="Profit margin (%)", xlabel="Discount band"); fig.tight_layout()
fig.savefig("outputs/charts/03_discount_vs_margin.png", dpi=180); plt.close(fig)

fig, ax = plt.subplots()
by_category.sort_values("return_rate_pct")["return_rate_pct"].plot.barh(ax=ax, color=BLUE)
ax.set(title="Return rate by category (%)", xlabel="Returned orders (%)", ylabel="")
fig.tight_layout(); fig.savefig("outputs/charts/04_return_rate.png", dpi=180); plt.close(fig)

# ---------- Excel workbook (the 'Excel skills' artefact) ----------
with pd.ExcelWriter("outputs/ecommerce_summary.xlsx", engine="openpyxl") as xl:
    kpis.to_excel(xl, sheet_name="KPIs", index=False)
    by_category.to_excel(xl, sheet_name="By Category")
    monthly.to_excel(xl, sheet_name="Monthly Trend", index=False)
    by_city.to_excel(xl, sheet_name="Top Cities")
    discount.to_excel(xl, sheet_name="Discount Analysis")
    payment_by_year.to_excel(xl, sheet_name="Payment Mix %")
    segments.to_excel(xl, sheet_name="Customer Segments")

kpis.to_csv("outputs/kpi_summary.csv", index=False)
print("\nSaved charts to outputs/charts/ and workbook to outputs/ecommerce_summary.xlsx")
