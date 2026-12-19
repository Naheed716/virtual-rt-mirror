import pytest
import requests

import tutor_utils
from tutor_utils import fetch_tutor_answer


class FakeResponse:
    def __init__(self, text, status_error=None):
        self.text = text
        self.status_error = status_error

    def raise_for_status(self):
        if self.status_error:
            raise self.status_error


def test_tutor_request_has_timeout_and_bounds_response(monkeypatch):
    seen = {}

    def fake_get(url, timeout):
        seen["url"] = url
        seen["timeout"] = timeout
        return FakeResponse("x" * (tutor_utils.MAX_ANSWER_CHARACTERS + 20))

    monkeypatch.setattr(tutor_utils.requests, "get", fake_get)

    answer = fetch_tutor_answer("What is a CT simulator?", "Answer simply.")

    assert len(answer) == tutor_utils.MAX_ANSWER_CHARACTERS
    assert seen["timeout"] == (5, 20)
    assert "What%20is%20a%20CT%20simulator" in seen["url"]


def test_tutor_rejects_empty_or_oversized_question_without_network(monkeypatch):
    def unexpected_request(*args, **kwargs):
        raise AssertionError("request must not be sent")

    monkeypatch.setattr(tutor_utils.requests, "get", unexpected_request)

    with pytest.raises(ValueError):
        fetch_tutor_answer(" ", "Answer simply.")
    with pytest.raises(ValueError):
        fetch_tutor_answer("x" * (tutor_utils.MAX_QUESTION_CHARACTERS + 1), "Answer simply.")


def test_tutor_surfaces_http_failures(monkeypatch):
    def failed_request(*args, **kwargs):
        return FakeResponse("", requests.HTTPError("service error"))

    monkeypatch.setattr(tutor_utils.requests, "get", failed_request)

    with pytest.raises(requests.HTTPError):
        fetch_tutor_answer("What is a CT simulator?", "Answer simply.")
