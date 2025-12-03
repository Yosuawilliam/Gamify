from flask import Blueprint, render_template, redirect, url_for, flash, session
from forms import RegistrationForm, LoginForm
from models import User
from app import db

auth = Blueprint('auth', __name__)

@auth.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            genre_preference=form.genre_preference.data,
            age_preference=form.age_preference.data,
            gender=form.gender.data
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Akun Anda berhasil dibuat! Silakan login.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html', form=form, title="Daftar Akun Baru")

@auth.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Login berhasil!', 'success')
            return redirect(url_for('main.index'))
        else:
            flash('Login gagal. Periksa kembali email dan password Anda.', 'danger')
    return render_template('auth/login.html', form=form, title="Login")

@auth.route('/logout')
def logout():
    session.clear()
    flash('Anda telah logout.', 'info')
    return redirect(url_for('main.index'))