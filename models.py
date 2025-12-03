from app import db
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    genre_preference = db.Column(db.String(100), nullable=True)
    age_preference = db.Column(db.Integer, nullable=True)
    gender = db.Column(db.String(10), nullable=True)
    searches = db.relationship('SearchHistory', backref='user', lazy='dynamic', cascade="all, delete-orphan")
    purchases = db.relationship('PurchaseHistory', backref='user', lazy='dynamic', cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Game(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False)
    image_url = db.Column(db.String(200), nullable=True)
    stock = db.Column(db.Integer, default=0)
    genre = db.Column(db.String(50), nullable=True)
    rating = db.Column(db.String(10), nullable=True)
    developer = db.Column(db.String(100), nullable=True)
    release_date = db.Column(db.DateTime, nullable=True)

class SearchHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    search_term = db.Column(db.String(100), nullable=False)
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class PurchaseHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('game.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    purchase_date = db.Column(db.DateTime, default=datetime.utcnow)
    purchase_genre = db.Column(db.String(100), nullable=True)
    purchase_age = db.Column(db.Integer, nullable=True)
    product = db.relationship('Game')