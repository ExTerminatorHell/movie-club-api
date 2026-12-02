import pytest
from fastapi.testclient import TestClient

from app.main import app, reset_db

client = TestClient(app)


@pytest.fixture(autouse=True)
def run_before_each_test():
    reset_db()


def test_health_check():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_get_initial_movies():
    res = client.get("/movies")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 3
    assert data[0]["title"] == "Начало (Inception)"


def test_add_movie_and_prevent_duplicate():
    payload = {
        "title": "Матрица",
        "year": 1999,
        "genre": "Фантастика / Боевик",
        "description": "Хакер Нео узнаёт правду о реальности.",
    }
    res = client.post("/movies", json=payload)
    assert res.status_code == 201
    created = res.json()
    assert created["id"] == 4
    assert created["votes"] == 0

    dup = client.post("/movies", json=payload)
    assert dup.status_code == 409


def test_vote_for_movie_and_prevent_double_voting():
    res = client.post("/movies/3/vote", json={"voter_name": "Елена"})
    assert res.status_code == 200
    assert res.json()["votes"] == 1
    assert "Елена" in res.json()["voters"]

    dup_vote = client.post("/movies/3/vote", json={"voter_name": "елена"})
    assert dup_vote.status_code == 400


def test_winner_and_tie_detection():
    res = client.get("/movies/winner")
    assert res.status_code == 200
    assert res.json()["max_votes"] == 2
    assert res.json()["is_tie"] is False

    client.post("/movies/2/vote", json={"voter_name": "Ольга"})
    tie_res = client.get("/movies/winner")
    assert tie_res.json()["max_votes"] == 2
    assert tie_res.json()["is_tie"] is True
    assert len(tie_res.json()["winners"]) == 2


def test_delete_movie():
    res = client.delete("/movies/3")
    assert res.status_code == 204

    not_found = client.delete("/movies/3")
    assert not_found.status_code == 404