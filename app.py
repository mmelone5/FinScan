from base64 import b64encode
from io import BytesIO
import os
from secrets import compare_digest, token_hex

from flask import Flask, abort, redirect, render_template, request, session, url_for
from mysql.connector import Error, IntegrityError, errorcode
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.security import check_password_hash, generate_password_hash

import database
from predictor import predict_fish
from fish_data import FISH_SPECIES

app = Flask(__name__)
app.secret_key = os.getenv("FINSCAN_SECRET_KEY") or token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


@app.before_request
def protect_pages():
    # if user isn't logged in and they try to go to any page, redirect them to login"
    if request.endpoint in {"main", "fish_log", "logout"} and "user_id" not in session:
        return redirect(url_for("login"))
    if request.method == "POST" and request.endpoint in {"login", "logout"}:
        token = session.get("csrf_token")
        submitted = request.form.get("csrf_token", "").encode("utf-8")
        if not token or not compare_digest(token.encode("ascii"), submitted):
            abort(400)


# define pages
@app.route("/", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("main"))

    session.setdefault("csrf_token", token_hex(32))
    if request.method == "GET":
        return render_template("login.html")

    # check if email and password are valid
    action = request.form.get("action")
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not (email and len(email) <= 100 and 0 < len(password) <= 128):
        return render_template("login.html", error="Enter a valid email and password"), 400

    try:
        #meet username, email password length requirement
        if action == "register":
            username = request.form.get("username", "").strip()
            if not (1 <= len(username) <= 50 and "@" in email and len(password) >= 8):
                return render_template(
                    "login.html", error="Enter a username, an email, and a password of at least 8 characters"
                ), 400
            user_id = database.create_user(username, email, generate_password_hash(password))
            #handles incorrect username or password
        elif action == "login":
            user = database.find_user(email)
            if user is None or not check_password_hash(user[1], password):
                return render_template("login.html", error="Incorrect email or password"), 401
            user_id = user[0]
        else:
            abort(400)
            #database errors and user already taken
    except Error as exc:
        if isinstance(exc, IntegrityError) and exc.errno == errorcode.ER_DUP_ENTRY:
            return render_template("login.html", error="Username or email is already taken"), 409
        app.logger.exception("Account database request failed")
        return render_template("login.html", error="Could not connect to the account database"), 503

    session.clear()
    session["user_id"] = user_id
    session["csrf_token"] = token_hex(32)
    return redirect(url_for("main"))


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/main", methods=["GET", "POST"])
def main():
    preview = None
    error = None
    prediction = None
    if request.method == "POST":
        uploaded = request.files.get("image")
        if not uploaded or not uploaded.filename:
            error = "Please choose an image file"
        else:
            try:
                with Image.open(uploaded.stream) as image:
                    # crop image
                    image = ImageOps.exif_transpose(image)
                    cropped = ImageOps.fit(
                        image.convert("RGB"), (250, 250),
                        method=Image.Resampling.LANCZOS,
                    )
                    output = BytesIO()
                    cropped.save(output, format="PNG")
                    preview = b64encode(output.getvalue()).decode("ascii")
                    #error handlers
                    try:
                        prediction = predict_fish(image)
                    except Exception:
                        app.logger.exception("Fish prediction failed")
                        error = "Image uploaded but prediction failed"
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
                error = "Unable to open that image. Try a JPEG, PNG, or GIF file"
    species = FISH_SPECIES.get(prediction["label"]) if prediction else None
    return render_template(
        "main.html", preview=preview, error=error,
        prediction=prediction, species=species,
    )

@app.route("/log")
def fish_log():
    return render_template("log.html")

if __name__ == "__main__":
    app.run(debug=True)
