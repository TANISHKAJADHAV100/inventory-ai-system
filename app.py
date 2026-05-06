from flask import Flask, request, jsonify, render_template, session, redirect
import pandas as pd
import numpy as np
import joblib
import sqlite3

app = Flask(__name__)
app.secret_key = "inventory_ai_final_system"

# ---------------- LOAD MODEL ----------------
model = joblib.load("model.pkl")


# ---------------- LOGIN ----------------
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        session["user"] = "admin"
        return redirect("/dashboard")
    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")
    return render_template("index.html")


# =========================================================
# 🚀 FEATURE ENGINE
# =========================================================
def build_features(item):

    item_id = int(item.split("_")[1])
    np.random.seed(item_id * 17)

    return {
        "item_id": item_id,
        "price": 10 + item_id * 0.65,
        "promo": np.random.randint(0, 3),
        "weekday": item_id % 7,
        "month": 1,
        "demand_factor": np.random.uniform(0.6, 1.6) * item_id
    }


# =========================================================
# 🚀 CORE ML FUNCTION
# =========================================================
def get_prediction(item):

    features = build_features(item)

    df = pd.DataFrame([features])
    df = pd.get_dummies(df)

    if hasattr(model, "feature_names_in_"):
        df = df.reindex(columns=model.feature_names_in_, fill_value=0)

    pred = abs(float(model.predict(df)[0]))

    # ---------------- DB STOCK ----------------
    conn = sqlite3.connect("inventory.db")
    c = conn.cursor()

    c.execute("SELECT initial_stock FROM products WHERE item=?", (item,))
    result = c.fetchone()

    conn.close()

    stock = float(result[0]) if result else 100

    # ---------------- REMAINING ----------------
    remaining = max(0, stock - pred)

    # ---------------- STATUS ----------------
    ratio = remaining / stock

    if ratio < 0.25:
        status = "UNDERSTOCK"
    elif ratio > 0.70:
        status = "OVERSTOCK"
    else:
        status = "NORMAL"

    # ---------------- RISK ----------------
    if pred < 25 or pred > 85:
        risk = "HIGH RISK"
    elif pred < 40 or pred > 70:
        risk = "MEDIUM RISK"
    else:
        risk = "LOW RISK"

    # ---------------- RECOMMENDATION ----------------
    if status == "UNDERSTOCK":
        rec = "Increase stock soon"
    elif status == "OVERSTOCK":
        rec = "Reduce inventory immediately"
    else:
        rec = "Maintain stock level"

    return {
        "item": item,
        "prediction": round(pred, 2),
        "status": status,
        "risk": risk,
        "remaining": round(remaining, 2),
        "recommendation": rec
    }


# =========================================================
# 🚀 DASHBOARD DATA (FIXED INDENTATION HERE)
# =========================================================
@app.route("/high_demand")
def high_demand():

    conn = sqlite3.connect("inventory.db")
    c = conn.cursor()

    c.execute("SELECT item FROM products")
    items = c.fetchall()

    understock = []
    normal = []
    overstock = []

    for i in items:

        data = get_prediction(i[0])

        if data["status"] == "UNDERSTOCK":
            understock.append(data)

        elif data["status"] == "OVERSTOCK":
            overstock.append(data)

        else:
            normal.append(data)

    conn.close()

    return jsonify({
        "understock": understock,
        "normal": normal,
        "overstock": overstock
    })


# =========================================================
# 🚀 SEARCH PRODUCT
# =========================================================
@app.route("/search")
def search():

    item = request.args.get("item")

    if not item.startswith("item_"):
        item = f"item_{item}"

    try:
        item_id = int(item.split("_")[1])
        if item_id < 1 or item_id > 60:
            return jsonify([])
    except:
        return jsonify([])

    data = get_prediction(item)

    return jsonify([[
        data["item"],
        data["prediction"],
        data["status"],
        data["risk"],
        data["remaining"],
        data["recommendation"]
    ]])


# =========================================================
# 🚀 RUN APP
# =========================================================
if __name__ == "__main__":
    app.run(debug=True)