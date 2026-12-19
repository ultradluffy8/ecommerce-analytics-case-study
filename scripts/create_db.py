import os
import sqlite3
import numpy as np
import pandas as pd


def generate_db(db_path="data/store.db", seed=42):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    if os.path.exists(db_path):
        os.remove(db_path)

    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2024-01-01")
    end = pd.Timestamp("2025-12-31")
    n_days = (end - start).days

    day_w = np.linspace(0.75, 1.35, n_days + 1)
    day_w /= day_w.sum()

    channels = ["Organic Search", "Paid Social", "Direct", "Email", "Display Ads"]
    devices = ["Mobile", "Desktop"]
    regions = ["North", "West", "South", "East"]

    n_users = 20000
    u_dates = start + pd.to_timedelta(rng.choice(n_days + 1, size=n_users, p=day_w), unit="D")
    users = pd.DataFrame({
        "user_id": np.arange(1, n_users + 1),
        "signup_date": u_dates.strftime("%Y-%m-%d"),
        "acquisition_channel": rng.choice(channels, size=n_users, p=[0.34, 0.28, 0.18, 0.12, 0.08]),
        "primary_device": rng.choice(devices, size=n_users, p=[0.64, 0.36]),
        "region": rng.choice(regions, size=n_users, p=[0.32, 0.29, 0.24, 0.15]),
    })

    n_sessions = 120000
    s_dates = start + pd.to_timedelta(rng.choice(n_days + 1, size=n_sessions, p=day_w), unit="D")
    s_channels = rng.choice(channels, size=n_sessions, p=[0.33, 0.30, 0.16, 0.11, 0.10])
    s_devices = rng.choice(devices, size=n_sessions, p=[0.65, 0.35])
    is_guest = rng.random(n_sessions) < 0.28
    s_users = np.where(is_guest, None, rng.integers(1, n_users + 1, size=n_sessions))

    view_rates = {"Organic Search": 0.68, "Paid Social": 0.56, "Direct": 0.64, "Email": 0.74, "Display Ads": 0.44}
    cart_rates = {"Organic Search": 0.24, "Paid Social": 0.19, "Direct": 0.22, "Email": 0.31, "Display Ads": 0.14}

    p_view = np.array([view_rates[c] for c in s_channels])
    p_cart = np.array([cart_rates[c] for c in s_channels])
    p_chk = np.where(s_devices == "Mobile", 0.41, 0.58)
    p_buy = np.where(s_devices == "Mobile", 0.64, 0.76)

    viewed = (rng.random(n_sessions) < p_view).astype(int)
    carted = ((viewed == 1) & (rng.random(n_sessions) < p_cart)).astype(int)
    checked_out = ((carted == 1) & (rng.random(n_sessions) < p_chk)).astype(int)
    purchased = ((checked_out == 1) & (rng.random(n_sessions) < p_buy)).astype(int)

    sessions = pd.DataFrame({
        "session_id": np.arange(1, n_sessions + 1),
        "user_id": s_users,
        "session_date": s_dates.strftime("%Y-%m-%d"),
        "traffic_source": s_channels,
        "device_type": s_devices,
        "viewed_product": viewed,
        "added_to_cart": carted,
        "started_checkout": checked_out,
        "purchased": purchased,
    })

    categories = ["Apparel", "Electronics", "Home & Kitchen", "Beauty", "Footwear"]
    cat_p = [0.30, 0.22, 0.20, 0.15, 0.13]
    cat_dist = {
        "Apparel": (58, 22),
        "Electronics": (145, 55),
        "Home & Kitchen": (76, 30),
        "Beauty": (42, 16),
        "Footwear": (88, 28),
    }

    rows = []
    oid = 1
    buyers = users.sample(frac=0.72, random_state=seed).reset_index(drop=True)

    for _, u in buyers.iterrows():
        uid = int(u["user_id"])
        cur = pd.Timestamp(u["signup_date"]) + pd.Timedelta(days=int(rng.integers(0, 18)))
        if cur > end:
            continue

        tier = rng.choice(["one_time", "occasional", "loyal"], p=[0.48, 0.36, 0.16])
        cap = {"one_time": 1, "occasional": 5, "loyal": 14}[tier]

        for _ in range(cap):
            if cur > end:
                break

            cat = rng.choice(categories, p=cat_p)
            mu, sigma = cat_dist[cat]
            amt = max(12.0, round(float(rng.normal(mu, sigma)), 2))
            if tier == "loyal":
                amt = round(amt * rng.uniform(1.08, 1.38), 2)

            disc = round(amt * rng.choice([0.0, 0.05, 0.10, 0.15], p=[0.62, 0.16, 0.14, 0.08]), 2)
            status = rng.choice(["Delivered", "Cancelled", "Returned"], p=[0.885, 0.065, 0.050])

            ship_d = int(rng.integers(1, 4))
            prom_d = int(rng.integers(4, 7))
            late = rng.random() < 0.19
            deliv_d = prom_d + int(rng.integers(2, 7)) if late else max(ship_d + 1, prom_d - int(rng.integers(0, 2)))

            rows.append({
                "order_id": oid,
                "user_id": uid,
                "order_date": cur.strftime("%Y-%m-%d"),
                "shipped_date": None if status == "Cancelled" else (cur + pd.Timedelta(days=ship_d)).strftime("%Y-%m-%d"),
                "promised_delivery_date": (cur + pd.Timedelta(days=prom_d)).strftime("%Y-%m-%d"),
                "delivered_date": None if status == "Cancelled" else (cur + pd.Timedelta(days=deliv_d)).strftime("%Y-%m-%d"),
                "status": status,
                "category": cat,
                "device_type": u["primary_device"],
                "gross_amount": amt,
                "discount_amount": disc,
                "net_amount": round(amt - disc, 2),
            })
            oid += 1

            base_p = {"one_time": 0.06, "occasional": 0.58, "loyal": 0.84}[tier]
            if status == "Delivered" and late:
                rep_p = base_p * 0.56
            elif status in ("Cancelled", "Returned"):
                rep_p = base_p * 0.48
            else:
                rep_p = base_p

            if rng.random() > rep_p:
                break

            cur = cur + pd.Timedelta(days=int(np.clip(rng.exponential(scale=42) + 12, 12, 160)))

    orders = pd.DataFrame(rows)

    deliv_idx = orders.index[orders["status"] == "Delivered"].to_numpy()
    bad_idx = rng.choice(deliv_idx, size=max(10, int(len(deliv_idx) * 0.0025)), replace=False)
    for i in bad_idx[: len(bad_idx) // 2]:
        orders.at[i, "shipped_date"] = (pd.Timestamp(orders.at[i, "order_date"]) - pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    for i in bad_idx[len(bad_idx) // 2 :]:
        orders.at[i, "delivered_date"] = (pd.Timestamp(orders.at[i, "shipped_date"]) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    zero_idx = rng.choice(orders.index.to_numpy(), size=max(5, int(len(orders) * 0.001)), replace=False)
    orders.loc[zero_idx, "net_amount"] = 0.0

    with sqlite3.connect(db_path) as conn:
        users.to_sql("users", conn, index=False, if_exists="replace")
        sessions.to_sql("sessions", conn, index=False, if_exists="replace")
        orders.to_sql("orders", conn, index=False, if_exists="replace")
        conn.execute("CREATE INDEX idx_orders_user ON orders(user_id)")
        conn.execute("CREATE INDEX idx_orders_date ON orders(order_date)")
        conn.execute("CREATE INDEX idx_sessions_date ON sessions(session_date)")
        conn.execute("CREATE INDEX idx_sessions_src ON sessions(traffic_source)")

    print(f"Wrote {db_path} ({len(users):,} users, {len(sessions):,} sessions, {len(orders):,} orders)")


if __name__ == "__main__":
    generate_db()
