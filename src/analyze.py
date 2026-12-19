import os
import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from statsmodels.stats.proportion import proportions_ztest, proportion_confint

DB_PATH = "data/store.db"
SQL_DIR = "sql"
FIG_DIR = "figures"


def load_query(conn, filename):
    with open(os.path.join(SQL_DIR, filename), "r", encoding="utf-8") as f:
        return pd.read_sql_query(f.read(), conn)


def run_ztest(label_a, succ_a, n_a, label_b, succ_b, n_b):
    z_stat, p_val = proportions_ztest([succ_a, succ_b], [n_a, n_b])
    lo, hi = proportion_confint([succ_a, succ_b], [n_a, n_b], alpha=0.05, method="normal")
    rate_a, rate_b = succ_a / n_a * 100, succ_b / n_b * 100
    print(f"{label_a}: {rate_a:.2f}% (95% CI {lo[0]*100:.2f}%-{hi[0]*100:.2f}%)")
    print(f"{label_b}: {rate_b:.2f}% (95% CI {lo[1]*100:.2f}%-{hi[1]*100:.2f}%)")
    print(f"diff = {rate_a - rate_b:.2f} pp | z = {z_stat:.2f} | p = {p_val:.2e}\n")
    return (rate_a, (lo[0]*100, hi[0]*100)), (rate_b, (lo[1]*100, hi[1]*100)), z_stat, p_val


def main():
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError("data/store.db missing. Run `python scripts/create_db.py` first.")

    os.makedirs(FIG_DIR, exist_ok=True)
    sns.set_theme(style="whitegrid")

    with sqlite3.connect(DB_PATH) as conn:
        status_df = load_query(conn, "audit_status.sql")
        anomalies_df = load_query(conn, "audit_anomalies.sql")
        guests_df = load_query(conn, "audit_guests.sql")
        funnel_ch = load_query(conn, "funnel_channel.sql")
        funnel_dev = load_query(conn, "funnel_device.sql")
        cohorts = load_query(conn, "cohorts.sql")
        rfm = load_query(conn, "rfm.sql")
        delivery = load_query(conn, "delivery_repeat.sql")
        aov = pd.read_sql_query(
            """SELECT ROUND(AVG(net_amount), 2) AS aov,
                      ROUND(SUM(net_amount), 2) AS net_rev,
                      COUNT(*) AS clean_orders
               FROM orders
               WHERE status = 'Delivered' AND net_amount > 0
                 AND shipped_date >= order_date AND delivered_date >= shipped_date""",
            conn,
        ).iloc[0]

    print("--- Data audit ---")
    print(status_df.to_string(index=False))
    print(anomalies_df.to_string(index=False))
    print(guests_df.to_string(index=False), "\n")

    print("--- Z-tests ---")
    desk = funnel_dev[funnel_dev["device_type"] == "Desktop"].iloc[0]
    mob = funnel_dev[funnel_dev["device_type"] == "Mobile"].iloc[0]
    print("Cart -> Checkout (Desktop vs Mobile)")
    run_ztest("Desktop", int(desk["checkouts"]), int(desk["cart_adds"]),
              "Mobile", int(mob["checkouts"]), int(mob["cart_adds"]))

    org = funnel_ch[funnel_ch["traffic_source"] == "Organic Search"].iloc[0]
    paid = funnel_ch[funnel_ch["traffic_source"] == "Paid Social"].iloc[0]
    print("Overall CVR (Organic Search vs Paid Social)")
    run_ztest("Organic Search", int(org["purchases"]), int(org["total_sessions"]),
              "Paid Social", int(paid["purchases"]), int(paid["total_sessions"]))

    ot = delivery[delivery["delivery_status"] == "On-Time"].iloc[0]
    lt = delivery[delivery["delivery_status"] == "Late"].iloc[0]
    print("90-Day Repeat Rate (On-Time vs Late)")
    (ot_r, ot_ci), (lt_r, lt_ci), _, _ = run_ztest(
        "On-Time", int(ot["repeat_within_90d"]), int(ot["eligible_orders"]),
        "Late", int(lt["repeat_within_90d"]), int(lt["eligible_orders"]),
    )

    ann_mob_carts = mob["cart_adds"] / 2.0
    gap = (desk["cart_to_checkout_pct"] - mob["cart_to_checkout_pct"]) / 100.0
    mob_orders_yr = ann_mob_carts * (gap * 0.5) * (mob["checkout_to_purchase_pct"] / 100.0)
    mob_rev_yr = mob_orders_yr * float(aov["aov"])

    ann_late = lt["eligible_orders"] * (12.0 / 21.0)
    rep_orders_yr = (ann_late * 0.5) * ((ot["repeat_rate_90d_pct"] - lt["repeat_rate_90d_pct"]) / 100.0)
    rep_rev_yr = rep_orders_yr * float(aov["aov"])

    print(f"Clean orders: {int(aov['clean_orders']):,} | Net rev: ${aov['net_rev']:,.2f} | AOV: ${aov['aov']:.2f}")
    print(f"Mobile fix (50% gap): ~{mob_orders_yr:.0f} orders/yr (~${mob_rev_yr:,.0f}/yr)")
    print(f"Late delivery fix (50% cut): ~{rep_orders_yr:.0f} orders/yr (~${rep_rev_yr:,.0f}/yr)")

    stages = ["View -> Cart", "Cart -> Checkout", "Checkout -> Purchase"]
    desk_vals = [desk["view_to_cart_pct"], desk["cart_to_checkout_pct"], desk["checkout_to_purchase_pct"]]
    mob_vals = [mob["view_to_cart_pct"], mob["cart_to_checkout_pct"], mob["checkout_to_purchase_pct"]]

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    x = np.arange(len(stages))
    w = 0.34
    b1 = ax.bar(x - w / 2, desk_vals, width=w, label="Desktop", color="#2c5282")
    b2 = ax.bar(x + w / 2, mob_vals, width=w, label="Mobile", color="#dd6b20")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{h:.1f}%", (bar.get_x() + bar.get_width() / 2, h),
                        ha="center", va="bottom", fontsize=9, xytext=(0, 3), textcoords="offset points")
    ax.set_xticks(x)
    ax.set_xticklabels(stages)
    ax.set_ylabel("Stage Conversion (%)")
    ax.set_ylim(0, 90)
    ax.set_title("Funnel Conversion by Device")
    ax.legend(frameon=False)
    sns.despine()
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "funnel_device.png"), dpi=150)
    plt.close()

    fc = funnel_ch.sort_values("overall_cvr_pct")
    fig, ax = plt.subplots(figsize=(7.5, 4.0))
    bars = ax.barh(fc["traffic_source"], fc["overall_cvr_pct"], color="#2b6cb0")
    for bar, (_, r) in zip(bars, fc.iterrows()):
        ax.text(bar.get_width() + 0.12, bar.get_y() + bar.get_height() / 2,
                f"{r['overall_cvr_pct']:.2f}% ({int(r['total_sessions']):,})", va="center", fontsize=9)
    ax.set_xlabel("Session-to-Purchase CVR (%)")
    ax.set_xlim(0, fc["overall_cvr_pct"].max() * 1.42)
    ax.set_title("Overall Conversion Rate by Channel")
    sns.despine()
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "funnel_channel.png"), dpi=150)
    plt.close()

    piv = cohorts.pivot(index="cohort_month", columns="month_idx", values="retention_pct")
    fig, ax = plt.subplots(figsize=(10, 5.2))
    sns.heatmap(piv.loc[:, 1:12], annot=True, fmt=".1f", cmap="Blues", linewidths=0.4,
                cbar_kws={"label": "Retention (%)"}, ax=ax)
    ax.set_title("2024 Monthly Cohort Retention (Months 1-12)")
    ax.set_xlabel("Months Since First Order")
    ax.set_ylabel("Cohort Month")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "cohort_heatmap.png"), dpi=150)
    plt.close()

    rfm["cust_share_pct"] = (rfm["customers"] / rfm["customers"].sum() * 100).round(1)
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    y = np.arange(len(rfm))
    h = 0.35
    ax.barh(y - h / 2, rfm["cust_share_pct"], height=h, label="% of Buyers", color="#a0aec0")
    ax.barh(y + h / 2, rfm["revenue_share_pct"], height=h, label="% of Net Revenue", color="#2c5282")
    for i, (_, r) in enumerate(rfm.iterrows()):
        ax.text(r["cust_share_pct"] + 0.6, i - h / 2, f"{r['cust_share_pct']:.1f}%", va="center", fontsize=8.5)
        ax.text(r["revenue_share_pct"] + 0.6, i + h / 2, f"{r['revenue_share_pct']:.1f}%", va="center", fontsize=8.5)
    ax.set_yticks(y)
    ax.set_yticklabels(rfm["segment"])
    ax.invert_yaxis()
    ax.set_xlabel("Share (%)")
    ax.set_xlim(0, max(rfm["cust_share_pct"].max(), rfm["revenue_share_pct"].max()) + 10)
    ax.set_title("Customer Segments: Buyer Share vs. Revenue Share")
    ax.legend(frameon=False, loc="lower right")
    sns.despine()
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "rfm_revenue.png"), dpi=150)
    plt.close()

    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    errs = [(ot_ci[1] - ot_ci[0]) / 2, (lt_ci[1] - lt_ci[0]) / 2]
    bars = ax.bar(["On-Time", "Late"], [ot_r, lt_r], yerr=errs, capsize=5, width=0.45, color=["#2f855a", "#c53030"])
    for bar, val in zip(bars, [ot_r, lt_r]):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1.3, f"{val:.2f}%", ha="center", fontsize=10)
    ax.set_ylabel("90-Day Repeat Purchase Rate (%)")
    ax.set_ylim(0, max(ot_r, lt_r) + 8)
    ax.set_title("90-Day Repeat Rate by Delivery Status (95% CI)")
    sns.despine()
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "delivery_repeat.png"), dpi=150)
    plt.close()


if __name__ == "__main__":
    main()
