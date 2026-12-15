import base64
import hashlib
import os
import re
from html import escape as esc
from pathlib import Path

import requests
import streamlit as st
from PIL import Image

# Adresse de l'API et délai d'attente configurables (variables d'environnement).
API_URL = os.getenv("API_URL", "http://localhost:8000")
try:
    API_TIMEOUT = float(os.getenv("API_TIMEOUT", "30"))
except ValueError:
    API_TIMEOUT = 30.0
MAX_MB = 10
LABELS_VALIDES = {"normal", "pneumonia"}
FORMATS_VALIDES = {"PNG", "JPEG"}
MAX_PIXELS = 25_000_000
LOGO = Path(__file__).parent / "assets" / "logo.png"

# Nom générique envoyé à l'API : jamais le nom fourni par le client.
# L'extension est déduite du content-type pour rester compatible avec
# la validation partagée (US8) qui contrôle l'extension.
EXT = {"image/png": "png", "image/jpeg": "jpg"}

st.set_page_config(
    page_title="PulmoVision",
    page_icon=str(LOGO) if LOGO.exists() else "🫁",
    layout="wide",
)


def html(s: str) -> str:
    """Évite que Markdown prenne le HTML indenté pour du code."""
    return "".join(ligne.strip() for ligne in s.splitlines())


def logo_tag() -> str:
    if not LOGO.exists():
        return ""
    data = base64.b64encode(LOGO.read_bytes()).decode()
    return f'<img class="pv-logo" src="data:image/png;base64,{data}" alt="PulmoVision">'


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stApp { font-family: 'Plus Jakarta Sans', sans-serif; }
.stApp { background: #E6F5F0; }
header[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer { visibility: hidden; }
.block-container { max-width: 1180px; padding-top: 1.2rem; padding-bottom: 2rem; }

/* ---------- En-tête ---------- */
.pv-hero {
  display: flex; align-items: center; justify-content: space-between; gap: 2rem; flex-wrap: nowrap;
  padding: 1.6rem 2rem; border-radius: 22px; color: #fff;
  background: radial-gradient(circle at 85% 20%, rgba(108,196,174,.55), transparent 45%),
              linear-gradient(135deg, #1F5F6B 0%, #2A8C82 60%, #6CC4AE 130%);
  box-shadow: 0 18px 40px -18px rgba(31,95,107,.55);
}
.pv-hero-left { display: flex; align-items: center; gap: 1.2rem; flex: 1 1 auto; min-width: 0; }
.pv-logo { width: 84px; height: 84px; object-fit: cover; border-radius: 20px; background: #fff; padding: 4px;
           box-shadow: 0 8px 20px rgba(0,0,0,.2); }
.pv-eyebrow { font-size: .72rem; letter-spacing: .18em; font-weight: 700; color: #BFEDE0; }
.pv-hero h1 { margin: .15rem 0 .1rem 0; padding: 0; font-size: 2.3rem; font-weight: 800; color: #fff; line-height: 1.1; }
.pv-hero h1 span { color: #D9F5EC; }
.pv-hero p { margin: 0; color: #E3F6EF; font-size: .98rem; }

.pv-hero-badges {
  display: flex; flex-direction: column; align-items: stretch; gap: .55rem; flex-shrink: 0;
  padding-left: 1.8rem; border-left: 1px solid rgba(255,255,255,.28);
}
.pv-hero-badges span {
  font-size: .78rem; font-weight: 600; padding: .5rem 1rem; border-radius: 12px; text-align: left;
  background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.3);
}
.pv-hero-badges span::before { content: "✓"; margin-right: .55rem; color: #D9F5EC; font-weight: 800; }

@media (max-width: 900px) {
  .pv-hero { flex-wrap: wrap; }
  .pv-hero-badges { flex-direction: row; flex-wrap: wrap; padding-left: 0; border-left: none; }
}

/* ---------- Avertissement ---------- */
.pv-alert { margin: 1rem 0 .4rem 0; padding: .85rem 1.1rem; border-radius: 14px; font-size: .92rem;
            background: #FFF7E6; border: 1px solid #F6D58E; color: #7A5200; }
.pv-alert b { margin-right: .5rem; text-transform: uppercase; font-size: .72rem; letter-spacing: .1em; }

/* ---------- Étapes ---------- */
.pv-steps { display: flex; gap: .8rem; margin: .8rem 0 1.1rem 0; flex-wrap: wrap; }
.pv-step { display: flex; align-items: center; gap: .55rem; font-size: .85rem; font-weight: 600; color: #4A6B6F;
           padding: .45rem .9rem; background: #fff; border-radius: 999px; border: 1px solid #CBE7DE; }
.pv-step b { display: inline-flex; width: 22px; height: 22px; border-radius: 50%; align-items: center; justify-content: center;
             background: #2A8C82; color: #fff; font-size: .75rem; }

/* ---------- Cartes ---------- */
.st-key-carte_gauche, .st-key-carte_droite {
  background: #fff; border: 1px solid #CBE7DE; border-radius: 20px; padding: 1.4rem 1.5rem;
  box-shadow: 0 10px 30px -18px rgba(31,95,107,.35); min-height: 460px;
}
.pv-card-title { display: flex; align-items: center; gap: .6rem; font-size: 1.05rem; font-weight: 700; color: #1F5F6B; margin-bottom: .8rem; }
.pv-card-title span { display: inline-flex; width: 28px; height: 28px; border-radius: 9px; align-items: center; justify-content: center;
                      background: linear-gradient(135deg, #1F5F6B, #3AA393); color: #fff; font-size: .85rem; }

/* ---------- Zone d'envoi ---------- */
[data-testid="stFileUploader"] section {
  border: 2px dashed #6CC4AE; border-radius: 16px; background: #EAF6FB; padding: 1.4rem;
}
[data-testid="stFileUploader"] section:hover { background: #DCEFF8; }
[data-testid="stFileUploader"] button { border-radius: 10px; border: 1px solid #2A8C82; color: #1F5F6B; }
[data-testid="stImage"] img {
  border-radius: 14px; border: 1px solid #CBE7DE;
  max-height: 340px; width: auto; object-fit: contain; margin: 0 auto; display: block;
}

/* ---------- Bouton ---------- */
.stButton > button {
  background: linear-gradient(135deg, #1F5F6B, #3AA393); color: #fff; border: none; border-radius: 12px;
  padding: .75rem 1.4rem; font-weight: 700; letter-spacing: .02em;
  box-shadow: 0 10px 22px -10px rgba(31,95,107,.6); transition: transform .15s ease, box-shadow .15s ease;
}
.stButton > button:hover { transform: translateY(-1px); color: #fff; box-shadow: 0 14px 26px -10px rgba(31,95,107,.75); }
.stButton > button:disabled { background: #C3D6D0; box-shadow: none; }

/* ---------- Etat vide ---------- */
.pv-empty { text-align: center; padding: 2.6rem 1rem; color: #5E8083; border: 1.5px dashed #BFDCD2; border-radius: 16px; background: #F5FBF9; }
.pv-empty .ico { font-size: 2.4rem; }
.pv-empty b { display: block; color: #1F5F6B; margin: .4rem 0 .2rem 0; }

/* ---------- Résultat ---------- */
.pv-result { display: flex; align-items: center; gap: 1.4rem; padding: 1.3rem; border-radius: 18px; margin-top: 1rem;
             background: color-mix(in srgb, var(--c) 8%, #fff); border: 1px solid color-mix(in srgb, var(--c) 35%, #fff); }
.pv-ring { --size: 112px; width: var(--size); height: var(--size); border-radius: 50%; flex-shrink: 0;
           display: flex; align-items: center; justify-content: center; position: relative;
           background: conic-gradient(var(--c) calc(var(--p) * 1%), #D6E8E2 0); }
.pv-ring::before { content: ""; position: absolute; inset: 11px; background: #fff; border-radius: 50%; }
.pv-ring span { position: relative; font-size: 1.55rem; font-weight: 800; color: var(--c); }
.pv-badge { display: inline-block; font-size: .7rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase;
            color: #fff; background: var(--c); padding: .25rem .65rem; border-radius: 999px; margin-bottom: .45rem; }
.pv-result h3 { margin: 0 0 .3rem 0; padding: 0; font-size: 1.2rem; color: #1F5F6B; }
.pv-result p { margin: 0; color: #4A6B6F; font-size: .88rem; }

/* ---------- Informations sur le fichier ---------- */
.pv-meta { margin-top: 1rem; border: 1px solid #CBE7DE; border-radius: 14px; overflow: hidden; }
.pv-meta div { display: flex; justify-content: space-between; gap: 1rem; padding: .6rem .9rem;
               font-size: .85rem; border-bottom: 1px solid #E3F2EC; }
.pv-meta div:last-child { border-bottom: none; }
.pv-meta span { color: #5E8083; }
.pv-meta b { color: #1F5F6B; font-weight: 600; text-align: right; word-break: break-all; }

/* ---------- Pied de page ---------- */
.pv-footer {
  margin-top: 2rem; padding: 1.5rem 2rem; border-radius: 22px; text-align: center;
  color: #E3F6EF; font-size: .82rem; line-height: 1.9;
  background: radial-gradient(circle at 15% 80%, rgba(108,196,174,.45), transparent 45%),
              linear-gradient(135deg, #1F5F6B 0%, #2A8C82 60%, #6CC4AE 130%);
  box-shadow: 0 18px 40px -18px rgba(31,95,107,.55);
}
.pv-footer b { color: #D9F5EC; font-size: 1rem; letter-spacing: .04em; }
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)

# ---------- En-tête ----------
st.markdown(
    html(f"""
    <div class="pv-hero">
      <div class="pv-hero-left">
        {logo_tag()}
        <div>
          <div class="pv-eyebrow">IMAGERIE MÉDICALE · INTELLIGENCE ARTIFICIELLE</div>
          <h1>Pulmo<span>Vision</span></h1>
          <p>Outil d'aide à la détection de pneumonie sur radiographies thoraciques</p>
        </div>
      </div>
      <div class="pv-hero-badges">
        <span>Aide à l'analyse radiologique</span><span>Usage pédagogique</span><span>Données anonymisées</span>
      </div>
    </div>
    <div class="pv-alert"><b>Avertissement</b>Prototype académique, ne remplace pas l'avis d'un médecin.</div>
    <div class="pv-steps">
      <div class="pv-step"><b>1</b>Envoyer la radiographie</div>
      <div class="pv-step"><b>2</b>Vérifier l'aperçu</div>
      <div class="pv-step"><b>3</b>Lancer l'analyse</div>
    </div>
    """),
    unsafe_allow_html=True,
)


def reponse_valide(res) -> bool:
    """Accepte uniquement {"label": "normal" | "pneumonia", "confidence": 0..1}."""
    if not isinstance(res, dict):
        return False
    label = res.get("label")
    conf = res.get("confidence")
    return (
        isinstance(label, str)
        and label in LABELS_VALIDES
        and isinstance(conf, (int, float))
        and not isinstance(conf, bool)
        and 0 <= conf <= 1
    )


def detail_api(reponse, defaut: str) -> str:
    """Motif d'erreur renvoyé par l'API (texte seulement), sinon un message par défaut."""
    try:
        detail = reponse.json().get("detail")
    except Exception:
        return defaut
    return detail if isinstance(detail, str) and detail else defaut


def message_429(r) -> str:
    """Message pour l'erreur 429 (trop de requêtes), avec le délai donné par l'API."""
    attente = r.headers.get("Retry-After")
    if attente and attente.isdigit():
        return f"Trop de requêtes. Réessaie dans {attente} secondes."
    return "Trop de requêtes. Réessaie dans un instant."


def nom_generique(fichier) -> str:
    """Nom neutre avec extension cohérente avec le content-type.

    Le nom fourni par le client n'est jamais transmis à l'API.
    """
    return f"radio.{EXT.get(fichier.type, 'png')}"


def appeler_api(fichier):
    """Envoie l'image à POST /predict (US6).

    Renvoie (résultat, None) si tout va bien, sinon (None, message d'erreur).
    Chaque type d'erreur a un message distinct, sans détail interne.
    """
    try:
        # Nom générique : le nom du fichier d'origine n'est jamais envoyé.
        r = requests.post(
            f"{API_URL}/predict",
            files={"file": (nom_generique(fichier), fichier.getvalue(), fichier.type)},
            timeout=API_TIMEOUT,
        )
    except requests.exceptions.ConnectionError:
        return None, "Serveur arrêté ou injoignable : vérifie que l'API est lancée."
    except requests.exceptions.Timeout:
        return None, "Délai dépassé : le serveur met trop de temps à répondre. Réessaie."
    except requests.exceptions.RequestException:
        return None, "Erreur de communication avec le serveur. Réessaie."

    if r.status_code == 200:
        try:
            return r.json(), None
        except ValueError:
            return None, "Réponse inattendue de l'API : résultat non affiché."
    if r.status_code in (400, 413, 415, 422):
        motif = detail_api(r, "Fichier refusé par le serveur.")
        return None, f"Fichier refusé : {motif}"
    if r.status_code == 429:
        return None, message_429(r)
    if r.status_code == 503:
        return None, "Service d'analyse temporairement indisponible. Réessaie plus tard."
    return None, "Erreur interne du serveur. Réessaie plus tard."


def carte_resultat(label: str, confiance: float) -> str:
    pneumonie = label == "pneumonia"
    couleur = "#D64545" if pneumonie else "#2A9D8F"
    badge = "Alerte" if pneumonie else "Normal"
    titre = (
        "Anomalie compatible avec une pneumonie"
        if pneumonie
        else "Aucune anomalie évocatrice de pneumonie"
    )
    pct = round(min(max(confiance, 0.0), 1.0) * 100)
    return html(f"""
    <div class="pv-result" style="--c:{couleur}; --p:{pct}">
      <div class="pv-ring" style="--p:{pct}"><span>{pct} %</span></div>
      <div>
        <div class="pv-badge">{badge}</div>
        <h3>{titre}</h3>
        <p>Probabilité estimée par le modèle : {pct} %. Prototype académique, ne remplace pas l'avis d'un médecin.</p>
      </div>
    </div>
    """)


def exporter_rapport(fichier, cle: str) -> None:
    """US17 : bouton « Exporter le rapport », placé sous le résultat."""
    if st.button("Exporter le rapport", key="exporter_rapport", width="stretch"):
        with st.spinner("Génération du rapport..."):
            try:
                # Nom générique : le nom du fichier d'origine n'est jamais envoyé.
                r = requests.post(
                    f"{API_URL}/report",
                    files={"file": (nom_generique(fichier), fichier.getvalue(), fichier.type)},
                    timeout=60,
                )
                if r.status_code == 200 and r.headers.get("content-type", "").startswith("application/pdf"):
                    cd = r.headers.get("content-disposition", "")
                    m = re.search(r'filename="([^"]+)"', cd)
                    st.session_state["rapport"] = {
                        "cle": cle,
                        "pdf": r.content,
                        "nom": m.group(1) if m else "rapport_pulmovision.pdf",
                    }
                elif r.status_code == 429:
                    st.error(message_429(r))
                elif r.status_code in (400, 413, 415, 422):
                    try:
                        detail = r.json().get("detail", "Image refusée.")
                    except Exception:
                        detail = "Image refusée."
                    st.error(f"Rapport impossible : {detail}")
                else:
                    st.error("Le rapport n'a pas pu être généré (erreur de l'API).")
            except requests.exceptions.ConnectionError:
                st.error("L'API est injoignable. Vérifie qu'elle est lancée.")
            except requests.exceptions.Timeout:
                st.error("L'API met trop de temps à répondre. Réessaie.")
            except Exception:
                st.error("Erreur pendant la génération du rapport.")

    rapport = st.session_state.get("rapport")
    if rapport and rapport["cle"] == cle:
        st.download_button(
            "Télécharger le PDF",
            data=rapport["pdf"],
            file_name=rapport["nom"],
            mime="application/pdf",
            width="stretch",
        )


col_gauche, col_droite = st.columns(2, gap="large")

# ---------- Carte 1 : envoi et aperçu ----------
image = None
fichier = None
with col_gauche:
    with st.container(key="carte_gauche"):
        st.markdown(
            '<div class="pv-card-title"><span>1</span>Acquisition de l\'examen</div>',
            unsafe_allow_html=True,
        )
        fichier = st.file_uploader(
            "Radiographie thoracique",
            type=["png", "jpg", "jpeg"],
            label_visibility="collapsed",
        )
        st.caption("Formats acceptés : PNG, JPG, JPEG. Taille maximale : 10 Mo.")

        if fichier is not None:
            if fichier.size > MAX_MB * 1024 * 1024:
                st.error(f"Fichier trop volumineux (maximum {MAX_MB} Mo).")
            else:
                try:
                    test = Image.open(fichier)
                    test.verify()
                    fichier.seek(0)
                    image = Image.open(fichier)
                    # Contrôle du format réel (pas seulement de l'extension)
                    if image.format not in FORMATS_VALIDES:
                        st.error("Format non supporté : utilise une vraie image PNG ou JPEG.")
                        image = None
                    elif image.width * image.height > MAX_PIXELS:
                        st.error("Image trop grande en dimensions.")
                        image = None
                except Exception:
                    image = None
                    st.error("Fichier invalide ou corrompu.")

        if image is not None:
            st.image(
                image,
                caption=f"{fichier.name} · {fichier.size / 1024:.0f} Ko",
                width="stretch",
            )

# ---------- Carte 2 : analyse ----------
with col_droite:
    with st.container(key="carte_droite"):
        st.markdown(
            '<div class="pv-card-title"><span>2</span>Analyse automatisée</div>',
            unsafe_allow_html=True,
        )

        if image is None:
            st.markdown(
                html("""
                <div class="pv-empty">
                  <div class="ico"><svg xmlns="http://www.w3.org/2000/svg" width="1em" height="1em" viewBox="0 0 64 64" aria-hidden="true"><path d="M27 22C18 22 8 36 7 49C6.5 57 12 60.5 18 58.5C24 56.5 27.500 52 27.500 45Z" fill="#F4978E" stroke="#D9625A" stroke-width="2" stroke-linejoin="round"/><path d="M37 22C46 22 56 36 57 49C57.500 57 52 60.500 46 58.500C40 56.500 36.500 52 36.500 45Z" fill="#F4978E" stroke="#D9625A" stroke-width="2" stroke-linejoin="round"/><path d="M16 38C13 43 12.500 48 13.500 52M48 38C51 43 51.500 48 50.500 52" fill="none" stroke="#FBC4BD" stroke-width="2.500" stroke-linecap="round"/><rect x="29.500" y="4" width="5" height="26" rx="2.500" fill="#F9B8B0" stroke="#D9625A" stroke-width="1.800"/><path d="M29.500 10H34.500M29.500 15H34.500M29.500 20H34.500" stroke="#D9625A" stroke-width="1.200"/><path d="M32 28C32 34 27 36 22 42M32 28C32 34 37 36 42 42" fill="none" stroke="#D9625A" stroke-width="2.200" stroke-linecap="round"/><path d="M25 38C22 38 19 40 17 43M39 38C42 38 45 40 47 43" fill="none" stroke="#D9625A" stroke-width="1.600" stroke-linecap="round"/></svg></div>
                  <b>En attente d'une radiographie</b>
                  Envoie une image à gauche pour activer l'analyse.
                </div>
                """),
                unsafe_allow_html=True,
            )
        else:
            cle = hashlib.sha256(fichier.getvalue()).hexdigest()
            lancer = st.button("Lancer l'analyse", type="primary", width="stretch")
            if lancer:
                # Un nouvel essai efface l'ancien résultat, pour ne jamais l'afficher à côté d'une erreur.
                st.session_state.pop("analyse", None)
                st.session_state.pop("rapport", None)
                with st.spinner("Analyse en cours..."):
                    res, erreur = appeler_api(fichier)
                if erreur:
                    st.error(erreur)
                elif not reponse_valide(res):
                    st.error("Réponse inattendue de l'API : résultat non affiché.")
                else:
                    # Le résultat est gardé pour survivre aux clics suivants (export).
                    st.session_state["analyse"] = {"cle": cle, "res": res}

            analyse = st.session_state.get("analyse")
            if analyse and analyse["cle"] == cle:
                st.markdown(
                    carte_resultat(analyse["res"]["label"], float(analyse["res"]["confidence"])),
                    unsafe_allow_html=True,
                )
                exporter_rapport(fichier, cle)
            elif not lancer:
                st.caption("Clique sur « Lancer l'analyse » pour obtenir la prédiction.")

            largeur, hauteur = image.size
            st.markdown(
                html(f"""
                <div class="pv-meta">
                  <div><span>Fichier</span><b>{esc(fichier.name)}</b></div>
                  <div><span>Taille</span><b>{fichier.size / 1024:.0f} Ko</b></div>
                  <div><span>Dimensions</span><b>{largeur} × {hauteur} px</b></div>
                  <div><span>Format</span><b>{esc(str(image.format))}</b></div>
                </div>
                """),
                unsafe_allow_html=True,
            )

# ---------- Pied de page ----------
st.markdown(
    html("""
    <div class="pv-footer">
      <b>PulmoVision</b><br>
      Outil d'aide à l'analyse de radiographies thoraciques · Prototype à visée pédagogique<br>
      Les résultats ne constituent pas un diagnostic<br>
      Université Cadi Ayyad · Faculté des Sciences et Techniques de Marrakech · 2026-2027
    </div>
    """),
    unsafe_allow_html=True,
)