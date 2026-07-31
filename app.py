from flask import Flask, redirect, url_for, session
import os
from database import init_db
from auth.routes import auth
from dashboard.routes import dashboard

app = Flask(__name__)

# Base configuration
app.secret_key = "musicverse_secret_key_super_secure"
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize database schema and initial seed data
init_db()

# Register Blueprints
app.register_blueprint(auth)
app.register_blueprint(dashboard)

@app.route('/')
def home():
    if 'user_id' in session:
        if session.get('email') == 'admin@example.com':
            return redirect(url_for('dashboard.admin_dashboard'))
        return redirect(url_for('dashboard.user_dashboard'))
    return redirect(url_for('auth.login'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
