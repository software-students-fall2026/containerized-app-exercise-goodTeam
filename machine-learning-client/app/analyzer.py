"""Face and eye detection using OpenCV Haar cascades, and focus scoring."""

from functools import lru_cache
from pathlib import Path
from threading import Lock

import cv2
import numpy as np

FACE_CASCADE = "haarcascade_frontalface_default.xml"
EYE_CASCADE = "haarcascade_eye.xml"

# A face narrower than this share of the frame means the user is leaning away.
MIN_FACE_WIDTH = 0.15
# A face centre further than this share of the frame width from the middle
# means the user has moved or turned away from the screen.
MAX_CENTER_OFFSET = 0.25
# Points per number of eyes found, and the penalty for a badly placed face.
EYE_SCORES = {0: 40, 1: 70, 2: 100}
POSITION_PENALTY = 20

# Cascades are shared between Flask threads but are not thread-safe.
_cascade_lock = Lock()


@lru_cache(maxsize=None)
def load_cascade(name):
    """Load a cascade file bundled with OpenCV."""
    return cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / name))


def decode_image(data):
    """Decode image bytes to grayscale, raising ValueError if they are invalid."""
    if not data:
        raise ValueError("image is empty")
    try:
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    except cv2.error:  # pylint: disable=catching-non-exception
        raise ValueError("image could not be decoded") from None
    if image is None:
        raise ValueError("image could not be decoded")
    return image


def detect(name, image):
    """Return the (x, y, width, height) boxes a cascade finds in an image."""
    with _cascade_lock:
        boxes = load_cascade(name).detectMultiScale(
            image, scaleFactor=1.1, minNeighbors=5
        )
    return [tuple(int(value) for value in box) for box in boxes]


def detect_faces(image):
    """Return the face boxes in a grayscale image."""
    return detect(FACE_CASCADE, image)


def detect_eyes(face):
    """Return the eye boxes in a grayscale face image."""
    return detect(EYE_CASCADE, face)


def count_eyes(eyes, face_width):
    """Return how many sides of the face (left, right) contain a detected eye.

    Counting sides rather than boxes stops two detections of one eye, or a
    false positive, from counting as a second eye.
    """
    return len({x + width / 2 < face_width / 2 for x, _, width, _ in eyes})


def is_well_positioned(face, image_width):
    """Return whether a face is large enough and near the middle of the frame."""
    left, _, width, _ = face
    offset = abs(left + width / 2 - image_width / 2)
    return (
        width >= MIN_FACE_WIDTH * image_width
        and offset <= MAX_CENTER_OFFSET * image_width
    )


def analyze_image(data):
    """Return the face and eye detections for image bytes."""
    image = decode_image(data)
    faces = detect_faces(image)
    if not faces:
        return {
            "face_detected": False,
            "eyes_detected": False,
            "eye_count": 0,
            "well_positioned": False,
        }

    # The largest face is most likely the user. Eyes are in its upper half, so
    # skipping the rest avoids mistaking a mouth or nostrils for eyes.
    face = max(faces, key=lambda box: box[2] * box[3])
    left, top, width, height = face
    upper_face = image[top : top + height // 2, left : left + width]
    eye_count = count_eyes(detect_eyes(upper_face), width)
    return {
        "face_detected": True,
        "eyes_detected": eye_count > 0,
        "eye_count": eye_count,
        "well_positioned": is_well_positioned(face, image.shape[1]),
    }


def focus_score(face, eye_count, well_positioned):
    """Return a 0-100 focus score.

    No face scores 0. Otherwise the score is 40, 70 or 100 for zero, one or two
    eyes, minus 20 if the face is too small or too far off-centre.
    """
    if not face:
        return 0
    score = EYE_SCORES[min(eye_count, 2)]
    return score if well_positioned else score - POSITION_PENALTY
