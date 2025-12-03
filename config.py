import os
from dotenv import load_dotenv

load_dotenv() # Memuat variabel dari .env

# Create instance directory if it doesn't exist
INSTANCE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'Web', 'instance')
if not os.path.exists(INSTANCE_PATH):
    os.makedirs(INSTANCE_PATH)

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'default_secret_key_if_not_set'
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{os.path.join(INSTANCE_PATH, "ecommerce.db")}'
    SQLALCHEMY_TRACK_MODIFICATIONS = False