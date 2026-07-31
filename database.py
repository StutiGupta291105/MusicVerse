import os
import sqlite3
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), 'musicverse.db')

class DictCursor:
    """Wrapper around sqlite3 cursor that provides tuple indexing and dictionary-like row structures."""
    def __init__(self, cursor, conn):
        self.cursor = cursor
        self._conn = conn  # Keep reference to connection so we can commit

    def execute(self, query, params=()):
        # Convert MySQL %s placeholders to SQLite ? placeholders
        sqlite_query = query.replace('%s', '?')
        self.cursor.execute(sqlite_query, params)
        return self

    def fetchone(self):
        row = self.cursor.fetchone()
        if row is None:
            return None
        return list(row)

    def fetchall(self):
        rows = self.cursor.fetchall()
        return [list(r) for r in rows]

    def close(self):
        self.cursor.close()

class DatabaseConnection:
    def __init__(self, connection):
        self.connection = connection

    def cursor(self):
        return DictCursor(self.connection.cursor(), self.connection)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()

class DatabaseManager:
    """Unified database connection manager that defaults to SQLite and creates tables if needed."""
    def __init__(self, app=None):
        self.app = app
        self._conn = None  # single persistent connection

    @property
    def connection(self):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return DatabaseConnection(conn)

def init_db():
    """Create all required tables and seed demo data if database is fresh."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Create tables
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            display_name TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS artists (
            artist_id INTEGER PRIMARY KEY AUTOINCREMENT,
            artist_name TEXT NOT NULL,
            genre TEXT,
            country TEXT,
            image_path TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS songs (
            song_id INTEGER PRIMARY KEY AUTOINCREMENT,
            song_title TEXT NOT NULL,
            artist_id INTEGER,
            album TEXT,
            genre TEXT,
            duration INTEGER,
            release_date TEXT,
            file_path TEXT,
            cover_path TEXT,
            FOREIGN KEY (artist_id) REFERENCES artists(artist_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS playlists (
            playlist_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            playlist_name TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS playlist_songs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            playlist_id INTEGER NOT NULL,
            song_id INTEGER NOT NULL,
            FOREIGN KEY (playlist_id) REFERENCES playlists(playlist_id),
            FOREIGN KEY (song_id) REFERENCES songs(song_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            song_id INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            FOREIGN KEY (song_id) REFERENCES songs(song_id)
        )
    """)

    conn.commit()

    # Seed Admin User if not exists
    cursor.execute("SELECT * FROM users WHERE email = ?", ('admin@example.com',))
    admin = cursor.fetchone()
    if not admin:
        hashed_admin_pw = generate_password_hash('admin123')
        cursor.execute("INSERT INTO users (email, password, display_name) VALUES (?, ?, ?)",
                       ('admin@example.com', hashed_admin_pw, 'Admin User'))

    # Seed Demo User if not exists
    cursor.execute("SELECT * FROM users WHERE email = ?", ('user@example.com',))
    demo_user = cursor.fetchone()
    if not demo_user:
        hashed_user_pw = generate_password_hash('user123')
        cursor.execute("INSERT INTO users (email, password, display_name) VALUES (?, ?, ?)",
                       ('user@example.com', hashed_user_pw, 'Alex Melody'))

    conn.commit()

    # Seed Artists
    seed_artists = [
        ("Yung Kai", "Indie Pop", "China", "static/images/artist.jpeg"),
        ("Ruth B.", "Pop", "Canada", "static/images/artist.jpeg"),
        ("Lady Gaga & Bruno Mars", "Pop Soul", "USA", "static/images/artist.jpeg"),
        ("Maroon 5", "Pop Rock", "USA", "static/images/artist.jpeg"),
        ("Celine Dion", "Pop Classic", "Canada", "static/images/artist.jpeg"),
        ("Olivia Rodrigo", "Pop", "USA", "static/images/artist.jpeg"),
        ("One Direction", "Pop Rock", "UK", "static/images/artist.jpeg"),
        ("R. City", "Reggae Fusion", "US Virgin Islands", "static/images/artist.jpeg"),
        ("The Smiths", "Indie Rock", "UK", "static/images/artist.jpeg"),
        ("The Weeknd", "Synthwave / R&B", "Canada", "static/images/artist.jpeg"),
    ]

    for name, genre, country, img in seed_artists:
        cursor.execute("SELECT artist_id FROM artists WHERE artist_name = ?", (name,))
        if not cursor.fetchone():
            cursor.execute("INSERT INTO artists (artist_name, genre, country, image_path) VALUES (?, ?, ?, ?)",
                           (name, genre, country, img))
    conn.commit()

    # Get artist map
    cursor.execute("SELECT artist_id, artist_name FROM artists")
    artist_map = {row[1]: row[0] for row in cursor.fetchall()}

    # Seed Songs matching the 11 upload files
    seed_songs = [
        ("Blue", artist_map.get("Yung Kai", 1), "Blue Single", "Indie Pop", 215, "2023-01-01", "static/uploads/Blue-Yung-Kai.mp3"),
        ("Dandelions", artist_map.get("Ruth B.", 2), "Safe Haven", "Pop", 233, "2017-05-05", "static/uploads/Dandelions_-_Dandelions_128_kbps.mp3"),
        ("Die With A Smile", artist_map.get("Lady Gaga & Bruno Mars", 3), "Die With A Smile", "Pop Soul", 251, "2024-08-16", "static/uploads/Die_With_A_Smile_-_PagalHits.mp3"),
        ("Memories", artist_map.get("Maroon 5", 4), "JORDI", "Pop", 189, "2019-09-20", "static/uploads/Memories-Bring-Back.mp3"),
        ("My Heart Will Go On", artist_map.get("Celine Dion", 5), "Let's Talk About Love", "Classic", 280, "1997-12-08", "static/uploads/My-Heart-Will-Go-On.mp3"),
        ("happier", artist_map.get("Olivia Rodrigo", 6), "SOUR", "Pop", 173, "2021-05-21", "static/uploads/Olivia_Rodrigo_-_happier_1.mp3"),
        ("drivers license", artist_map.get("Olivia Rodrigo", 6), "SOUR", "Pop", 242, "2021-01-08", "static/uploads/Olivia_Rodrigo_drivers_license_Lyrics.mp3"),
        ("Night Changes", artist_map.get("One Direction", 7), "FOUR", "Pop Rock", 226, "2014-11-14", "static/uploads/One_Direction_-_Night_Changes.mp3"),
        ("Locked Away", artist_map.get("R. City", 8), "What Dreams Are Made Of", "Reggae Fusion", 227, "2015-06-29", "static/uploads/R._City_-_Locked_Away_Lyric_Video_ft._Adam_Levine.mp3"),
        ("There Is a Light That Never Goes Out", artist_map.get("The Smiths", 9), "The Queen Is Dead", "Indie Rock", 244, "1986-06-16", "static/uploads/TheSmiths-ThereIsALightThatNeverGoesOut.mp3"),
        ("Blinding Lights", artist_map.get("The Weeknd", 10), "After Hours", "Synthwave", 200, "2019-11-29", "static/uploads/The_Weeknd_-_Blinding_Lights_Official_Audio.mp3"),
    ]

    for title, artist_id, album, genre, duration, rel_date, file_path in seed_songs:
        cursor.execute("SELECT song_id FROM songs WHERE song_title = ?", (title,))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO songs (song_title, artist_id, album, genre, duration, release_date, file_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (title, artist_id, album, genre, duration, rel_date, file_path))

    conn.commit()

    # Seed initial demo playlist and likes for demo user (user_id = 2)
    cursor.execute("SELECT playlist_id FROM playlists WHERE user_id = 2")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO playlists (user_id, playlist_name) VALUES (2, 'Chill Vibes')", ())
        cursor.execute("INSERT INTO playlists (user_id, playlist_name) VALUES (2, 'Workout Hits')", ())
        conn.commit()
        cursor.execute("SELECT playlist_id FROM playlists WHERE user_id = 2 LIMIT 1")
        pl_row = cursor.fetchone()
        if pl_row:
            pl_id = pl_row[0]
            cursor.execute("INSERT INTO playlist_songs (playlist_id, song_id) VALUES (?, 1)", (pl_id,))
            cursor.execute("INSERT INTO playlist_songs (playlist_id, song_id) VALUES (?, 3)", (pl_id,))
            cursor.execute("INSERT INTO playlist_songs (playlist_id, song_id) VALUES (?, 11)", (pl_id,))

    cursor.execute("SELECT id FROM likes WHERE user_id = 2")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO likes (user_id, song_id) VALUES (2, 1)")
        cursor.execute("INSERT INTO likes (user_id, song_id) VALUES (2, 3)")
        cursor.execute("INSERT INTO likes (user_id, song_id) VALUES (2, 11)")

    conn.commit()
    conn.close()

db_manager = DatabaseManager()
