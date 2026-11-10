from base64 import b64encode
from io import BytesIO

from flask import Flask, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError

from predictor import predict_fish
from fish_data import FISH_SPECIES

app = Flask(__name__)
# define pages
@app.route("/")
def login():
    return render_template("login.html")

@app.route("/main", methods=["GET", "POST"])
def main():
    preview = None
    error = None
    prediction = None
    if request.method == "POST":
        uploaded = request.files.get("image")
        if not uploaded or not uploaded.filename:
            error = "Please choose an image file."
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
                error = "Unable to open that image. Try a JPEG, PNG, or GIF file."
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
