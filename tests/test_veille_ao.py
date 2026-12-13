import json
from datetime import date
from types import SimpleNamespace

from veille_ao import boamp
from veille_ao.__main__ import run
from veille_ao.prefilter import prefilter
from veille_ao.profile import ClientProfile
from veille_ao.scorer import TenderScorerAgent

RECORDS = [
    {"idweb": "26-1", "objet": "AMO pour le déploiement de centrales photovoltaïques", "nomacheteur": "CHU",
     "code_departement": ["31"], "descripteur_libelle": ["Assistance technique"], "datelimitereponse": "2027-02-08T08:00:00+00:00"},
    {"idweb": "26-2", "objet": "Nettoyage des panneaux solaires", "nomacheteur": "Mairie",
     "code_departement": ["31"], "descripteur_libelle": []},
    {"idweb": "26-3", "objet": "Fourniture de repas", "nomacheteur": "Collège", "code_departement": "75"},
    {"idweb": "26-4", "objet": "Installation de bornes IRVE", "nomacheteur": "Région",
     "code_departement": ["75"], "descripteur_libelle": None},
]


def profile(**kw):
    base = dict(id="t", nom="Test", email="a@b.c", metier="photovoltaïque",
                mots_cles=["photovolta", "solaire", "IRVE"], exclusions=["nettoyage"], departements=["31"])
    base.update(kw)
    return ClientProfile(**base)


def notices():
    return [boamp.Notice.from_record(r) for r in RECORDS]


def test_from_record_handles_scalars_and_none():
    n = notices()
    assert n[2].departements == ["75"]
    assert n[3].descripteurs == []
    assert n[0].url.endswith("26-1")


def test_query_filters_calls_for_tender_by_date():
    q = boamp.build_query(date(2026, 12, 12))
    assert "nature='APPEL_OFFRE'" in q["where"] and "2026-12-12" in q["where"]


def test_prefilter_keywords_exclusions_departments():
    kept = prefilter(notices(), profile())
    assert [n.idweb for n, _ in kept] == ["26-1"]  # 26-2 exclu, 26-4 hors zone
    assert [n.idweb for n, _ in prefilter(notices(), profile(departements=[]))] == ["26-1", "26-4"]


class FakeMessages:
    def __init__(self):
        self.calls = []

    def create(self, **kw):
        self.calls.append(kw)
        payload = json.loads(kw["messages"][0]["content"].split("(JSON) :\n", 1)[1])
        evs = [{"idweb": p["idweb"], "score": 90 if "photovolta" in p["objet"] else 30, "pourquoi": "ok"} for p in payload]
        text = json.dumps({"evaluations": evs + [{"idweb": "inconnu", "score": 99, "pourquoi": "x"}]})
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=text)])


def test_scorer_uses_structured_output_and_ignores_unknown_ids():
    fake = FakeMessages()
    agent = TenderScorerAgent(client=SimpleNamespace(messages=fake), model="m")
    res = agent.score(profile(), notices()[:1] + notices()[3:])
    assert [(r.notice.idweb, r.score) for r in res] == [("26-1", 90), ("26-4", 30)]
    assert fake.calls[0]["output_config"]["format"]["type"] == "json_schema"


def test_run_end_to_end_and_no_duplicates(tmp_path):
    p = tmp_path / "p.json"
    p.write_text(json.dumps(profile().__dict__), encoding="utf-8")
    fake = FakeMessages()
    scorer = TenderScorerAgent(client=SimpleNamespace(messages=fake), model="m")
    kw = dict(since=date(2026, 12, 12), sans_ia=False, envoyer=False, out_dir=str(tmp_path / "out"),
              db_path=str(tmp_path / "db.sqlite3"), notices=notices(), scorer=scorer)
    [html] = run([str(p)], **kw)
    content = html.read_text(encoding="utf-8")
    assert "90/100" in content and "BOAMP" in content and "IA" in content
    run([str(p)], **kw)  # 2e passage : l'avis déjà envoyé n'est pas renvoyé
    assert len(fake.calls) == 1


def test_short_keywords_match_whole_words_only():
    from veille_ao.prefilter import keyword_hits
    n = boamp.Notice(idweb="x", objet="Aménagement d'un espace de capacité réduite")
    assert keyword_hits(n, ["PAC"]) == []
    n2 = boamp.Notice(idweb="y", objet="Installation d'une PAC air/eau et chaufferie")
    assert keyword_hits(n2, ["PAC", "chauffer"]) == ["PAC", "chauffer"]
