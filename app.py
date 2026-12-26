
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from style_transfer import run_style_transfer
import sqlite3
import os
import uuid
from datetime import datetime

app = Flask(__name__)

app.secret_key = "ai_artify_development_secret_change_later"

UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
OUTPUT_FOLDER = os.path.join(app.root_path, "static", "outputs")
DATABASE = os.path.join(app.root_path, "artify.db")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


# DATABASE CONNECTION
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE DATABASE TABLES
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS artworks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            content_file TEXT NOT NULL,
            style_file TEXT NOT NULL,
            output_file TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()


init_db()


# LOGIN REQUIRED DECORATOR
def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.")
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


# HOME PAGE
@app.route("/")
def home():
    return render_template(
        "index.html",
        content_file=None,
        style_file=None,
        output_file=None
    )


# LOGIN AND SIGNUP
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        action = request.form.get("action")
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db()

        if action == "signup":

            username = request.form.get("username", "").strip()

            if not username or not email or not password:
                flash("Please fill all fields.")
                conn.close()
                return redirect(url_for("login"))

            if len(password) < 8:
                flash("Password must contain at least 8 characters.")
                conn.close()
                return redirect(url_for("login"))

            try:
                cursor = conn.execute(
                    "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                    (username, email, generate_password_hash(password))
                )
                conn.commit()

                session["user_id"] = cursor.lastrowid
                session["username"] = username

                conn.close()
                return redirect(url_for("home"))

            except sqlite3.IntegrityError:
                flash("Email already registered.")
                conn.close()
                return redirect(url_for("login"))

        elif action == "login":

            user = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()

            conn.close()

            if user and check_password_hash(user["password"], password):
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                return redirect(url_for("home"))

            flash("Invalid email or password.")
            return redirect(url_for("login"))

        conn.close()

    return render_template("login.html")


# LOGOUT
@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have logged out successfully.")
    return redirect(url_for("login"))


# IMAGE UPLOAD AND ART GENERATION
@app.route("/upload", methods=["POST"])
@login_required
def upload():

    content_image = request.files["content_image"]
    style_image = request.files["style_image"]

    if not content_image.filename or not style_image.filename:
        flash("Please select both images.")
        return redirect(url_for("home"))

    content_name = uuid.uuid4().hex + "_" + secure_filename(content_image.filename)
    style_name = uuid.uuid4().hex + "_" + secure_filename(style_image.filename)

    content_path = os.path.join(UPLOAD_FOLDER, content_name)
    style_path = os.path.join(UPLOAD_FOLDER, style_name)

    content_image.save(content_path)
    style_image.save(style_path)

    output_name = uuid.uuid4().hex + ".png"
    output_path = os.path.join(OUTPUT_FOLDER, output_name)

    alpha = float(request.form.get("alpha", 1.0))

    run_style_transfer(
        content_path,
        style_path,
        output_path,
        alpha
    )

    conn = get_db()

    conn.execute("""
        INSERT INTO artworks
        (user_id, content_file, style_file, output_file, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        session["user_id"],
        content_name,
        style_name,
        output_name,
        datetime.now().strftime("%d-%m-%Y %I:%M %p")
    ))

    conn.commit()
    conn.close()

    return render_template(
        "index.html",
        content_file=content_name,
        style_file=style_name,
        output_file=output_name
    )


# ARTWORK HISTORY
@app.route("/history")
@login_required
def history():

    conn = get_db()

    artworks = conn.execute("""
        SELECT * FROM artworks
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template("history.html", artworks=artworks)

# DELETE SINGLE ARTWORK
@app.route("/delete_artwork/<int:artwork_id>", methods=["POST"])
@login_required
def delete_artwork(artwork_id):

    conn = get_db()

    # Check that artwork belongs to the logged-in user
    artwork = conn.execute("""
        SELECT * FROM artworks
        WHERE id = ? AND user_id = ?
    """, (artwork_id, session["user_id"])).fetchone()

    if artwork is None:
        conn.close()
        flash("Artwork not found.")
        return redirect(url_for("history"))

    # Delete database record
    conn.execute("""
        DELETE FROM artworks
        WHERE id = ? AND user_id = ?
    """, (artwork_id, session["user_id"]))

    conn.commit()
    conn.close()

    # Delete related image files
    for folder, filename in [
        (UPLOAD_FOLDER, artwork["content_file"]),
        (UPLOAD_FOLDER, artwork["style_file"]),
        (OUTPUT_FOLDER, artwork["output_file"])
    ]:
        safe_name = os.path.basename(filename)
        file_path = os.path.join(folder, safe_name)

        if os.path.isfile(file_path):
            os.remove(file_path)

    flash("Artwork deleted successfully! 🗑")
    return redirect(url_for("history"))


# CLEAR ALL ARTWORK HISTORY
@app.route("/clear_history", methods=["POST"])
@login_required
def clear_history():

    conn = get_db()

    # Get only the logged-in user's artworks
    artworks = conn.execute("""
        SELECT * FROM artworks
        WHERE user_id = ?
    """, (session["user_id"],)).fetchall()

    # Delete only this user's database records
    conn.execute("""
        DELETE FROM artworks
        WHERE user_id = ?
    """, (session["user_id"],))

    conn.commit()
    conn.close()

    # Delete related image files
    for artwork in artworks:

        for folder, filename in [
            (UPLOAD_FOLDER, artwork["content_file"]),
            (UPLOAD_FOLDER, artwork["style_file"]),
            (OUTPUT_FOLDER, artwork["output_file"])
        ]:
            safe_name = os.path.basename(filename)
            file_path = os.path.join(folder, safe_name)

            if os.path.isfile(file_path):
                os.remove(file_path)

    flash("All your artwork history has been cleared! 🗑")
    return redirect(url_for("history"))

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=False,
        threaded=True
    )
