"""Tests for image analysis and focus scoring."""

import cv2
import numpy as np
import pytest

from app import analyzer


@pytest.mark.parametrize("name", [analyzer.FACE_CASCADE, analyzer.EYE_CASCADE])
def test_bundled_cascades_load(name):
    """The cascade files exist in the installed OpenCV package."""
    assert not analyzer.load_cascade(name).empty()


@pytest.mark.parametrize("extension", [".png", ".jpg"])
def test_decode_image_returns_grayscale(extension):
    """PNG and JPEG bytes decode to a two-dimensional image."""
    data = cv2.imencode(extension, np.zeros((20, 30, 3), np.uint8))[1].tobytes()
    assert analyzer.decode_image(data).shape == (20, 30)


@pytest.mark.parametrize("data", [b"", b"not an image"])
def test_decode_image_rejects_invalid_bytes(data):
    """Empty and undecodable bytes raise ValueError."""
    with pytest.raises(ValueError):
        analyzer.decode_image(data)


def test_decode_image_converts_opencv_errors(monkeypatch):
    """Errors raised by OpenCV become ValueError."""

    def fail(*_args):
        raise cv2.error("bad data")  # pylint: disable=not-callable

    monkeypatch.setattr(analyzer.cv2, "imdecode", fail)
    with pytest.raises(ValueError):
        analyzer.decode_image(b"data")


def test_blank_image_has_no_face(blank_image):
    """The real cascades find nothing in a blank image."""
    assert analyzer.analyze_image(blank_image) == {
        "face_detected": False,
        "eyes_detected": False,
        "eye_count": 0,
        "well_positioned": False,
    }


def mock_detection(monkeypatch, faces, eyes):
    """Make the face and eye detectors return the given boxes."""
    monkeypatch.setattr(analyzer, "detect_faces", lambda image: faces)
    monkeypatch.setattr(analyzer, "detect_eyes", lambda face: eyes)


@pytest.mark.parametrize(
    "eyes, eye_count",
    [
        ([], 0),
        ([(5, 5, 10, 10)], 1),
        ([(5, 5, 10, 10), (35, 5, 10, 10)], 2),
    ],
)
def test_analyze_image_counts_eyes(monkeypatch, blank_image, eyes, eye_count):
    """A centred, large face reports how many eyes were found."""
    mock_detection(monkeypatch, [(25, 25, 50, 50)], eyes)
    assert analyzer.analyze_image(blank_image) == {
        "face_detected": True,
        "eyes_detected": eye_count > 0,
        "eye_count": eye_count,
        "well_positioned": True,
    }


@pytest.mark.parametrize(
    "face, expected",
    [
        ((25, 25, 50, 50), True),
        ((45, 45, 10, 10), False),
        ((0, 25, 30, 30), False),
    ],
)
def test_analyze_image_checks_position(monkeypatch, blank_image, face, expected):
    """Small or off-centre faces are not well positioned (100 px wide image)."""
    mock_detection(monkeypatch, [face], [])
    assert analyzer.analyze_image(blank_image)["well_positioned"] is expected


def test_eyes_are_searched_in_upper_half_of_largest_face(monkeypatch, blank_image):
    """Smaller faces and the lower half of the face are ignored."""
    shapes = []
    monkeypatch.setattr(
        analyzer, "detect_faces", lambda image: [(0, 0, 10, 10), (20, 20, 60, 40)]
    )
    monkeypatch.setattr(
        analyzer, "detect_eyes", lambda face: shapes.append(face.shape) or []
    )
    analyzer.analyze_image(blank_image)
    assert shapes == [(20, 60)]


@pytest.mark.parametrize(
    "eyes, expected",
    [
        ([], 0),
        ([(5, 5, 10, 10)], 1),
        ([(35, 5, 10, 10)], 1),
        ([(5, 5, 10, 10), (35, 5, 10, 10)], 2),
        ([(5, 5, 10, 10), (8, 6, 10, 10)], 1),
        ([(5, 5, 10, 10), (8, 6, 10, 10), (35, 5, 10, 10)], 2),
    ],
)
def test_count_eyes_counts_sides_of_face(eyes, expected):
    """Eyes are counted per side of a 50 px wide face, not per box."""
    assert analyzer.count_eyes(eyes, 50) == expected


@pytest.mark.parametrize(
    "face, expected",
    [
        ((300, 100, 200, 200), True),
        ((340, 100, 120, 120), True),
        ((341, 100, 119, 119), False),
        ((140, 100, 120, 120), True),
        ((139, 100, 120, 120), False),
        ((640, 100, 120, 120), False),
    ],
)
def test_is_well_positioned(face, expected):
    """Faces under 120 px (15% of 800 px) or over 200 px off-centre fail."""
    assert analyzer.is_well_positioned(face, 800) is expected


@pytest.mark.parametrize(
    "face, eye_count, well_positioned, expected",
    [
        (False, 0, False, 0),
        (False, 2, True, 0),
        (True, 0, True, 40),
        (True, 1, True, 70),
        (True, 2, True, 100),
        (True, 3, True, 100),
        (True, 0, False, 20),
        (True, 1, False, 50),
        (True, 2, False, 80),
    ],
)
def test_focus_score(face, eye_count, well_positioned, expected):
    """The score depends on the face, the eyes and the face position."""
    assert analyzer.focus_score(face, eye_count, well_positioned) == expected
