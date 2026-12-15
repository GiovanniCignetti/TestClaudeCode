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

## LLM local (optionnel)

Par défaut, tous les agents utilisent l'API Claude. Vous pouvez faire tourner
les **agents spécialisés** (research, analyze, write) sur un modèle local, par
exemple Ollama sur un VPS, via le fichier `.env` :

```bash
LLM_BACKEND=local
LOCAL_LLM_BASE_URL=http://IP-DU-VPS:11434/v1   # toute API compatible OpenAI
LOCAL_LLM_MODEL=llama3.1
# LOCAL_LLM_API_KEY=...                         # si le serveur exige un jeton
```

Côté VPS (Ollama) : `ollama pull llama3.1`, puis exposez le port 11434
(`OLLAMA_HOST=0.0.0.0`) derrière un pare-feu ou un tunnel SSH, jamais en
accès public ouvert.

- L'**orchestrateur reste sur Claude** : il pilote la boucle d'outils, ce que
  les petits modèles locaux font mal. `ANTHROPIC_API_KEY` reste donc nécessaire.
- `effort` et *thinking* sont propres à Claude et ignorés en mode local.
- Pour forcer un backend sur un seul agent : `BaseAgent(..., backend="local")`.

## Hébergement

Le code est **agnostique au déploiement** : application Python pure, lançable
localement. La clé API est lue depuis l'environnement (jamais en dur), donc le
même code se dockerise et se déploie ensuite sans modification (Cloud Run, ECS,
une VM, etc.).
