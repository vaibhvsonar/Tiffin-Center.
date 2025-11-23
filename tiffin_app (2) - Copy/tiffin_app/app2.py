
from flask import Flask, render_template, request, redirect, url_for, jsonify, g
import sqlite3
import os
from recommender import recommend_messes_for_user

DATABASE = os.path.join(os.path.dirname(__file__), 'tiffin.db')

app = Flask(__name__)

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

@app.route('/')
def index():
    db = get_db()
    messes = db.execute('SELECT * FROM mess').fetchall()
    return render_template('index.html', messes=messes)

@app.route('/mess/<int:mess_id>')
def mess_detail(mess_id):
    db = get_db()
    mess = db.execute('SELECT * FROM mess WHERE id=?', (mess_id,)).fetchone()
    if not mess:
        return "Mess not found", 404
    menu = db.execute('SELECT * FROM menu WHERE mess_id=?', (mess_id,)).fetchall()
    ratings = db.execute('SELECT * FROM rating WHERE mess_id=? ORDER BY created_at DESC', (mess_id,)).fetchall()
    return render_template('mess.html', mess=mess, menu=menu, ratings=ratings)

@app.route('/order', methods=['POST'])
def order():
    user = request.form.get('user') or 'guest'
    mess_id = int(request.form.get('mess_id'))
    item = request.form.get('item')
    db = get_db()
    db.execute('INSERT INTO orders (user, mess_id, item) VALUES (?, ?, ?)', (user, mess_id, item))
    db.commit()
    return redirect(url_for('index'))

@app.route('/rate', methods=['POST'])
def rate():
    user = request.form.get('user') or 'guest'
    mess_id = int(request.form.get('mess_id'))
    score = int(request.form.get('score'))
    comment = request.form.get('comment') or ''
    db = get_db()
    db.execute('INSERT INTO rating (user, mess_id, score, comment) VALUES (?, ?, ?, ?)', (user, mess_id, score, comment))
    db.commit()
    return redirect(url_for('mess_detail', mess_id=mess_id))

@app.route('/recommend/<user>')
def recommend(user):
    db = get_db()
    # Build simple in-memory data for recommender
    messes = db.execute('SELECT * FROM mess').fetchall()
    # ratings = db.execute('SELECT * FROM rating').fetchall()
    # recs = recommend_messes_for_user(user, messes)
    # recs is list of mess ids in order
    #rec_messes = [dict(db.execute('SELECT * FROM mess WHERE id=?', (mid,)).fetchone()) for mid in recs]
    return render_template('recommend.html', messes=messes, user=user)

@app.route('/api/messes')
def api_messes():
    db = get_db()
    messes = db.execute('SELECT * FROM mess').fetchall()
    return jsonify([dict(m) for m in messes])

@app.route('/add_mess', methods=['POST'])
def add_mess():
    data = request.json

    name = data['name']
    description = data['description']
    cuisine = data['cuisine']
    price = data['price']
    section = data['section']    # veg / nonveg / mixed
    photo = data['photo']        # Base64 image or placeholder

    # Convert section → cuisine_tags or category
    if section == "vegSection":
        cuisine_tags = "vegetarian"
    elif section == "nonvegSection":
        cuisine_tags = "non-vegetarian"
    else:
        cuisine_tags = "mixed"

    conn = get_db()
    conn.execute(
        "INSERT INTO mess (name, description, cuisine_tags, price_level, avg_rating, photo) VALUES (?, ?, ?, ?, ?, ?)",
        (name, description, cuisine_tags, price, 5.0, photo)
    )
    conn.commit()
    conn.close()

    return {"status": "ok"}


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
