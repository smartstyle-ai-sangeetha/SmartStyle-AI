
import os
import sqlite3
import uuid
import colorsys

from collections import Counter
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, send_from_directory
)
from PIL import Image
from werkzeug.security import (
    generate_password_hash, check_password_hash
)
from werkzeug.utils import secure_filename
from colour_transform import transform_outfit_colour


# ==========================================
# SMARTSTYLE AI CONFIGURATION
# ==========================================

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_FOLDER = os.path.join(BASE_DIR, "database")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
OUTFIT_IMAGE_FOLDER = os.path.join(
    BASE_DIR, "static", "images", "outfits"
)

os.makedirs(DATABASE_FOLDER, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTFIT_IMAGE_FOLDER, exist_ok=True)

DATABASE = os.path.join(DATABASE_FOLDER, "users.db")

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SMARTSTYLE_SECRET", "smartstyle-ai-local-secret-key"
)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

COLOUR_COMPATIBILITY = {
    "Red": ["White", "Black", "Navy Blue", "Beige"],
    "Blue": ["White", "Black", "Grey", "Cream"],
    "Green": ["White", "Beige", "Black", "Brown"],
    "Pink": ["White", "Grey", "Navy Blue", "Cream"],
    "Black": ["White", "Beige", "Grey", "Red"],
    "White": ["Navy Blue", "Black", "Brown", "Pink"],
    "Yellow": ["White", "Navy Blue", "Black", "Grey"],
    "Purple": ["White", "Black", "Grey", "Pink"],
    "Orange": ["White", "Navy Blue", "Black", "Cream"],
    "Brown": ["White", "Cream", "Blue", "Beige"],
    "Navy Blue": ["White", "Cream", "Grey", "Pink"],
    "Grey": ["White", "Black", "Pink", "Navy Blue"],
    "Beige": ["White", "Brown", "Black", "Green"],
    "Cream": ["Brown", "Navy Blue", "Black"]
}


# ==========================================
# DATABASE
# ==========================================

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    conn = get_db()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS preferences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                favourite_colour TEXT,
                preferred_style TEXT,
                preferred_occasion TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                rating INTEGER,
                message TEXT
            )
        """)

        conn.commit()

    finally:
        conn.close()


# ==========================================
# COLOUR ANALYSIS
# ==========================================

def rgb_to_hex(rgb):
    return "#{:02X}{:02X}{:02X}".format(
        int(rgb[0]), int(rgb[1]), int(rgb[2])
    )


def colour_name_from_rgb(rgb):
    r, g, b = [value / 255.0 for value in rgb]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)

    if v < 0.18:
        return "Black"

    if s < 0.12:
        if v > 0.88:
            return "White"
        if v > 0.62:
            return "Grey"
        return "Brown"

    hue = h * 360

    if hue < 15 or hue >= 345:
        return "Red"
    if hue < 40:
        return "Orange"
    if hue < 70:
        return "Yellow"
    if hue < 165:
        return "Green"
    if hue < 255:
        return "Blue"
    if hue < 290:
        return "Purple"

    return "Pink"


def analyse_image(image_path):
    with Image.open(image_path) as source:
        image = source.convert("RGB")
        image.thumbnail((150, 150))

        quantized = image.quantize(colors=8)
        palette = quantized.getpalette()
        counts = quantized.getcolors() or []

        if not counts or palette is None:
            dominant_rgb = image.resize((1, 1)).getpixel((0, 0))
        else:
            _, palette_index = max(counts)
            start = palette_index * 3
            dominant_rgb = tuple(palette[start:start + 3])

    dominant_name = colour_name_from_rgb(dominant_rgb)
    dominant_hex = rgb_to_hex(dominant_rgb)

    compatible = COLOUR_COMPATIBILITY.get(
        dominant_name, ["White", "Black", "Beige"]
    )

    colour_hexes = {
        "White": "#FFFFFF",
        "Black": "#000000",
        "Navy Blue": "#000080",
        "Grey": "#808080",
        "Cream": "#FFFDD0",
        "Beige": "#F5F5DC",
        "Brown": "#8B4513",
        "Pink": "#FFC0CB",
        "Red": "#FF0000",
        "Blue": "#0000FF",
        "Green": "#008000",
        "Yellow": "#FFFF00",
        "Purple": "#800080",
        "Orange": "#FFA500"
    }

    compatible_hexes = [
        colour_hexes.get(colour, "#CCCCCC")
        for colour in compatible
    ]

    return (
        dominant_name,
        dominant_hex,
        compatible,
        compatible_hexes
    )


# ==========================================
# COMMON HELPERS
# ==========================================

def current_username():
    return session.get("username")


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# ==========================================
# HOME
# ==========================================

@app.route("/")
def home():
    return render_template("index.html")


# ==========================================
# REGISTER
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Please fill in all fields.")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must contain at least 6 characters.")
            return render_template("register.html")

        hashed_password = generate_password_hash(password)

        conn = get_db()

        try:
            conn.execute(
                """
                INSERT INTO users (username, email, password)
                VALUES (?, ?, ?)
                """,
                (username, email, hashed_password)
            )

            conn.commit()
            flash("Registration successful! Please login.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("Username or email already exists.")

        finally:
            conn.close()

    return render_template("register.html")


# ==========================================
# LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        login_value = (
            request.form.get("username")
            or request.form.get("email")
            or request.form.get("login")
            or ""
        ).strip()

        password = request.form.get("password", "")

        if not login_value or not password:
            flash("Please enter username/email and password.")
            return redirect(url_for("login"))

        conn = get_db()

        try:
            user = conn.execute(
                """
                SELECT * FROM users
                WHERE LOWER(username) = LOWER(?)
                OR LOWER(email) = LOWER(?)
                """,
                (login_value, login_value)
            ).fetchone()

        finally:
            conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["username"] = user["username"]
            flash("Login successful!")
            return redirect(url_for("dashboard"))

        flash("Invalid username/email or password.")

    return render_template("login.html")


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/dashboard")
def dashboard():

    if not current_username():
        return redirect(url_for("login"))

    return render_template(
        "dashboard.html",
        username=current_username(),
        image_file=session.get("image_file"),
        dominant_color=session.get("dominant_color"),
        dominant_color_hex=session.get("dominant_color_hex"),
        compatible_colors=session.get("compatible_colors"),
        compatible_hex=session.get("compatible_hex"),
        recommendation_image=session.get("recommendation_image"),
        style_recommendation=session.get("style_recommendation"),
        selected_occasion=session.get("selected_occasion"),
        selected_weather=session.get("selected_weather"),
        selected_style=session.get("selected_style"),
        transformed_image=session.get("transformed_image"),
        transformed_colour=session.get("transformed_colour"),
        saved_favourite_colour=session.get("saved_favourite_colour")
    )


# ==========================================
# IMAGE UPLOAD
# ==========================================

@app.route("/upload", methods=["POST"])
def upload():

    if not current_username():
        return redirect(url_for("login"))

    if "outfit" not in request.files:
        flash("Please select an outfit image.")
        return redirect(url_for("dashboard"))

    file = request.files["outfit"]

    if not file or file.filename == "":
        flash("No image selected.")
        return redirect(url_for("dashboard"))

    if not allowed_file(file.filename):
        flash("Please upload PNG, JPG, JPEG or WEBP image.")
        return redirect(url_for("dashboard"))

    try:
        safe_name = secure_filename(file.filename)
        extension = safe_name.rsplit(".", 1)[1].lower()
        filename = uuid.uuid4().hex + "." + extension

        file_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(file_path)

        (
            dominant_name,
            dominant_hex,
            compatible,
            compatible_hexes
        ) = analyse_image(file_path)

        session["image_file"] = filename
        session["dominant_color"] = dominant_name
        session["dominant_color_hex"] = dominant_hex
        session["compatible_colors"] = compatible
        session["compatible_hex"] = compatible_hexes
        session.pop("transformed_image", None)

        flash("Outfit uploaded and analysed successfully!")

    except Exception as error:
        print("UPLOAD ERROR:", error)
        flash("Image upload or analysis failed.")

    return redirect(url_for("dashboard"))


@app.route("/uploads/<filename>")
def uploaded_file(filename):

    if not current_username():
        return redirect(url_for("login"))

    return send_from_directory(UPLOAD_FOLDER, filename)


# ==========================================
# STYLE RECOMMENDATION
# ==========================================

@app.route(
    "/style-recommendation",
    methods=["POST"],
    endpoint="style_recommendation"
)
@app.route("/recommend", methods=["POST"])
def recommend():

    if not current_username():
        return redirect(url_for("login"))

    conn = get_db()

    try:
        saved = conn.execute(
            """
            SELECT favourite_colour, preferred_style, preferred_occasion
            FROM preferences
            WHERE username = ?
            """,
            (current_username(),)
        ).fetchone()

    finally:
        conn.close()

    weather = request.form.get("weather", "Normal").strip().title()
    form_occasion = request.form.get("occasion", "").strip().title()
    form_style = request.form.get("style", "").strip().title()

    if saved:
        occasion = (
            saved["preferred_occasion"] or form_occasion or "College"
        ).title()

        style = (
            saved["preferred_style"] or form_style or "Casual"
        ).title()

        favourite_colour = saved["favourite_colour"] or "Blue"

    else:
        occasion = form_occasion or "College"
        style = form_style or "Casual"
        favourite_colour = "Blue"

    occasion_tips = {
        "College": "Choose comfortable everyday outfits.",
        "Office": "Choose neat professional outfit combinations.",
        "Party": "Try stylish outfits suitable for the event.",
        "Wedding": "Explore elegant traditional or formal combinations."
    }

    weather_tips = {
        "Sunny": "Prefer light and breathable clothing.",
        "Rainy": "Choose comfortable clothes suitable for rainy weather.",
        "Cold": "Try layering with jackets or sweaters.",
        "Normal": "Choose clothing suitable for the occasion."
    }

    style_tips = {
        "Casual": "Try casual shirts, jeans and comfortable footwear.",
        "Formal": "Try formal shirts, trousers and neat footwear.",
        "Traditional": "Explore traditional outfit combinations.",
        "Western": "Try modern western outfit combinations."
    }

    occasion_images = {
        "College": "college.jpg",
        "Office": "office.jpg",
        "Party": "party.jpg",
        "Wedding": "wedding.jpg"
    }

    if (
        occasion not in occasion_tips
        or weather not in weather_tips
        or style not in style_tips
    ):
        flash("Please select valid occasion, weather and style.")
        return redirect(url_for("dashboard"))

    compatible = COLOUR_COMPATIBILITY.get(
        favourite_colour, ["White", "Black", "Beige"]
    )

    recommendation = (
        occasion_tips[occasion] + " "
        + weather_tips[weather] + " "
        + style_tips[style]
        + " Your favourite colour is " + favourite_colour
        + ". Colours that may complement it: "
        + ", ".join(compatible) + "."
    )

    session["style_recommendation"] = recommendation
    session["selected_occasion"] = occasion
    session["selected_weather"] = weather
    session["selected_style"] = style
    session["saved_favourite_colour"] = favourite_colour

    image_filename = occasion_images[occasion]
    image_path = os.path.join(OUTFIT_IMAGE_FOLDER, image_filename)

    if os.path.isfile(image_path):
        session["recommendation_image"] = (
            "images/outfits/" + image_filename
        )
    else:
        session["recommendation_image"] = None
        flash("Recommendation image is missing. Check static/images/outfits.")

    return redirect(url_for("dashboard"))


# ==========================================
# PREFERENCES
# ==========================================

@app.route("/preferences")
def preferences():

    if not current_username():
        return redirect(url_for("login"))

    conn = get_db()

    try:
        saved = conn.execute(
            "SELECT * FROM preferences WHERE username = ?",
            (current_username(),)
        ).fetchone()

    finally:
        conn.close()

    return render_template(
        "preferences.html",
        preferences=saved,
        saved_preferences=saved
    )


@app.route("/save-preferences", methods=["POST"])
def save_preferences():

    if not current_username():
        return redirect(url_for("login"))

    favourite_colour = request.form.get(
        "favourite_colour", "Blue"
    ).strip()

    preferred_style = (
        request.form.get("preferred_style")
        or request.form.get("style", "Casual")
    ).strip()

    preferred_occasion = (
        request.form.get("preferred_occasion")
        or request.form.get("occasion", "College")
    ).strip()

    conn = get_db()

    try:
        conn.execute(
            """
            INSERT INTO preferences
                (username, favourite_colour, preferred_style, preferred_occasion)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                favourite_colour = excluded.favourite_colour,
                preferred_style = excluded.preferred_style,
                preferred_occasion = excluded.preferred_occasion
            """,
            (
                current_username(),
                favourite_colour,
                preferred_style,
                preferred_occasion
            )
        )

        conn.commit()
        flash("Preferences saved successfully!")

    except sqlite3.Error as error:
        print("PREFERENCE ERROR:", error)
        flash("Unable to save preferences.")

    finally:
        conn.close()

    return redirect(url_for("dashboard"))


# ==========================================
# CONTEXT AWARENESS
# ==========================================

@app.route("/context", methods=["GET", "POST"])
def context():

    if not current_username():
        return redirect(url_for("login"))

    if request.method == "POST":
        session["context_weather"] = request.form.get(
            "weather", "Normal"
        )
        session["context_occasion"] = request.form.get(
            "occasion", "College"
        )
        session["context_style"] = request.form.get(
            "style", "Casual"
        )

        flash("Context updated!")
        return redirect(url_for("dashboard"))

    return render_template("context.html")


# ==========================================
# FEEDBACK
# ==========================================

@app.route("/feedback", methods=["GET", "POST"])
def feedback():

    if not current_username():
        return redirect(url_for("login"))

    if request.method == "POST":
        rating = request.form.get("rating", type=int)
        message = request.form.get("message", "").strip()

        if rating is None or rating < 1 or rating > 5:
            flash("Please select a rating from 1 to 5.")
            return redirect(url_for("feedback"))

        conn = get_db()

        try:
            conn.execute(
                """
                INSERT INTO feedback (username, rating, message)
                VALUES (?, ?, ?)
                """,
                (current_username(), rating, message)
            )

            conn.commit()
            flash("Thank you for your feedback!")
            return redirect(url_for("feedback_history"))

        finally:
            conn.close()

    return render_template("feedback.html")


@app.route("/feedback-history")
@app.route("/feedback_history")
def feedback_history():

    if not current_username():
        return redirect(url_for("login"))

    conn = get_db()

    try:
        rows = conn.execute(
            """
            SELECT * FROM feedback
            WHERE username = ?
            ORDER BY id DESC
            """,
            (current_username(),)
        ).fetchall()

    finally:
        conn.close()

    try:
        return render_template(
            "feedback_history.html",
            feedbacks=rows,
            feedback=rows
        )

    except Exception:
        return render_template(
            "my_feedback.html",
            feedbacks=rows,
            feedback=rows
        )


# ==========================================
# OUTFIT COLOUR TRANSFORMATION
# ==========================================

@app.route("/transform-colour", methods=["POST"])
@app.route("/transform-color", methods=["POST"])
def transform_colour():

    if not current_username():
        return redirect(url_for("login"))

    original = session.get("image_file")

    selected_colour = (
        request.form.get("selected_colour")
        or request.form.get("colour")
        or ""
    ).strip()

    if not original or not selected_colour:
        flash("Upload an outfit and choose a colour first.")
        return redirect(url_for("dashboard"))

    input_path = os.path.join(UPLOAD_FOLDER, original)

    if not os.path.isfile(input_path):
        flash("Original outfit image not found.")
        return redirect(url_for("dashboard"))

    output_filename = "transformed_" + uuid.uuid4().hex + ".jpg"
    output_path = os.path.join(UPLOAD_FOLDER, output_filename)

    try:
        transform_outfit_colour(
            input_path,
            selected_colour,
            output_path
        )

        if not os.path.isfile(output_path):
            raise FileNotFoundError("Transformed image was not created.")

        session["transformed_image"] = output_filename
        session["transformed_colour"] = selected_colour

        flash("Outfit colour transformed successfully!")

    except Exception as error:
        print("COLOUR TRANSFORM ERROR:", error)
        flash("Unable to transform outfit colour.")

    return redirect(url_for("dashboard"))


@app.route("/transformed/<filename>")
def transformed_file(filename):

    if not current_username():
        return redirect(url_for("login"))

    return send_from_directory(UPLOAD_FOLDER, filename)


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()
    flash("You have been logged out.")

    return redirect(url_for("home"))


# ==========================================
# FILE SIZE ERROR
# ==========================================

@app.errorhandler(413)
def file_too_large(error):

    flash("Image is too large. Maximum upload size is 10 MB.")
    return redirect(url_for("dashboard"))


# ==========================================
# START APPLICATION
# ==========================================

create_tables()

if __name__ == "__main__":
    app.run(debug=True, port=5002)
