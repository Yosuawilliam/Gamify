from flask import Blueprint, jsonify, render_template, session, redirect, url_for, flash, request
from models import Game, User, SearchHistory, PurchaseHistory
from forms import SearchForm
from app import db
from sqlalchemy import or_, func
from ontology_rec_hybrid import get_recommendations
from datetime import datetime
import random

main = Blueprint('main', __name__)

@main.route('/')
@main.route('/index')
def index():
    user_id = session.get('user_id')
    all_games = Game.query.all()
    
    current_user, page_title, keywords_used, popular_devs = None, "Game Unggulan", [], []
    games_to_display, popular_games, hero_game = [], [], None

    if not all_games:
        flash('Database game kosong. Kunjungi /populate_db untuk mengisi data.', 'info')
        return render_template('main/index.html', games=[], page_title="Game Kosong", hero_game=None, popular_games=[], latest_arrivals=[])

    if user_id:
        current_user = User.query.get(user_id)
        if current_user:
            # Dapatkan rekomendasi personal
            recommended_ids, keywords_used, _, popular_devs = get_recommendations(current_user, all_games)
            if recommended_ids:
                game_map = {g.id: g for g in Game.query.filter(Game.id.in_(recommended_ids)).all()}
                games_to_display = [game_map[id] for id in recommended_ids if id in game_map]
                page_title = "Rekomendasi Untuk Anda"

    # Dapatkan game populer (personalisasi jika login, general jika tidak)
    if current_user and current_user.genre_preference:
        similar_purchases = db.session.query(PurchaseHistory.product_id, func.sum(PurchaseHistory.quantity).label('total_qty')).filter(PurchaseHistory.purchase_genre.ilike(f'%{current_user.genre_preference}%'), PurchaseHistory.user_id != user_id).group_by(PurchaseHistory.product_id).order_by(func.sum(PurchaseHistory.quantity).desc()).limit(4).all()
        if similar_purchases:
            popular_ids = [item[0] for item in similar_purchases]
            game_map = {g.id: g for g in Game.query.filter(Game.id.in_(popular_ids)).all()}
            popular_games = [game_map[id] for id in popular_ids if id in game_map]

    if not popular_games:
        general_popular_query = db.session.query(PurchaseHistory.product_id, func.sum(PurchaseHistory.quantity).label('total_qty')).group_by(PurchaseHistory.product_id).order_by(func.sum(PurchaseHistory.quantity).desc()).limit(4).all()
        if general_popular_query:
            popular_ids = [item[0] for item in general_popular_query]
            game_map = {g.id: g for g in Game.query.filter(Game.id.in_(popular_ids)).all()}
            popular_games = [game_map[id] for id in popular_ids if id in game_map]
        else:
            popular_games = random.sample(all_games, min(len(all_games), 4))

    if not games_to_display:
        games_to_display = random.sample(all_games, min(len(all_games), 9))

    hero_game = games_to_display[0] if games_to_display else None
    latest_arrivals = games_to_display[1:9]

    return render_template('main/index.html', page_title=page_title, hero_game=hero_game, popular_games=popular_games, latest_arrivals=latest_arrivals, current_user=current_user, keywords_used=keywords_used, popular_devs=popular_devs)


@main.route('/add_to_cart/<int:game_id>', methods=['POST'])
def add_to_cart(game_id):
    cart = session.get('cart', {})
    game_id_str = str(game_id)
    game = Game.query.get_or_404(game_id)
    if game.stock > cart.get(game_id_str, 0):
        cart[game_id_str] = cart.get(game_id_str, 0) + 1
        session['cart'] = cart
        flash(f'"{game.name}" ditambahkan ke keranjang!', 'success')
    else:
        flash(f'Stok untuk "{game.name}" tidak cukup.', 'danger')
    return redirect(request.referrer or url_for('main.index'))

@main.route('/cart')
def cart():
    cart = session.get('cart', {})
    if not cart:
        return render_template('main/cart.html', items=[], total=0)
    
    games_in_cart = Game.query.filter(Game.id.in_(cart.keys())).all()
    items, total_price = [], 0
    for game in games_in_cart:
        quantity = cart[str(game.id)]
        subtotal = game.price * quantity
        items.append({'game': game, 'quantity': quantity, 'subtotal': subtotal})
        total_price += subtotal
    return render_template('main/cart.html', items=items, total=total_price)

@main.route('/update_cart/<int:game_id>', methods=['POST'])
def update_cart(game_id):
    cart = session.get('cart', {})
    game_id_str = str(game_id)
    action = request.form.get('action')
    if game_id_str in cart:
        if action == 'inc':
            game = Game.query.get_or_404(game_id)
            if game.stock > cart[game_id_str]:
                cart[game_id_str] += 1
        elif action == 'dec' and cart[game_id_str] > 0:
            cart[game_id_str] -= 1
            if cart[game_id_str] == 0: cart.pop(game_id_str)
        session['cart'] = cart
    return redirect(url_for('main.cart'))

@main.route('/remove_from_cart/<int:game_id>', methods=['POST'])
def remove_from_cart(game_id):
    cart = session.get('cart', {}); cart.pop(str(game_id), None); session['cart'] = cart
    flash('Item telah dihapus dari keranjang.', 'success')
    return redirect(url_for('main.cart'))

@main.route('/checkout', methods=['POST'])
def checkout():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    cart = session.get('cart', {}); user = User.query.get(session['user_id'])
    for game_id, quantity in cart.items():
        game = Game.query.get(int(game_id))
        if game and game.stock >= quantity:
            game.stock -= quantity
            purchase = PurchaseHistory(user_id=user.id, product_id=game.id, quantity=quantity, purchase_genre=user.genre_preference, purchase_age=user.age_preference)
            db.session.add(purchase)
    db.session.commit(); session.pop('cart', None)
    flash('Terima kasih! Pesanan Anda telah diproses.', 'success')
    return redirect(url_for('main.purchase_history'))

@main.route('/search', methods=['POST'])
def search():
    form = SearchForm(); query = form.query.data
    if form.validate_on_submit():
        if 'user_id' in session:
            db.session.add(SearchHistory(search_term=query, user_id=session['user_id']))
        search_term = f"%{query}%"
        results = Game.query.filter(or_(Game.name.ilike(search_term), Game.description.ilike(search_term), Game.genre.ilike(search_term))).all()
        return render_template('main/search_results.html', query=query, results=results)
    return redirect(url_for('main.index'))

@main.route('/games')
def all_games_page():
    games = Game.query.order_by(Game.name).all()
    return render_template('main/games.html', games=games)

@main.route('/game/<int:game_id>')
def game_detail(game_id):
    game = Game.query.get_or_404(game_id)
    return render_template('main/game_detail.html', game=game)

@main.route('/profile')
def profile():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    user = User.query.get(session['user_id'])
    return render_template('main/profile.html', user=user)

@main.route('/populate_db')
def populate_db():
    # Cek jika data sudah ada, hapus semua data lama untuk memastikan kebersihan data
    if Game.query.first():
        db.session.query(PurchaseHistory).delete()
        db.session.query(SearchHistory).delete()
        db.session.query(User).delete()
        db.session.query(Game).delete()
        db.session.commit()
        flash('Data lama telah dihapus. Membuat data sampel baru...', 'info')

    games_data = [
        # === RPG (4 Game) ===
        Game(name='Cyberpunk 2077', developer='CD Projekt Red', description='RPG dunia terbuka di masa depan dystopian.', price=600000.00, image_url='https://cdn2.steamgriddb.com/grid/4030e2eebb977639f8836aa25a293e40.png', stock=100, genre='RPG', rating='M', release_date=datetime(2020, 12, 10)),
        Game(name='The Witcher 3: Wild Hunt', developer='CD Projekt Red', description='RPG fantasi epik dengan cerita yang kaya.', price=250000.00, image_url='https://cdn2.steamgriddb.com/grid/4904f82c12cecf6ec070fe77d7e913ce.png', stock=75, genre='RPG', rating='M', release_date=datetime(2015, 5, 19)),
        Game(name='Elden Ring', developer='FromSoftware', description='RPG aksi fantasi yang menantang di dunia luas.', price=729000.00, image_url='https://cdn2.steamgriddb.com/grid/b7dc60f5a597d2a0687c2c43a3cd3417.jpg', stock=60, genre='RPG', rating='M', release_date=datetime(2022, 2, 25)),
        Game(name='Final Fantasy VII Remake', developer='Square Enix', description='Kelahiran kembali game RPG legendaris dengan grafis modern.', price=879000.00, image_url='https://cdn2.steamgriddb.com/grid/2d2a62f0f4b1f5b7c40d4324e309f39c.png', stock=55, genre='RPG', rating='T', release_date=datetime(2020, 4, 10)),

        # === FPS (4 Game) ===
        Game(name='Valorant', developer='Riot Games', description='Penembak taktis berbasis karakter 5v5.', price=0.00, image_url='https://cdn2.steamgriddb.com/grid/9edb6b9b7fc3b263b86740c635839dc4.png', stock=999, genre='FPS', rating='T', release_date=datetime(2020, 6, 2)),
        Game(name='Counter-Strike 2', developer='Valve', description='Game FPS kompetitif legendaris yang mendefinisikan genre.', price=0.00, image_url='https://cdn2.steamgriddb.com/grid/0662aa1719017e0efa5fa8daf0880c6e.png', stock=999, genre='FPS', rating='M', release_date=datetime(2023, 9, 27)),
        Game(name='Apex Legends', developer='Respawn Entertainment', description='Battle Royale hero-shooter dengan gerakan cepat.', price=0.00, image_url='https://cdn2.steamgriddb.com/grid/0d7a3aef18b1eb97e70a5148e2a2646f.jpg', stock=999, genre='FPS', rating='T', release_date=datetime(2019, 2, 4)),
        Game(name='Overwatch 2', developer='Blizzard Entertainment', description='Team-based shooter dengan beragam pahlawan unik.', price=0.00, image_url='https://cdn2.steamgriddb.com/grid/f8013fd6d898ca4374d8113f0939c70c.png', stock=999, genre='FPS', rating='T', release_date=datetime(2022, 10, 4)),

        # === Strategy (4 Game) ===
        Game(name='Age of Empires IV', developer='Relic Entertainment', description='Game strategi real-time historis.', price=450000.00, image_url='https://cdn2.steamgriddb.com/grid/b85db3a44a26fd02c08d87f252cc52ba.jpg', stock=50, genre='Strategy', rating='T', release_date=datetime(2021, 10, 28)),
        Game(name='Civilization VI', developer='Firaxis Games', description='Bangun peradaban untuk bertahan dalam ujian waktu.', price=150000.00, image_url='https://cdn2.steamgriddb.com/grid/7ce9d67d85410c4531d26ee12e9640d2.png', stock=80, genre='Strategy', rating='E', release_date=datetime(2016, 10, 21)),
        Game(name='StarCraft II', developer='Blizzard Entertainment', description='Game strategi real-time sci-fi yang sangat kompetitif.', price=0.00, image_url='https://cdn2.steamgriddb.com/grid/bbe3ee49261344a75b4ac2bdec2da19b.png', stock=999, genre='Strategy', rating='T', release_date=datetime(2010, 7, 27)),
        Game(name='Total War: Warhammer III', developer='Creative Assembly', description='Perang strategi kolosal di dunia fantasi Warhammer.', price=599000.00, image_url='https://cdn2.steamgriddb.com/grid/9c1c0c97e0eda929776a33cb6a99151f.png', stock=40, genre='Strategy', rating='T', release_date=datetime(2022, 2, 17)),
        
        # === Simulation (4 Game) ===
        Game(name='Stardew Valley', developer='ConcernedApe', description='Simulasi pertanian dan kehidupan pedesaan yang menenangkan.', price=120000.00, image_url='https://cdn2.steamgriddb.com/grid/cf30b40a1573a32248fcd0ba94e67652.png', stock=200, genre='Simulation', rating='E', release_date=datetime(2016, 2, 26)),
        Game(name='The Sims 4', developer='Maxis', description='Simulasi kehidupan di mana Anda bisa membuat dan mengontrol orang.', price=0.00, image_url='https://cdn2.steamgriddb.com/grid/5c1d8b6ff107dafb76906e0334e62a87.png', stock=999, genre='Simulation', rating='T', release_date=datetime(2014, 9, 2)),
        Game(name='Microsoft Flight Simulator', developer='Asobo Studio', description='Terbangkan berbagai pesawat dengan simulasi yang sangat realistis.', price=890000.00, image_url='https://cdn2.steamgriddb.com/grid/dc7a2c77b3d50d2023aaee921bc3a899.png', stock=30, genre='Simulation', rating='E', release_date=datetime(2020, 8, 18)),
        Game(name='Cities: Skylines', developer='Colossal Order', description='Bangun dan kelola kota impian Anda.', price=135999.00, image_url='https://cdn2.steamgriddb.com/grid/913f5bf763c8f0e93c9f8dd63ff3782c.png', stock=100, genre='Simulation', rating='E', release_date=datetime(2015, 3, 10)),
        
        # === Action & Adventure (4 Game) ===
        Game(name='Grand Theft Auto V', developer='Rockstar North', description='Petualangan dunia terbuka di kota Los Santos.', price=250000.00, image_url='https://cdn2.steamgriddb.com/grid/bf54a5356da94a9bccf96940b4b3960f.png', stock=150, genre='Action', rating='M', release_date=datetime(2013, 9, 17)),
        Game(name='Red Dead Redemption 2', developer='Rockstar Studios', description='Kisah epik kehidupan di perbatasan Amerika yang keras.', price=640000.00, image_url='https://cdn2.steamgriddb.com/grid/3940304b536796dcc176aa83203a3955.png', stock=80, genre='Action', rating='M', release_date=datetime(2018, 10, 26)),
        Game(name='God of War Ragnarök', developer='Santa Monica Studio', description='Perjalanan Kratos dan Atreus di dunia mitologi Nordik.', price=1029000.00, image_url='https://cdn2.steamgriddb.com/grid/fd93fd1de50e084dd7d3b0b9f6950450.png', stock=50, genre='Action', rating='M', release_date=datetime(2022, 11, 9)),
        Game(name='Uncharted 4: A Thief\'s End', developer='Naughty Dog', description='Petualangan terakhir pemburu harta karun Nathan Drake.', price=279000.00, image_url='https://cdn2.steamgriddb.com/grid/a72753a5ec2242d72f8c63a60337cc34.png', stock=70, genre='Action', rating='T', release_date=datetime(2016, 5, 10)),
        
        # === Horror (4 Game) ===
        Game(name='Phasmophobia', developer='Kinetic Games', description='Game horor investigasi paranormal co-op 4 pemain.', price=89999.00, image_url='https://cdn2.steamgriddb.com/grid/b8ee42f6c6733d5db34b17a5aaa5844d.png', stock=150, genre='Horror', rating='M', release_date=datetime(2020, 9, 18)),
        Game(name='Resident Evil Village', developer='Capcom', description='Ethan Winters mencari putrinya di desa yang penuh monster.', price=559000.00, image_url='https://cdn2.steamgriddb.com/grid/da61fe8e5e93df7e3d379918988303e1.png', stock=60, genre='Horror', rating='M', release_date=datetime(2021, 5, 7)),
        Game(name='Dead by Daylight', developer='Behaviour Interactive', description='Game multiplayer asimetris 4v1 yang menegangkan.', price=135999.00, image_url='https://cdn2.steamgriddb.com/grid/e094a58c3495647287f75da5f6a7f6f3.png', stock=200, genre='Horror', rating='M', release_date=datetime(2016, 6, 14)),
        Game(name='Amnesia: The Bunker', developer='Frictional Games', description='Bertahan hidup dari monster di bunker Perang Dunia I.', price=119999.00, image_url='https://cdn2.steamgriddb.com/grid/c4a4d4efccd5a0168876804db022b3a4.png', stock=45, genre='Horror', rating='M', release_date=datetime(2023, 6, 6)),
    ]
    db.session.add_all(games_data)
    db.session.commit()
    flash('Data game sampel yang lebih banyak dan beragam berhasil ditambahkan!', 'success')
    return redirect(url_for('main.index'))

@main.route('/populate_users')
def populate_users():
    if not Game.query.first():
        flash('Harap populate data game terlebih dahulu dengan mengunjungi /populate_db', 'danger')
        return redirect(url_for('main.index'))
    
    try:
        num_users_deleted = db.session.query(User).delete()
        num_purchases_deleted = db.session.query(PurchaseHistory).delete()
        num_searches_deleted = db.session.query(SearchHistory).delete()
        
        db.session.commit()
        print(f"Data lama dihapus: {num_users_deleted} users, {num_purchases_deleted} purchases, {num_searches_deleted} searches.")
    except Exception as e:
        db.session.rollback()
        flash(f"Error saat menghapus data lama: {e}", "danger")
        return redirect(url_for('main.index'))

    # Daftar pengguna sampel dengan preferensi yang beragam
    users_data = [
        {'username': 'rpg_master', 'email': 'a@example.com', 'password': 'password', 'age': 25, 'gender': 'Pria', 'genre': 'RPG', 'searches': ['elden ring', 'witcher 3', 'open world rpg'], 'purchases': ['Cyberpunk 2077', 'The Witcher 3: Wild Hunt', 'Elden Ring']},
        {'username': 'tactical_tina', 'email': 'b@example.com', 'password': 'password', 'age': 22, 'gender': 'Wanita', 'genre': 'FPS', 'searches': ['valorant', 'cs2', 'competitive fps'], 'purchases': ['Valorant', 'Counter-Strike 2']},
        {'username': 'king_kevin', 'email': 'c@example.com', 'password': 'password', 'age': 30, 'gender': 'Pria', 'genre': 'Strategy', 'searches': ['age of empires', 'rts games', 'civilization'], 'purchases': ['Age of Empires IV', 'Civilization VI']},
        {'username': 'sim_susan', 'email': 'd@example.com', 'password': 'password', 'age': 28, 'gender': 'Wanita', 'genre': 'Simulation', 'searches': ['stardew valley', 'the sims 4', 'city builder'], 'purchases': ['Stardew Valley', 'The Sims 4', 'Cities: Skylines']},
        {'username': 'horror_harry', 'email': 'e@example.com', 'password': 'password', 'age': 19, 'gender': 'Pria', 'genre': 'Horror', 'searches': ['phasmophobia', 'resident evil', 'silent hill'], 'purchases': ['Phasmophobia', 'Resident Evil Village', 'Amnesia: The Bunker']},
        {'username': 'action_alex', 'email': 'f@example.com', 'password': 'password', 'age': 24, 'gender': 'Pria', 'genre': 'Action', 'searches': ['gta v', 'spider-man', 'rdr2'], 'purchases': ['Grand Theft Auto V', 'Red Dead Redemption 2']},
        {'username': 'puzzle_patty', 'email': 'g@example.com', 'password': 'password', 'age': 35, 'gender': 'Wanita', 'genre': 'Puzzle', 'searches': ['portal 2', 'the witness', 'game teka-teki'], 'purchases': ['Portal 2', 'Unpacking']},
        {'username': 'racer_ricky', 'email': 'h@example.com', 'password': 'password', 'age': 21, 'gender': 'Pria', 'genre': 'Sports', 'searches': ['forza horizon', 'need for speed', 'game balap'], 'purchases': []},
        {'username': 'adventure_anna', 'email': 'i@example.com', 'password': 'password', 'age': 26, 'gender': 'Wanita', 'genre': 'Action', 'searches': ['tomb raider', 'uncharted', 'god of war'], 'purchases': ['Uncharted 4: A Thief\'s End', 'God of War Ragnarök']},
        {'username': 'builder_bob', 'email': 'j@example.com', 'password': 'password', 'age': 40, 'gender': 'Pria', 'genre': 'Strategy', 'searches': ['cities skylines', 'total war', 'simcity'], 'purchases': ['Cities: Skylines', 'Total War: Warhammer III']},
    ]

    try:
        for data in users_data:
            user = User(username=data['username'], email=data['email'], genre_preference=data['genre'], age_preference=data['age'], gender=data['gender'])
            user.set_password(data['password'])
            db.session.add(user)
            db.session.commit() # Commit untuk mendapatkan user.id

            for query in data['searches']:
                db.session.add(SearchHistory(search_term=query, user_id=user.id))
            
            for name in data['purchases']:
                game = Game.query.filter_by(name=name).first()
                if game:
                    db.session.add(PurchaseHistory(user_id=user.id, product_id=game.id, quantity=random.randint(1,2), purchase_genre=user.genre_preference, purchase_age=user.age_preference))
        
        db.session.commit()
        flash(f'{len(users_data)} pengguna sampel berhasil dibuat!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Terjadi error saat membuat pengguna sampel: {e}', 'danger')

    return redirect(url_for('main.index'))

@main.route('/purchase-history')
def purchase_history():
    if 'user_id' not in session:
        flash('Anda harus login untuk melihat halaman ini.', 'warning')
        return redirect(url_for('auth.login'))
    
    user_id = session['user_id']
    purchases = PurchaseHistory.query.filter_by(user_id=user_id).order_by(PurchaseHistory.purchase_date.desc()).all()
    return render_template('main/purchase_history.html', purchases=purchases)

@main.route('/search_suggestions')
def search_suggestions():
    if 'user_id' not in session: return jsonify([])
    user_id = session['user_id']
    
    purchases = db.session.query(PurchaseHistory.product_id).filter_by(user_id=user_id).order_by(PurchaseHistory.purchase_date.desc()).distinct().limit(4).all()
    purchase_suggestions = []
    if purchases:
        product_ids = [p.product_id for p in purchases]
        products = Game.query.filter(Game.id.in_(product_ids)).all()
        purchase_suggestions = [{'type': 'Pembelian Terakhir', 'value': p.name} for p in products]

    searches = db.session.query(SearchHistory).filter_by(user_id=user_id).order_by(SearchHistory.timestamp.desc()).distinct(SearchHistory.search_term).limit(4).all()
    search_suggestions = [{'type': 'Pencarian Terakhir', 'value': s.search_term} for s in searches]

    unique_suggestions = []
    seen_values = set()
    for suggestion in purchase_suggestions + search_suggestions:
        if suggestion['value'] not in seen_values:
            unique_suggestions.append(suggestion)
            seen_values.add(suggestion['value'])
    return jsonify(unique_suggestions[:4])

@main.route('/raw_data')
def raw_data():
    # Halaman ini hanya bisa diakses jika sudah login
    if 'user_id' not in session:
        flash('Anda harus login untuk mengakses halaman ini.', 'warning')
        return redirect(url_for('auth.login'))

    # Ambil semua data dari setiap tabel
    all_users = User.query.all()
    all_games = Game.query.all()
    all_searches = SearchHistory.query.all()
    all_purchases = PurchaseHistory.query.all()

    return render_template('main/raw_data.html', 
                           users=all_users,
                           games=all_games,
                           searches=all_searches,
                           purchases=all_purchases)