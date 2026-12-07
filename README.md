# PulmoVision

Application web d'aide à la détection de pneumonie sur radiographies thoraciques.
Projet du module « Agile Project Management » (FST Marrakech, Cycle ingénieur IRISI 2 et SIT 2, 2026-2027).

> **Prototype académique : ne remplace en aucun cas l'avis d'un professionnel de santé.**

## Architecture

```
[Interface Streamlit] --HTTP--> [API FastAPI] --> [Modèle ViT (PyTorch, Hugging Face)]
```

| Dossier | Contenu |
|---|---|
| `api/` | API FastAPI et ses tests |
| `frontend/` | Interface Streamlit |
| `notebooks/` | Exploration du dataset et évaluation du modèle |
| `src/` | Prétraitement (US2) et inférence : `inference.py` avec la fonction `predict()` (US3) |
| `results/` | Résultats de l'évaluation du modèle de référence (métriques, matrice de confusion) |

## Modèle et données

- Modèle : [`lxyuan/vit-xray-pneumonia-classification`](https://huggingface.co/lxyuan/vit-xray-pneumonia-classification) (Vision Transformer pré-entraîné, licence Apache-2.0), utilisé sans entraînement.
- Données d'évaluation : [`keremberke/chest-xray-classification`](https://huggingface.co/datasets/keremberke/chest-xray-classification) (licence CC BY 4.0), jeu de test de 582 images.
- Le dataset n'est pas stocké dans le dépôt : il est téléchargé depuis Hugging Face.

## Installation

Prérequis : Python 3.10 ou plus récent (testé avec Python 3.11), Git.

Créer et activer un environnement virtuel :

```bash
# Linux / macOS
python3 -m venv ~/pulmovision-env
source ~/pulmovision-env/bin/activate

# Windows (invite de commandes)
python -m venv pulmovision-env
pulmovision-env\Scripts\activate
```

**Notebooks, dataset et inférence** : la bibliothèque `datasets` doit être en version **2.21.0** exactement
(les versions plus récentes échouent avec `No module named 'datasets.tasks'`) :

```bash
pip install "datasets==2.21.0" transformers torch scikit-learn pillow matplotlib pandas jupyter
```

Les notebooks se lancent avec `jupyter notebook` depuis la racine du dépôt. Le notebook d'évaluation
importe le script d'inférence depuis `src/` (`sys.path.append("../src")`).

## Lancer l'application

Dans deux terminaux séparés :

```bash
# Terminal 1 : API (http://localhost:8000, documentation sur /docs)
cd api
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

```bash
# Terminal 2 : interface (http://localhost:8501)
cd frontend
pip install -r requirements.txt
streamlit run app.py
```

## Résultats du modèle de référence (US3)

Évalué sans entraînement sur les 582 images de test (seuil de décision 0,5) :

| Accuracy | Accuracy équilibrée | Recall pneumonia | F1 pneumonia |
|---|---|---|---|
| 0,967 | 0,970 | 0,964 | 0,977 |

15 pneumonies sur 411 sont classées normales (faux négatifs). Détails dans `results/` et
`notebooks/US3_baseline.ipynb`.

## Tests

```bash
cd api
pytest -v
```

## Règles d'équipe

- Une branche par ticket Jira, nommée avec la clé du ticket (exemple : `PV-12-exploration-dataset`).
- Aucun commit direct sur `main` : tout passe par une Pull Request.
- Chaque Pull Request est relue et approuvée par **un autre membre** avant la fusion, avec l'option **Squash and merge**.
- Les critères d'acceptation sont validés par la Product Owner avant de passer un ticket en « Terminé ».
- Ne jamais versionner : secrets (`.env`), environnements virtuels, poids de modèles, **images du dataset**.
- Vider les sorties des cellules des notebooks qui affichent des images du dataset avant le commit.

## Équipe

| Membre | Rôle |
|---|---|
| BAQASSE Maroua | Product Owner |
| ESSKOURY Hanan | Scrum Master |
| ECHABOUKH Imane | Référente sécurité |
| GOUANGA Fatimaezzahra | Développeuse |

## Licences

Code du projet : MIT (voir le fichier `LICENSE`). Modèle : Apache-2.0. Dataset : CC BY 4.0 (attribution requise).
