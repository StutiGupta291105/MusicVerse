import sqlite3
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, get_flashed_messages
from werkzeug.security import generate_password_hash, check_password_hash
from database import DB_PATH

auth = Blueprint('auth', __name__)

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@auth.route('/signup', methods=['GET', 'POST'])
def signup():
    error = None
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not name or not email or not password:
            error = "Please fill in all fields."
        else:
            conn = get_db()
            cur = conn.cursor()
            cur.execute("SELECT user_id FROM users WHERE email = ?", (email,))
            existing = cur.fetchone()

            if existing:
                error = "An account with this email already exists."
                conn.close()
            else:
                hashed_password = generate_password_hash(password)
                cur.execute("INSERT INTO users (display_name, email, password) VALUES (?, ?, ?)",
                            (name, email, hashed_password))
                conn.commit()
                conn.close()
                flash("Account created successfully! Please log in.", "success")
                return redirect(url_for('auth.login'))

    return render_template('signup.html', error=error)


@auth.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT user_id, email, password, display_name FROM users WHERE email = ?", (email,))
        user = cur.fetchone()
        conn.close()

        if user and check_password_hash(user[2], password):
            session.clear()
            session['user_id'] = user[0]
            session['email'] = user[1]
            session['display_name'] = user[3]

            if user[1] == 'admin@example.com':
                return redirect(url_for('dashboard.admin_dashboard'))
            else:
                return redirect(url_for('dashboard.user_dashboard'))
        else:
            error = "Invalid email or password. Please try again."

    return render_template('login.html', error=error)


@auth.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))
