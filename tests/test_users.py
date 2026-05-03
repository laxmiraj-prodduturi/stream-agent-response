"""Tests for the /users endpoints."""

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


class TestRegisterUser:
    def test_creates_user(self, client):
        resp = client.post("/users/", json={"name": "Alice", "age": 30})
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Alice"
        assert data["age"] == 30

    def test_trims_whitespace_from_name(self, client):
        resp = client.post("/users/", json={"name": "  Bob  ", "age": 25})
        assert resp.status_code == 201
        assert resp.json()["name"] == "Bob"

    def test_rejects_blank_name(self, client):
        resp = client.post("/users/", json={"name": "   ", "age": 25})
        assert resp.status_code == 422

    def test_rejects_negative_age(self, client):
        resp = client.post("/users/", json={"name": "Carol", "age": -1})
        assert resp.status_code == 422

    def test_rejects_age_over_150(self, client):
        resp = client.post("/users/", json={"name": "Carol", "age": 200})
        assert resp.status_code == 422

    def test_rejects_missing_name(self, client):
        resp = client.post("/users/", json={"age": 30})
        assert resp.status_code == 422


class TestGetUser:
    def test_returns_user(self, client):
        resp = client.get("/users/1")
        assert resp.status_code == 200
        data = resp.json()
        assert "name" in data
        assert "age" in data

    def test_rejects_zero_id(self, client):
        resp = client.get("/users/0")
        assert resp.status_code == 404

    def test_rejects_negative_id(self, client):
        resp = client.get("/users/-5")
        assert resp.status_code == 404
