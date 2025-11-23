
import sqlite3, os
db_path = os.path.join(os.path.dirname(__file__), 'tiffin.db')
if os.path.exists(db_path):
    print("Database already exists at", db_path)
    exit(0)
conn = sqlite3.connect(db_path)
c = conn.cursor()
c.executescript('''
CREATE TABLE mess (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    description TEXT,
    cuisine_tags TEXT,
    price_level INTEGER,
    avg_rating REAL,
    photo TEXT
);
CREATE TABLE menu (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mess_id INTEGER,
    item TEXT,
    price REAL
);
CREATE TABLE rating (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user TEXT,
    mess_id INTEGER,
    score INTEGER,
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user TEXT,
    mess_id INTEGER,
    item TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
''')
sample_messes = [
    ('Campus Tiffins','Home-style south Indian meals','south indian, vegetarian, homely',1,4.2,'/static/img/tiffin1.jpg'),
    ('North Delights','Hearty north Indian thalis','north indian, non-veg, spicy',2,4.0,'/static/img/tiffin2.jpg'),
    ('Healthy Bites','Light and healthy meals','salad, healthy, vegetarian',2,3.8,'/static/img/tiffin3.jpg'),
    ('Quick Lunch','Affordable quick tiffins','fast food, combo, budget',1,3.9,'/static/img/tiffin4.jpg'),
    ('Grand Mess','Traditional home-cooked','home-cooked, mixed, family',3,4.5,'/static/img/tiffin5.jpg')
]
for name,desc,tags,price,avg,photo in sample_messes:
    c.execute('INSERT INTO mess (name, description, cuisine_tags, price_level, avg_rating, photo) VALUES (?, ?, ?, ?, ?, ?)',
              (name,desc,tags,price,avg,photo))
sample_menu = [
    (1,'Sambar Rice',40),(1,'Curd Rice',35),
    (2,'Paneer Butter Masala',80),(2,'Roti (2 pcs)',20),
    (3,'Quinoa Salad',90),(3,'Grilled Veg',110),
    (4,'Veg Combo',50),(4,'Egg Roll',30),
    (5,'Meals Thali',120)
]
for mid,item,price in sample_menu:
    c.execute('INSERT INTO menu (mess_id, item, price) VALUES (?, ?, ?)', (mid,item,price))
# sample ratings
sample_ratings = [
    ('alice',1,5,'Delicious and homely'),('bob',2,4,'Spicy and filling'),
    ('alice',5,5,'Excellent quality'),('charlie',3,3,'Okay'),('bob',4,4,'Good for price')
]
for user,mid,score,comment in sample_ratings:
    c.execute('INSERT INTO rating (user, mess_id, score, comment) VALUES (?, ?, ?, ?)', (user,mid,score,comment))
conn.commit()
conn.close()
print("Database created at", db_path)
