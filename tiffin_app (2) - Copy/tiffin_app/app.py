from flask import Flask, render_template, request, redirect, url_for, jsonify, g, session, flash, send_file
import sqlite3
import os
import base64
from datetime import datetime
from features_routes import register_feature_routes
from auth_routes import register_auth_routes
from new_features_routes import register_new_features_routes

# ---------------- CONFIG ----------------

DATABASE = os.path.join(os.path.dirname(__file__), 'tiffin.db')
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "static/uploads")

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'tiffin-finder-secret-key-change-in-production')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Template filter for image URLs
@app.template_filter('img_url')
def img_url_filter(path):
    """Convert database image path to Flask static URL"""
    if not path:
        return url_for('static', filename='img/placeholder.png')
    if path.startswith('/static/'):
        return url_for('static', filename=path.replace('/static/', ''))
    return path


# ---------------- DATABASE ----------------

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


# ---------------- ROUTES ----------------

@app.route('/')
def index():
    db = get_db()
    messes = db.execute("SELECT * FROM mess").fetchall()
    return render_template('index.html', messes=messes)


@app.route('/mess/<int:mess_id>')
def mess_detail(mess_id):
    db = get_db()
    mess = db.execute("SELECT * FROM mess WHERE id=?", (mess_id,)).fetchone()
    if not mess:
        return "Mess not found", 404

    menu = db.execute("SELECT * FROM menu WHERE mess_id=?", (mess_id,)).fetchall()
    ratings = db.execute("SELECT * FROM rating WHERE mess_id=? ORDER BY created_at DESC", (mess_id,)).fetchall()

    return render_template('mess.html', mess=mess, menu=menu, ratings=ratings)


@app.route('/order', methods=['POST'])
def order():
    user = request.form.get("user", "guest")
    mess_id = request.form.get("mess_id")
    item = request.form.get("item")

    db = get_db()
    db.execute("INSERT INTO orders (user, mess_id, item) VALUES (?, ?, ?)",
               (user, mess_id, item))
    db.commit()

    return redirect(url_for('index'))


@app.route('/rate', methods=['POST'])
def rate():
    user = request.form.get("user", "guest")
    mess_id = request.form.get("mess_id")
    score = int(request.form.get("score"))
    comment = request.form.get("comment", "")

    db = get_db()
    db.execute("INSERT INTO rating (user, mess_id, score, comment) VALUES (?, ?, ?, ?)",
               (user, mess_id, score, comment))
    db.commit()

    return redirect(url_for("mess_detail", mess_id=mess_id))


@app.route('/recommend/<user>')
def recommend(user):
    db = get_db()
    messes = db.execute("SELECT * FROM mess").fetchall()
    orders = db.execute("SELECT * FROM orders_enhanced WHERE user = ? ORDER BY created_at DESC", (user,)).fetchall()
    ratings = db.execute("SELECT * FROM rating WHERE user = ?", (user,)).fetchall()

    def tokenize(s):
        if not s:
            return []
        tokens = []
        for t in s.replace('/', ' ').replace('&', ' ').split(','):
            tokens += t.strip().lower().split()
        return [tok for tok in tokens if tok]

    cuisine_pref = {}
    price_values = []

    for o in orders:
        m = db.execute("SELECT * FROM mess WHERE id = ?", (o['mess_id'],)).fetchone()
        if m:
            for t in tokenize(m['cuisine_tags'] or ''):
                cuisine_pref[t] = cuisine_pref.get(t, 0) + 1
            if m['price_level'] is not None:
                price_values.append(float(m['price_level']))

    for r in ratings:
        m = db.execute("SELECT * FROM mess WHERE id = ?", (r['mess_id'],)).fetchone()
        weight = max(1, int(r['score']))
        if m:
            for t in tokenize(m['cuisine_tags'] or ''):
                cuisine_pref[t] = cuisine_pref.get(t, 0) + weight
            if m['price_level'] is not None:
                price_values += [float(m['price_level'])] * weight

    avg_price = sum(price_values) / len(price_values) if price_values else None

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        import numpy as np
        corpus = [' '.join(tokenize(m['cuisine_tags'] or '')) for m in messes]
        vec = TfidfVectorizer()
        X = vec.fit_transform(corpus)
        user_text = ' '.join([(' '.join([t]*w)).strip() for t, w in cuisine_pref.items()]) if cuisine_pref else ''
        ml_scores = None
        if user_text:
            user_vec = vec.transform([user_text])
            ml_scores = cosine_similarity(X, user_vec).ravel()
        else:
            ml_scores = np.zeros(len(messes))
    except Exception:
        ml_scores = None

    pop_counts = {}
    for row in db.execute("SELECT mess_id, COUNT(*) as cnt FROM orders_enhanced GROUP BY mess_id").fetchall():
        pop_counts[row['mess_id']] = row['cnt']
    max_pop = max(pop_counts.values()) if pop_counts else 1

    final_scores = []
    for idx, m in enumerate(messes):
        price_score = 0
        if avg_price is not None and m['price_level'] is not None:
            diff = abs(float(m['price_level']) - avg_price)
            price_score = max(0.0, 1.0 - (diff / (avg_price + 1)))
        rating_score = (float(m['avg_rating']) / 5.0) if m['avg_rating'] else 0
        popularity = pop_counts.get(m['id'], 0) / max_pop
        tag_score = 0
        if ml_scores is None:
            tags = set(tokenize(m['cuisine_tags'] or ''))
            total_pref = sum(cuisine_pref.values()) or 1
            tag_score = sum(cuisine_pref.get(t, 0) for t in tags) / total_pref
        else:
            tag_score = float(ml_scores[idx])
        score = 0.6 * tag_score + 0.15 * price_score + 0.15 * rating_score + 0.10 * popularity
        final_scores.append((score, m))

    ranked = [m for _, m in sorted(final_scores, key=lambda x: x[0], reverse=True)]

    veg = [m for m in ranked if "vegetarian" in (m["cuisine_tags"] or "").lower() and "non-veg" not in (m["cuisine_tags"] or "").lower() and "non-vegetarian" not in (m["cuisine_tags"] or "").lower()]
    nonveg = [m for m in ranked if "non-veg" in (m["cuisine_tags"] or "").lower() or "non-vegetarian" in (m["cuisine_tags"] or "").lower()]
    mixed = [m for m in ranked if m not in veg and m not in nonveg]

    return render_template("recommend.html",
                           veg_messes=veg,
                           nonveg_messes=nonveg,
                           mixed_messes=mixed,
                           recommended_messes=ranked,
                           user=user)

@app.route('/recommend/<user>/chart')
def recommend_chart(user):
    db = get_db()
    orders = db.execute("SELECT * FROM orders_enhanced WHERE user = ?", (user,)).fetchall()
    ratings = db.execute("SELECT * FROM rating WHERE user = ?", (user,)).fetchall()
    def tokenize(s):
        if not s:
            return []
        tokens = []
        for t in s.replace('/', ' ').replace('&', ' ').split(','):
            tokens += t.strip().lower().split()
        return [tok for tok in tokens if tok]
    pref = {}
    for o in orders:
        m = db.execute("SELECT * FROM mess WHERE id = ?", (o['mess_id'],)).fetchone()
        if m:
            for t in tokenize(m['cuisine_tags'] or ''):
                pref[t] = pref.get(t, 0) + 1
    for r in ratings:
        m = db.execute("SELECT * FROM mess WHERE id = ?", (r['mess_id'],)).fetchone()
        w = max(1, int(r['score']))
        if m:
            for t in tokenize(m['cuisine_tags'] or ''):
                pref[t] = pref.get(t, 0) + w
    try:
        import matplotlib.pyplot as plt
        from io import BytesIO
        top = sorted(pref.items(), key=lambda x: x[1], reverse=True)[:6]
        labels = [t for t, _ in top] or ['no-data']
        values = [v for _, v in top] or [0]
        fig, ax = plt.subplots(figsize=(6,3))
        ax.bar(labels, values, color='#ff5f6d')
        ax.set_ylabel('weight')
        ax.set_title('Your cuisine interests')
        fig.tight_layout()
        buf = BytesIO()
        fig.savefig(buf, format='png')
        buf.seek(0)
        plt.close(fig)
        return send_file(buf, mimetype='image/png')
    except Exception:
        return redirect(url_for('static', filename='img/placeholder.png'))


@app.route('/api/messes')
def api_messes():
    db = get_db()
    messes = db.execute("SELECT * FROM mess").fetchall()
    return jsonify([dict(m) for m in messes])


# ---------------- ADD MESS API ----------------

@app.route('/add_mess', methods=['POST'])
def add_mess():
    data = request.json

    name = data["name"]
    description = data["description"]
    cuisine = data["cuisine"]
    price = data["price"]
    section = data["section"]
    photo_data = data["photo"]

    # Section → cuisine tags
    if section == "vegSection":
        cuisine_tags = "vegetarian"
    elif section == "nonvegSection":
        cuisine_tags = "non-vegetarian"
    else:
        cuisine_tags = "mixed"

    # ----- Save base64 image -----
    if photo_data.startswith("data:image"):
        img_bytes = base64.b64decode(photo_data.split(",")[1])
        filename = name.replace(" ", "_") + ".jpg"
        filepath = os.path.join(UPLOAD_FOLDER, filename)

        with open(filepath, "wb") as f:
            f.write(img_bytes)

        photo_path = "/static/uploads/" + filename
    else:
        photo_path = "/static/img/placeholder.png"

    # Insert into DB
    db = get_db()
    db.execute("""
        INSERT INTO mess (name, description, cuisine_tags, price_level, avg_rating, photo)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (name, description, cuisine_tags, price, 5.0, photo_path))

    db.commit()

    return jsonify({"status": "ok"})


# ---------------- SUBSCRIPTION FORM ----------------

@app.route('/subscription/<int:mess_id>')
def show_subscription_form(mess_id):
    db = get_db()
    mess = db.execute("SELECT * FROM mess WHERE id=?", (mess_id,)).fetchone()
    if not mess:
        return "Mess not found", 404
    
    today = datetime.now().strftime('%Y-%m-%d')
    return render_template('subscription_form.html', mess=mess, today=today)


# ---------------- REGISTER FEATURE ROUTES ----------------

register_feature_routes(app, get_db)

# ---------------- REGISTER AUTH ROUTES ----------------

register_auth_routes(app, get_db)

# ---------------- REGISTER NEW FEATURES ROUTES ----------------

register_new_features_routes(app, get_db)


# ---------------- MAIN ----------------

if __name__ == '__main__':
    app.run(debug=True, host="0.0.0.0", port=5000)
