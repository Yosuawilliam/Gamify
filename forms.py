from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, IntegerField, SelectField
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError, NumberRange
from models import User

class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField('Konfirmasi Password', validators=[DataRequired(), EqualTo('password')])
    genre_preference = SelectField('Genre Game Favorit',
                                   choices=[('Action', 'Action'), ('Strategy', 'Strategy'), ('RPG', 'RPG'), ('Simulation', 'Simulation'), ('Sports', 'Sports'), ('Horror', 'Horror'), ('FPS', 'FPS')],
                                   validators=[DataRequired()])
    age_preference = IntegerField('Usia Anda',
                                 validators=[DataRequired(), NumberRange(min=5, max=99)],
                                 render_kw={"placeholder": "Contoh: 25"})
    gender = SelectField('Gender', choices=[('Pria', 'Pria'), ('Wanita', 'Wanita'), ('Lainnya', 'Lainnya')], validators=[DataRequired()])
    submit = SubmitField('Daftar')

    def validate_username(self, username):
        if User.query.filter_by(username=username.data).first():
            raise ValidationError('Username sudah ada.')
    def validate_email(self, email):
        if User.query.filter_by(email=email.data).first():
            raise ValidationError('Email sudah terdaftar.')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class SearchForm(FlaskForm):
    query = StringField('Cari Game...', render_kw={"placeholder": "Cari game..."})
    submit = SubmitField('')