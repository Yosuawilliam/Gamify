from models import SearchHistory, PurchaseHistory, Game
from app import db
from collections import Counter
from sqlalchemy import func

def get_recommendations(user, all_games):
    print("Menjalankan mesin rekomendasi game dengan skoring dinamis tanpa batas...")
    
    # Analisis Profil Pengguna
    pref_genre = user.genre_preference
    pref_age = user.age_preference

    # Analisis Tren Personal (Riwayat Pencarian)
    all_searches = db.session.query(SearchHistory).filter_by(user_id=user.id).all()
    search_keyword_counts = Counter([s.query.lower() for s in all_searches])
    print(f"Frekuensi keyword pencarian: {search_keyword_counts}")
    
    # Analisis Tren Sosial (Total Kuantitas Pembelian & Developer Populer)
    popular_items_by_qty = {}
    top_developers = []
    if pref_genre:
        similar_purchases = PurchaseHistory.query.join(Game).filter(
            PurchaseHistory.purchase_genre.ilike(f'%{pref_genre}%'),
            PurchaseHistory.user_id != user.id
        ).all()
        
        if similar_purchases:
            # Hitung popularitas berdasarkan kuantitas
            agg_query = db.session.query(
                PurchaseHistory.product_id,
                func.sum(PurchaseHistory.quantity).label('total_qty')
            ).filter(PurchaseHistory.id.in_([p.id for p in similar_purchases])).group_by(PurchaseHistory.product_id).all()
            popular_items_by_qty = {item.product_id: item.total_qty for item in agg_query}
            print(f"Popularitas item berdasarkan kuantitas: {popular_items_by_qty}")

            # Hitung developer populer
            purchased_devs = [p.product.developer for p in similar_purchases if p.product and p.product.developer]
            if purchased_devs:
                top_developers = [dev for dev, count in Counter(purchased_devs).most_common(3)]
                print(f"Developer populer: {top_developers}")

    # Proses Skoring Dinamis
    recommended_games = []
    for game in all_games:
        score = 0
        
        # Pilar 1: Preferensi Awal
        if game.genre and pref_genre and game.genre.lower() == pref_genre.lower(): score += 5
        if game.rating and pref_age:
            allowed = (game.rating == 'E') or \
                      (game.rating == 'T' and pref_age >= 13) or \
                      (game.rating == 'M' and pref_age >= 17)
            if allowed: score += 4
        
        # Pilar 2: Tren Personal (Pencarian)
        for keyword, count in search_keyword_counts.items():
            if (keyword in game.name.lower() or 
                (game.description and keyword in game.description.lower()) or
                (game.genre and keyword in game.genre.lower())):
                score += count

        # Pilar 3: Tren Sosial (Pembelian)
        if game.id in popular_items_by_qty:
            score += popular_items_by_qty[game.id]
        
        if score > 0:
            recommended_games.append({'game': game, 'score': score})

    # Pengurutan dan Hasil Akhir
    if not recommended_games:
        top_keywords_display = [kw for kw, count in search_keyword_counts.most_common(5)]
        return [], top_keywords_display, {}, []

    sorted_recommendations = sorted(recommended_games, key=lambda x: x['score'], reverse=True)
    recommended_ids = [item['game'].id for item in sorted_recommendations]
    
    top_keywords_display = [kw for kw, count in search_keyword_counts.most_common(5)]

    return recommended_ids, top_keywords_display, popular_items_by_qty, top_developers