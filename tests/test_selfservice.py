import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from veille_ao import web
from veille_ao.__main__ import run
from veille_ao.boamp import Notice
from veille_ao.onboarding import ProfileBuilderAgent, parse_departements
from veille_ao.subscribers import SubscriberStore


class FakeBuilderMessages:
    def create(self, **kw):
        text = json.dumps({"nom": "BE solaire", "metier": "Études photovoltaïques.",
                           "mots_cles": ["photovolta", " ", "ombrière"], "exclusions": ["nettoyage"]})
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=text)])


def fake_builder():
    return ProfileBuilderAgent(client=SimpleNamespace(messages=FakeBuilderMessages()), model="m")


def test_parse_departements():
    assert parse_departements("31, 34 et 2a, 31, 974") == ["31", "34", "2A", "974"]
    assert parse_departements("") == []


def test_builder_cleans_output():
    p = fake_builder().build("Bureau d'études photovoltaïque", "x@y.fr", ["31"])
    assert p.mots_cles == ["photovolta", "ombrière"] and p.departements == ["31"]


def test_lifecycle(tmp_path):
    s = SubscriberStore(tmp_path / "db")
    sub = s.create(fake_builder().build("desc", "x@y.fr", []))
    assert s.deliverable() == []  # email non confirmé
    s.confirm(sub.token, today=date(2026, 12, 1))
    assert [x.id for x in s.deliverable(date(2026, 12, 15))] == [sub.id]
    assert s.deliverable(date(2026, 12, 16)) == []  # essai expiré
    s.mark_paid(sub.id, "cus_1")
    assert len(s.deliverable(date(2027, 6, 1))) == 1
    s.cancel_by_customer("cus_1")
    assert s.deliverable() == []


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "https://veille.test")
    monkeypatch.setenv("STRIPE_PAYMENT_LINK", "https://buy.stripe.com/test_x")
    for k in ("SMTP_HOST", "STRIPE_WEBHOOK_SECRET"):
        monkeypatch.delenv(k, raising=False)
    web._state.clear()
    web._state["store"] = SubscriberStore(tmp_path / "db")
    web._state["builder"] = fake_builder()
    web._hits.clear()
    return TestClient(web.app)


def test_web_signup_confirm_pay_unsubscribe(client):
    assert "Essai gratuit" in client.get("/").text
    r = client.post("/inscription", data={"activite": "Bureau d'études photovoltaïque et IRVE",
                                          "email": "Pro@Exemple.fr", "departements": "31, 34", "accord": "on"})
    assert r.status_code == 200 and "photovolta" in r.text
    sub = web._state["store"].deliverable() or None
    assert sub is None
    token = r.text.split("confirmer?t=")[1].split('"')[0]
    assert "C'est parti" in client.get(f"/confirmer?t={token}").text
    [sub] = web._state["store"].deliverable()
    assert sub.email == "pro@exemple.fr" and sub.profile.departements == ["31", "34"]
    pay = client.get(f"/payer?t={token}", follow_redirects=False)
    assert pay.status_code == 303 and f"client_reference_id={sub.id}" in pay.headers["location"]
    assert client.get(f"/desabonnement?t={token}").status_code == 200
    assert web._state["store"].deliverable() == []


def test_web_rejects_bots_and_incomplete(client):
    assert client.post("/inscription", data={"activite": "x" * 30, "email": "a@b.fr", "accord": "on",
                                             "site": "spam"}).text.count("Merci") >= 1
    assert web._state["store"].deliverable() == []
    assert client.post("/inscription", data={"activite": "court", "email": "a@b.fr", "accord": "on"}).status_code == 400
    assert client.post("/stripe/webhook", content=b"{}").status_code == 503


def test_run_for_subscribers_adds_links(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "https://veille.test")
    db = tmp_path / "db"
    s = SubscriberStore(db)
    sub = s.create(fake_builder().build("desc", "x@y.fr", []))
    s.confirm(sub.token)
    notices = [Notice(idweb="26-9", objet="Ombrière photovoltaïque parking", departements=["81"])]
    [path] = run([], date.today() - timedelta(days=1), True, False, str(tmp_path / "out"), str(db),
                 notices=notices, abonnes=True)
    html = path.read_text(encoding="utf-8")
    assert "Ombrière" in html and f"desabonnement?t={sub.token}" in html and "payer?t=" in html
