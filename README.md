# Organisation agentique (squelette)

Un système multi-agents générique et réutilisable en Python, bâti sur le SDK
Anthropic (Claude). Architecture **orchestrateur + agents spécialisés**
(« coordinator-workers ») : un agent principal décompose la tâche et délègue à
des agents spécialisés, chacun exposé comme un *outil*.

```
                    ┌────────────────────┐
      Utilisateur → │   Orchestrateur    │  ← pilote la boucle (Claude + outils)
                    │  (orchestrator.py) │
                    └─────────┬──────────┘
                              │ délègue via des "outils"
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
         research         analyze          write
       (ResearchAgent)  (AnalystAgent)  (WriterAgent)
```

C'est un **squelette** : les 3 agents sont des exemples à adapter ou remplacer.

## Structure

```
agents/
  base.py          # BaseAgent : brique commune (appel Claude, extraction texte)
  researcher.py    # ResearchAgent  — rassemble l'information
  analyst.py       # AnalystAgent   — analyse et conclut (thinking activé)
  writer.py        # WriterAgent    — met en forme le livrable
orchestrator.py    # Orchestrator : expose les agents comme outils, pilote la boucle
main.py            # point d'entrée CLI
requirements.txt
.env.example
```

## Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...        # votre clé API
```

## Utilisation

```bash
python main.py "Compare les bases de données SQL et NoSQL pour une app de chat"
python main.py -v "Résume les enjeux du RGPD pour une petite entreprise"   # mode verbeux
echo "Ma tâche" | python main.py                                           # depuis stdin
```

## Comment ça marche

- **Chaque agent spécialisé** (`agents/`) hérite de `BaseAgent` : il a son propre
  prompt système et fait un appel à Claude mono-tour via `run(task)`.
- **L'orchestrateur** expose ces agents comme des outils `@beta_tool` et utilise
  le *tool runner* du SDK (`client.beta.messages.tool_runner`) : c'est Claude qui
  décide quel agent appeler, dans quel ordre, et quand s'arrêter. Aucune boucle
  codée en dur.
- **Contexte isolé** : un sous-agent ne voit pas la conversation de l'orchestrateur.
  Tout ce dont il a besoin lui est passé dans l'appel. C'est ce qui rend le système
  modulaire et testable.

## Ajouter un agent

1. Créez `agents/mon_agent.py` : sous-classez `BaseAgent` avec son prompt système.
2. Exportez-le dans `agents/__init__.py`.
3. Dans `orchestrator.py` : instanciez-le dans `__init__`, puis ajoutez une
   fonction `@beta_tool` dans `_build_tools()` qui appelle son `.run(...)`.

## Modèle et réglages

- Modèle par défaut : `claude-opus-4-8` (voir `agents/base.py` et `orchestrator.py`).
- `effort` réglable par agent (`low` pour les tâches simples, `high` pour
  l'orchestrateur) ; *adaptive thinking* activé là où le raisonnement aide.

## Hébergement

Le code est **agnostique au déploiement** : application Python pure, lançable
localement. La clé API est lue depuis l'environnement (jamais en dur), donc le
même code se dockerise et se déploie ensuite sans modification (Cloud Run, ECS,
une VM, etc.).

## Cas d'usage : veille IA des appels d'offres (`veille_ao/`)

Un premier produit bâti sur ces agents : chaque jour, récupérer les nouveaux
avis de marché du BOAMP (open data, sans clé), les pré-filtrer par mots-clés et
départements, les faire noter par Claude selon le profil d'un client, puis
envoyer un digest email. Plan commercial : [docs/BUSINESS.md](docs/BUSINESS.md).

```bash
# Démo gratuite (sans IA, sans envoi) sur les avis publiés depuis hier
python -m veille_ao --profil profils/exemple-energie-solaire.json --sans-ia

# Version complète : scoring par Claude (clé API requise), digest dans out/
python -m veille_ao --profil profils/exemple-energie-solaire.json --profil profils/exemple-dev-web-occitanie.json

# Envoi réel des emails (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM)
python -m veille_ao --profil profils/client.json --envoyer

# Tous les matins à 7h (cron)
# 0 7 * * * cd /chemin/TestClaudeCode && .venv/bin/python -m veille_ao --profil profils/client.json --envoyer
```

- Un client = un fichier JSON dans `profils/` (métier, mots-clés, exclusions,
  départements, score minimal, plafond d'avis envoyés à l'IA).
- Les avis déjà envoyés sont mémorisés (`data/veille.sqlite3`) : jamais de doublon.
- Modèle : `VEILLE_MODEL` (défaut `claude-opus-5-5`, effort bas).
- Tests : `python -m pytest`.

### Site self-service (`veille_ao/web.py`)

```bash
uvicorn veille_ao.web:app --port 8000     # page d'accueil, inscription, confirmation, paiement, désinscription
python -m veille_ao --abonnes --envoyer   # cron quotidien : digests de tous les abonnés en essai ou payants
docker build -t veille-ao . && docker run -p 8000:8000 -v veille-data:/data --env-file .env veille-ao
```
