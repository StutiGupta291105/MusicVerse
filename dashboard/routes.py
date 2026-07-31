import os
import sqlite3
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash
from flask import Blueprint, render_template, session, redirect, url_for, request, flash, current_app
from database import DB_PATH

dashboard = Blueprint('dashboard', __name__)

ALLOWED_EXTENSIONS = {'mp3', 'wav', 'ogg'}

def get_db():
    """Get a single SQLite connection that returns rows as lists."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def rows_to_lists(rows):
    return [list(r) for r in rows]

def row_to_list(row):
    return list(row) if row else None

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_user_context(user_id):
    """Fetch common page context: liked_song_ids, playlists, artists, user_info."""
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT song_id FROM likes WHERE user_id = ?", (user_id,))
    liked_song_ids = [r[0] for r in cur.fetchall()]

    cur.execute("SELECT playlist_id, user_id, playlist_name FROM playlists WHERE user_id = ?", (user_id,))
    playlists = rows_to_lists(cur.fetchall())

    cur.execute("SELECT artist_id, artist_name, genre, country, image_path FROM artists")
    artists = rows_to_lists(cur.fetchall())

    cur.execute("SELECT user_id, email, display_name FROM users WHERE user_id = ?", (user_id,))
    user_info = row_to_list(cur.fetchone())

    conn.close()
    return liked_song_ids, playlists, artists, user_info


# Root dashboard redirect
@dashboard.route('/dashboard')
def show_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    if session.get('email') == 'admin@example.com':
        return redirect(url_for('dashboard.admin_dashboard'))
    return redirect(url_for('dashboard.user_dashboard'))


# Admin Dashboard
@dashboard.route('/dashboard/admin')
def admin_dashboard():
    if 'user_id' not in session or session.get('email') != 'admin@example.com':
        return redirect(url_for('auth.login'))

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT user_id, email, display_name FROM users")
    users = rows_to_lists(cur.fetchall())

    cur.execute("""
        SELECT s.song_id, s.song_title, s.artist_id, s.album, s.genre, s.duration, s.release_date, s.file_path, a.artist_name
        FROM songs s LEFT JOIN artists a ON s.artist_id = a.artist_id
        ORDER BY s.song_id DESC
    """)
    songs = rows_to_lists(cur.fetchall())

    cur.execute("SELECT artist_id, artist_name, genre, country, image_path FROM artists")
    artists = rows_to_lists(cur.fetchall())
    conn.close()

    return render_template('admin_dashboard.html', users=users, songs=songs, artists=artists)


# User Dashboard
@dashboard.route('/dashboard/user')
def user_dashboard():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))
    if session.get('email') == 'admin@example.com':
        return redirect(url_for('dashboard.admin_dashboard'))

    query = request.args.get('query', '').strip()
    liked_song_ids, playlists, artists, user_info = get_user_context(user_id)

    conn = get_db()
    cur = conn.cursor()
    if query:
        pattern = f"%{query.lower()}%"
        cur.execute("""
            SELECT s.song_id, s.song_title, s.artist_id, s.album, s.genre, s.duration, s.release_date, s.file_path, a.artist_name
            FROM songs s LEFT JOIN artists a ON s.artist_id = a.artist_id
            WHERE LOWER(s.song_title) LIKE ? OR LOWER(s.album) LIKE ? OR LOWER(s.genre) LIKE ? OR LOWER(a.artist_name) LIKE ?
            ORDER BY s.song_id DESC
        """, (pattern, pattern, pattern, pattern))
    else:
        cur.execute("""
            SELECT s.song_id, s.song_title, s.artist_id, s.album, s.genre, s.duration, s.release_date, s.file_path, a.artist_name
            FROM songs s LEFT JOIN artists a ON s.artist_id = a.artist_id
            ORDER BY s.song_id DESC
        """)
    songs = rows_to_lists(cur.fetchall())
    conn.close()

    return render_template('user_dashboard.html',
                           songs=songs,
                           liked_song_ids=liked_song_ids,
                           playlists=playlists,
                           artists=artists,
                           user_info=user_info,
                           query=query,
                           view_title="Discover Music" if not query else f"Results for '{query}'")


# Upload Song (Admin Only)
@dashboard.route('/upload_songs', methods=['GET', 'POST'])
def upload_songs():
    if 'user_id' not in session or session.get('email') != 'admin@example.com':
        return redirect(url_for('auth.login'))

    conn = get_db()
    cur = conn.cursor()

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        artist_id = request.form.get('artist_id')
        album = request.form.get('album', '').strip()
        genre = request.form.get('genre', '').strip()
        duration = request.form.get('duration', 180)
        release_date = request.form.get('release_date', '')
        file = request.files.get('file_path')

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            upload_dir = os.path.join(current_app.root_path, 'static', 'uploads')
            os.makedirs(upload_dir, exist_ok=True)
            file.save(os.path.join(upload_dir, filename))
            db_file_path = f"static/uploads/{filename}"

            cur.execute("""
                INSERT INTO songs (song_title, artist_id, album, genre, duration, release_date, file_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (title, artist_id, album, genre, duration, release_date, db_file_path))
            conn.commit()
            conn.close()
            flash(f"Song '{title}' uploaded successfully!", "success")
            return redirect(url_for('dashboard.admin_dashboard'))

    cur.execute("SELECT artist_id, artist_name FROM artists")
    artists = rows_to_lists(cur.fetchall())
    conn.close()
    return render_template('upload_songs.html', artists=artists)


# Add Artist (Admin Only)
@dashboard.route('/add_artist', methods=['GET', 'POST'])
def add_artist():
    if 'user_id' not in session or session.get('email') != 'admin@example.com':
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        artist_name = request.form.get('artist_name', '').strip()
        genre = request.form.get('genre', '').strip()
        country = request.form.get('country', '').strip()

        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO artists (artist_name, genre, country, image_path) VALUES (?, ?, ?, ?)",
                    (artist_name, genre, country, "static/images/artist.jpeg"))
        conn.commit()
        conn.close()
        flash(f"Artist '{artist_name}' added successfully!", "success")
        return redirect(url_for('dashboard.admin_dashboard'))

    return render_template('add_artist.html')


# Edit Artist (Admin Only)
@dashboard.route('/edit_artist/<int:artist_id>', methods=['GET', 'POST'])
def edit_artist(artist_id):
    if 'user_id' not in session or session.get('email') != 'admin@example.com':
        return redirect(url_for('auth.login'))

    conn = get_db()
    cur = conn.cursor()

    if request.method == 'POST':
        artist_name = request.form.get('artist_name', '').strip()
        genre = request.form.get('genre', '').strip()
        country = request.form.get('country', '').strip()
        cur.execute("UPDATE artists SET artist_name=?, genre=?, country=? WHERE artist_id=?",
                    (artist_name, genre, country, artist_id))
        conn.commit()
        conn.close()
        flash(f"Artist '{artist_name}' updated!", "success")
        return redirect(url_for('dashboard.admin_dashboard'))

    cur.execute("SELECT artist_id, artist_name, genre, country FROM artists WHERE artist_id=?", (artist_id,))
    artist = row_to_list(cur.fetchone())
    conn.close()
    return render_template('edit_artist.html', artist=artist)


# Delete Artist (Admin Only)
@dashboard.route('/delete_artist/<int:artist_id>', methods=['POST'])
def delete_artist(artist_id):
    if 'user_id' not in session or session.get('email') != 'admin@example.com':
        return redirect(url_for('auth.login'))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM artists WHERE artist_id=?", (artist_id,))
    conn.commit()
    conn.close()
    flash("Artist deleted.", "info")
    return redirect(url_for('dashboard.admin_dashboard'))


# Delete Song (Admin Only)
@dashboard.route('/delete_song/<int:song_id>', methods=['POST'])
def delete_song(song_id):
    if 'user_id' not in session or session.get('email') != 'admin@example.com':
        return redirect(url_for('auth.login'))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM likes WHERE song_id=?", (song_id,))
    cur.execute("DELETE FROM playlist_songs WHERE song_id=?", (song_id,))
    cur.execute("DELETE FROM songs WHERE song_id=?", (song_id,))
    conn.commit()
    conn.close()
    flash("Song deleted.", "info")
    return redirect(request.referrer or url_for('dashboard.admin_dashboard'))


# Like Song
@dashboard.route('/like_song/<int:song_id>', methods=['POST'])
def like_song(song_id):
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM likes WHERE user_id=? AND song_id=?", (user_id, song_id))
    if not cur.fetchone():
        cur.execute("INSERT INTO likes (user_id, song_id) VALUES (?, ?)", (user_id, song_id))
        conn.commit()
    conn.close()
    return redirect(request.referrer or url_for('dashboard.user_dashboard'))


# Unlike Song
@dashboard.route('/unlike_song/<int:song_id>', methods=['POST'])
def unlike_song(song_id):
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM likes WHERE user_id=? AND song_id=?", (user_id, song_id))
    conn.commit()
    conn.close()
    return redirect(request.referrer or url_for('dashboard.liked_songs'))


# Create Playlist
@dashboard.route('/create_playlist', methods=['GET', 'POST'])
def create_playlist():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        playlist_name = request.form.get('playlist_name', '').strip()
        if playlist_name:
            conn = get_db()
            cur = conn.cursor()
            cur.execute("INSERT INTO playlists (user_id, playlist_name) VALUES (?, ?)", (user_id, playlist_name))
            conn.commit()
            conn.close()
            flash(f"Playlist '{playlist_name}' created!", "success")
        return redirect(request.referrer or url_for('dashboard.user_dashboard'))

    return render_template('create_playlist.html')


# Add Song to Playlist
@dashboard.route('/add_to_playlist', methods=['POST'])
def add_to_playlist():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    playlist_id = request.form.get('playlist_id')
    song_id = request.form.get('song_id')

    if playlist_id and song_id:
        conn = get_db()
        cur = conn.cursor()
        # Avoid duplicates
        cur.execute("SELECT id FROM playlist_songs WHERE playlist_id=? AND song_id=?", (playlist_id, song_id))
        if not cur.fetchone():
            cur.execute("INSERT INTO playlist_songs (playlist_id, song_id) VALUES (?, ?)", (playlist_id, song_id))
            conn.commit()
        conn.close()

    return redirect(request.referrer or url_for('dashboard.user_dashboard'))


# Delete Playlist
@dashboard.route('/delete_playlist/<int:playlist_id>', methods=['POST'])
def delete_playlist(playlist_id):
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM playlist_songs WHERE playlist_id=?", (playlist_id,))
    cur.execute("DELETE FROM playlists WHERE playlist_id=? AND user_id=?", (playlist_id, user_id))
    conn.commit()
    conn.close()
    flash("Playlist deleted.", "info")
    return redirect(url_for('dashboard.user_dashboard'))


# Liked Songs Page
@dashboard.route('/liked_songs')
def liked_songs():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    liked_song_ids, playlists, artists, user_info = get_user_context(user_id)

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.song_id, s.song_title, s.artist_id, s.album, s.genre, s.duration, s.release_date, s.file_path, a.artist_name
        FROM songs s
        JOIN likes l ON s.song_id = l.song_id
        LEFT JOIN artists a ON s.artist_id = a.artist_id
        WHERE l.user_id = ?
        ORDER BY l.id DESC
    """, (user_id,))
    songs = rows_to_lists(cur.fetchall())
    conn.close()

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render_template('liked_songs_partial.html', songs=songs, liked_song_ids=liked_song_ids)

    return render_template('user_dashboard.html',
                           songs=songs,
                           liked_song_ids=liked_song_ids,
                           playlists=playlists,
                           artists=artists,
                           user_info=user_info,
                           query='',
                           view_title="❤️ Your Liked Songs")


# View Single Playlist
@dashboard.route('/view_single_playlist')
def view_single_playlist():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    playlist_id = request.args.get('playlist_id')
    if not playlist_id:
        return redirect(url_for('dashboard.user_dashboard'))

    liked_song_ids, playlists, artists, user_info = get_user_context(user_id)

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT playlist_id, user_id, playlist_name FROM playlists WHERE playlist_id=?", (playlist_id,))
    playlist = row_to_list(cur.fetchone())

    cur.execute("""
        SELECT s.song_id, s.song_title, s.artist_id, s.album, s.genre, s.duration, s.release_date, s.file_path, a.artist_name
        FROM songs s
        JOIN playlist_songs ps ON s.song_id = ps.song_id
        LEFT JOIN artists a ON s.artist_id = a.artist_id
        WHERE ps.playlist_id = ?
    """, (playlist_id,))
    songs = rows_to_lists(cur.fetchall())
    conn.close()

    playlist_name = playlist[2] if playlist else "Playlist"

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render_template('playlist_partial.html', songs=songs, playlist=playlist, liked_song_ids=liked_song_ids)

    return render_template('user_dashboard.html',
                           songs=songs,
                           liked_song_ids=liked_song_ids,
                           playlists=playlists,
                           artists=artists,
                           user_info=user_info,
                           query='',
                           view_title=f"📁 {playlist_name}")


# Artist Songs Page
@dashboard.route('/artist/<int:artist_id>')
def artist_songs(artist_id):
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    liked_song_ids, playlists, artists, user_info = get_user_context(user_id)

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT artist_name FROM artists WHERE artist_id=?", (artist_id,))
    artist_row = cur.fetchone()
    artist_name = artist_row[0] if artist_row else "Artist"

    cur.execute("""
        SELECT s.song_id, s.song_title, s.artist_id, s.album, s.genre, s.duration, s.release_date, s.file_path, a.artist_name
        FROM songs s LEFT JOIN artists a ON s.artist_id = a.artist_id
        WHERE s.artist_id = ?
    """, (artist_id,))
    songs = rows_to_lists(cur.fetchall())
    conn.close()

    return render_template('user_dashboard.html',
                           songs=songs,
                           liked_song_ids=liked_song_ids,
                           playlists=playlists,
                           artists=artists,
                           user_info=user_info,
                           query='',
                           view_title=f"🎤 {artist_name}")


# View All Playlists Summary
@dashboard.route('/view_playlists')
def view_playlists():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    _, playlists, _, user_info = get_user_context(user_id)

    conn = get_db()
    cur = conn.cursor()
    playlists_with_songs = []
    for pl in playlists:
        cur.execute("""
            SELECT s.song_title, a.artist_name, s.album
            FROM playlist_songs ps
            JOIN songs s ON ps.song_id = s.song_id
            LEFT JOIN artists a ON s.artist_id = a.artist_id
            WHERE ps.playlist_id = ?
        """, (pl[0],))
        songs = rows_to_lists(cur.fetchall())
        playlists_with_songs.append((pl, songs))
    conn.close()

    return render_template('view_playlists.html', playlists_with_songs=playlists_with_songs, user_info=user_info)


# User Profile
@dashboard.route('/profile', methods=['GET', 'POST'])
def user_profile():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    message = None
    conn = get_db()
    cur = conn.cursor()

    if request.method == 'POST':
        new_password = request.form.get('new_password', '')
        if new_password:
            hashed_pw = generate_password_hash(new_password)
            cur.execute("UPDATE users SET password=? WHERE user_id=?", (hashed_pw, user_id))
            conn.commit()
            message = "Password updated successfully!"

    cur.execute("SELECT display_name, email FROM users WHERE user_id=?", (user_id,))
    user = row_to_list(cur.fetchone())
    conn.close()

    return render_template('profile.html', user=user, message=message)
