from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config
import os


db = SQLAlchemy()

def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass

    db.init_app(app)

    from forms import SearchForm

    # --- PENAMBAHAN: Context Processor untuk Search Form ---
    @app.context_processor
    def base_context():
        form = SearchForm()
        return dict(search_form=form)
    # -----------------------------------------------------

    from routes.main import main as main_bp
    app.register_blueprint(main_bp)
    from routes.auth import auth as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    with app.app_context():
        db.create_all()

    return app