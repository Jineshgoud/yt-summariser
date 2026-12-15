"""Video id parsing: every URL shape we claim to support, and the rejects."""

from __future__ import annotations

import pytest

from ytsum.errors import BadInputError
from ytsum.video import extract_video_id

VALID = {
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ": "dQw4w9WgXcQ",
    "https://youtube.com/watch?v=dQw4w9WgXcQ&t=42s": "dQw4w9WgXcQ",
    "http://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ": "dQw4w9WgXcQ",
    "https://music.youtube.com/watch?v=dQw4w9WgXcQ": "dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ": "dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ?t=30": "dQw4w9WgXcQ",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ": "dQw4w9WgXcQ",
    "https://www.youtube.com/embed/dQw4w9WgXcQ?start=5": "dQw4w9WgXcQ",
    "https://www.youtube.com/live/dQw4w9WgXcQ": "dQw4w9WgXcQ",
    "https://www.youtube.com/v/dQw4w9WgXcQ": "dQw4w9WgXcQ",
    "  dQw4w9WgXcQ  ": "dQw4w9WgXcQ",
    "youtube.com/watch?v=dQw4w9WgXcQ": "dQw4w9WgXcQ",
    "youtu.be/dQw4w9WgXcQ": "dQw4w9WgXcQ",
}

INVALID = [
    "",
    "   ",
    "https://vimeo.com/123456789",
    "https://www.youtube.com/watch?v=short",
    "https://www.youtube.com/watch",
    "https://www.youtube.com/channel/UC1234567890",
    "https://youtu.be/dQw4w9WgXc",
    "ftp://youtube.com/watch?v=dQw4w9WgXcQ",
    "not a url at all",
    "https://evil.example/watch?v=dQw4w9WgXcQ",
]


@pytest.mark.parametrize("url,expected", sorted(VALID.items()))
def test_valid_urls(url, expected):
    assert extract_video_id(url) == expected


@pytest.mark.parametrize("url", INVALID)
def test_invalid_inputs_raise_bad_input(url):
    with pytest.raises(BadInputError):
        extract_video_id(url)


def test_bad_input_exit_code():
    assert BadInputError.exit_code == 1
