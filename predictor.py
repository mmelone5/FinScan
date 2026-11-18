from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


@lru_cache(maxsize=1)
def load_classifier():
    # Import and load on the first upload, keep loaded for more preditions
    print(" Importing TensorFlow...", flush=True)
    from tensorflow.keras.models import load_model

    model_dir = Path(__file__).resolve().parent / "model"
    print("Loading TF model...", flush=True)
    model = load_model(model_dir / "keras_model.h5", compile=False)
    print("TF model loaded. Reading labels...", flush=True)
    labels = []
    for line in (model_dir / "labels.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            index, label = line.strip().split(maxsplit=1)
            if int(index) != len(labels):
                raise ValueError("")
            labels.append(label)
    if model.input_shape[1:] != (224, 224, 3) or model.output_shape[-1] != len(labels):
        raise ValueError("")
    return model, labels


def predict_fish(image):
    model, labels = load_classifier()
    # Teachable Machine formatting
    resized = ImageOps.fit(
        image.convert("RGB"), (224, 224), method=Image.Resampling.LANCZOS,
    )
    pixels = np.asarray(resized, dtype=np.float32) / 127.5 - 1.0
    print("Identifying fish...", flush=True)
    scores = np.asarray(model(pixels[np.newaxis, ...], training=False))[0]
    if scores.shape != (len(labels),) or not np.isfinite(scores).all():
        raise ValueError("")
    index = int(np.argmax(scores))
    print(f"Fish identified: {labels[index]} ({float(scores[index]) * 100:.2f}%)", flush=True)
    return {"label": labels[index], "confidence": float(scores[index]) * 100}
