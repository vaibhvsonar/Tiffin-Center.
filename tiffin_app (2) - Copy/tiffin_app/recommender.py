
import math
from collections import defaultdict

def parse_tags(tagstr):
    return set([t.strip().lower() for t in tagstr.split(',') if t.strip()])

def recommend_messes_for_user(user, messes_rows, ratings_rows, top_n=5):
    # messes_rows: iterable of rows with id, name, cuisine_tags, price_level, avg_rating
    # ratings_rows: iterable of rows with user, mess_id, score
    # Simple approach:
    # 1) Find cuisines the user has rated highly in past
    # 2) Score messes by overlap with liked cuisines and by current avg_rating
    user_likes = defaultdict(list)
    for r in ratings_rows:
        if r['user'] == user and r['score'] >= 4:
            # store tags of mess
            user_likes[r['mess_id']].append(r['score'])
    liked_cuisines = set()
    id_to_mess = {}
    for m in messes_rows:
        id_to_mess[m['id']] = m
    for mid in user_likes:
        m = id_to_mess.get(mid)
        if m:
            liked_cuisines |= parse_tags(m['cuisine_tags'])
    # Score each mess
    scored = []
    for m in messes_rows:
        tags = parse_tags(m['cuisine_tags'])
        overlap = len(tags & liked_cuisines)
        # normalize avg_rating (float) and price_level (1-3)
        avg = float(m['avg_rating']) if m['avg_rating'] is not None else 3.0
        price = float(m['price_level']) if m['price_level'] is not None else 2.0
        score = overlap * 2.0 + (avg - 3.0) + (3.0 - price) * 0.2
        scored.append((m['id'], score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [mid for mid, s in scored[:top_n]]
