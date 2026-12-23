import base64
import hashlib
import io
import os
import re
import time
from datetime import datetime

import requests
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

import api_client
from review_ui import donnees_rapport, section_relecture
from ui_commun import (
    CSS,
    INITIALES,
    LOGO,
    NOM_COMPLET,
    ROLE,
    bloc_avertissement,
    bloc_footer,
    bloc_hero,
    bloc_topnav,
    esc,
    html,
    logo_uri,
)

from page_parametres import afficher_avis_envoi, afficher_parametres, entetes_gemini
from page_dashboard import afficher_tableau_de_bord
# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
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
SCAN_MIN_SECONDES = 2.8  # durée minimale du balayage visuel


# Nom générique envoyé à l'API : jamais le nom fourni par le client.
# L'extension est déduite du content-type pour rester compatible avec
# la validation partagée (US8) qui contrôle l'extension.
EXT = {"image/png": "png", "image/jpeg": "jpg"}

PAGES = {
    "analyse": ("Analyse", ":material/biotech:", "Analyse de radiographie"),
    "historique": ("Historique", ":material/history:", "Historique"),
    "dashboard": ("Tableau de bord", ":material/dashboard:", "Tableau de bord"),
}
BIENTOT: dict[str, str] = {}

st.set_page_config(
    page_title="PulmoVision",
    page_icon=str(LOGO) if LOGO.exists() else "🫁",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Blocs d'interface
# ---------------------------------------------------------------------------
def bloc_marque() -> str:
    uri = logo_uri()
    img = f'<img src="{uri}" alt="Logo PulmoVision">' if uri else ""
    return html(f"""
    <div class="pv-brand">{img}<div><b>Pulmo<span>Vision</span></b><small>Imagerie · IA</small></div></div>
    <div class="pv-nav-label">Menu</div>
    """)


def bloc_etapes(n: int) -> str:
    def etape(i: int, texte: str) -> str:
        classe = "done" if i < n else ("active" if i == n else "")
        return f'<div class="pv-step {classe}"><b>{i}</b>{texte}</div>'

    return html(
        '<div class="pv-steps">'
        + etape(1, "Envoyer la radiographie")
        + etape(2, "Vérifier l'aperçu")
        + etape(3, "Lancer l'analyse")
        + "</div>"
    )


def bloc_scan(b64: str, balayage: bool) -> str:
    scan = ""
    if balayage:
        scan = html("""
        <div class="pv-scan"><div class="tint"></div><div class="grid"></div><div class="line"></div>
        <i></i><i></i><i></i><i></i><div class="chip">Balayage en cours…</div></div>
        """)
    return html(f'<div class="pv-stage"><img src="data:image/jpeg;base64,{b64}" alt="Aperçu de la radiographie">{scan}</div>')


# ---------------------------------------------------------------------------
# Menu profil (bas de la barre latérale) : avatar + nom, un clic ouvre la carte de déconnexion
# ---------------------------------------------------------------------------
def bloc_profil():
    """Affiche l'e-mail connecté (US11) ; valeur par défaut si aucun e-mail."""
    email = st.session_state.get("utilisateur_email")
    if email:
        nom = email
        initiales = "".join(p[0] for p in email.split("@")[0].replace(".", " ").split()[:2]).upper() or "PV"
    else:
        nom, initiales = NOM_COMPLET, INITIALES
    return html(f"""
    <div class="pv-profil" tabindex="0">
      <div class="pv-profil-pop">
        <b>{esc(nom)}</b><small>{esc(ROLE)}</small>
        <a class="out" href="?logout=1" target="_self">
          <svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/></svg>Se déconnecter
        </a>
      </div>
      <div class="pv-profil-btn"><span class="av">{esc(initiales)}</span><span class="nom">{esc(nom)}</span>
        <svg viewBox="0 0 24 24"><path d="M6 15l6-6 6 6"/></svg></div>
    </div>
    """)


# ---------------------------------------------------------------------------
# Barre latérale
# ---------------------------------------------------------------------------
# Les liens du pied de page ouvrent une page via ?page=... dans l'adresse.
demande = st.query_params.get("page")
if demande in PAGES:
    st.session_state["page"] = demande
    st.session_state.pop("message", None)
    st.query_params.clear()

# Déconnexion (US11) : le lien du menu profil ouvre ?logout=1 dans l'adresse.
if st.query_params.get("logout"):
    st.session_state.pop("jeton", None)
    st.session_state.pop("utilisateur_email", None)
    st.session_state["page"] = "accueil"
    st.session_state["message"] = "Tu es déconnecté. À bientôt !"
    st.session_state.pop("gemini_cle", None)
    st.query_params.clear()

connecte = bool(st.session_state.get("jeton"))

# Sans jeton : accueil public et authentification uniquement, jamais les pages de l'application.
if not connecte:
    page = st.session_state.get("page", "accueil")
    if page not in ("accueil", "auth"):
        page = "accueil"
    if st.query_params.get("page") in ("accueil", "auth"):
        page = st.query_params.get("page")
        st.query_params.clear()
    import auth_pages

    if page == "auth":
        auth_pages.page_auth()
    else:
        auth_pages.page_accueil()
    st.stop()

page = st.session_state.get("page", "analyse")
if page not in PAGES:
    page = "analyse"

with st.sidebar:
    st.markdown(bloc_marque(), unsafe_allow_html=True)
    for cle, (libelle, icone, _titre) in PAGES.items():
        if st.button(
            libelle,
            key=f"nav_{cle}",
            icon=icone,
            type="primary" if page == cle else "secondary",
            width="stretch",
        ):
            st.session_state["page"] = cle
            st.session_state.pop("message", None)
            st.rerun()
    afficher_parametres()
    st.markdown(bloc_profil(), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Appels API
# ---------------------------------------------------------------------------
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
    # Nom générique : le nom du fichier d'origine n'est jamais envoyé.
    r = api_client.post_fichier(
        "/predict",
        nom_generique(fichier),
        fichier.getvalue(),
        fichier.type,
        API_TIMEOUT,
    )
    if isinstance(r, str):
        return None, r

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
    couleur = "#D64545" if pneumonie else "#1FA578"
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
    afficher_avis_envoi()
    if st.button("Exporter le rapport", key="exporter_rapport", width="stretch"):
        with st.spinner("Génération du rapport..."):
            try:
                # Nom générique : le nom du fichier d'origine n'est jamais envoyé.
                                
                r = api_client.post_fichier(
                    "/report",
                    nom_generique(fichier),
                    fichier.getvalue(),
                    fichier.type,
                    120,
                    entetes_supplementaires=entetes_gemini(),
                    donnees=donnees_rapport(cle),
                )
                if isinstance(r, str):
                    st.error(r)
                    return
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


def appeler_explain(fichier):
    """Envoie l'image à POST /explain (US9).

    Renvoie (png, None) si tout va bien, sinon (None, message d'erreur).
    """
    r = api_client.post_fichier(
        "/explain",
        nom_generique(fichier),
        fichier.getvalue(),
        fichier.type,
        API_TIMEOUT,
    )
    if isinstance(r, str):
        return None, r

    if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/png"):
        return r.content, None
    if r.status_code in (400, 413, 415, 422):
        return None, f"Fichier refusé : {detail_api(r, 'Fichier refusé par le serveur.')}"
    if r.status_code == 429:
        return None, message_429(r)
    if r.status_code == 503:
        return None, "Service d'analyse temporairement indisponible. Réessaie plus tard."
    return None, "Erreur interne du serveur. Réessaie plus tard."


def original_base64(fichier) -> str:
    """Radiographie telle que le modèle la reçoit (224 x 224), pour la comparer à la carte."""
    image = Image.open(io.BytesIO(fichier.getvalue())).convert("RGB").resize((224, 224))
    tampon = io.BytesIO()
    image.save(tampon, format="PNG")
    return base64.b64encode(tampon.getvalue()).decode()


def bloc_vue_carte(etiquette: str, classe: str, b64: str, legende: str) -> str:
    """Une image de la comparaison, avec son badge (« Image originale » ou « Carte de chaleur »)."""
    return html(f"""
    <span class="pv-hm-tag {classe}">{etiquette}</span>
    <div class="pv-hm-stage"><img src="data:image/png;base64,{b64}" alt="{etiquette}"></div>
    <div class="pv-hm-cap">{legende}</div>
    """)


def bloc_legende_carte() -> str:
    return html("""
    <div class="pv-legend">
      <div class="pv-legend-bar"></div>
      <div class="pv-legend-labels"><span>Influence faible</span><span>Influence forte</span></div>
    </div>
    """)


def bloc_note_carte() -> str:
    return html("""
    <div class="pv-alert"><b>À lire avant d'interpréter</b>
    La zone colorée est la région la plus influente pour la décision du modèle.
    Ce n'est pas une localisation certaine de lésion et ce n'est pas un diagnostic.
    Prototype académique, sans validation clinique.</div>
    """)


def section_carte_chaleur(fichier, cle: str) -> None:
    """US9 : carte de chaleur à côté de l'image originale, avec légende.

    La carte est calculée à la demande (bouton), puis gardée pour la session.
    """
    with st.container(key="carte_chaleur"):
        st.markdown(
            '<div class="pv-card-title"><span>3</span>Carte de chaleur</div>',
            unsafe_allow_html=True,
        )
        st.caption("Zones de l'image qui ont le plus influencé la décision du modèle.")

        carte = st.session_state.get("carte")
        if not (carte and carte["cle"] == cle):
            if st.button("Générer la carte de chaleur", key="generer_carte", type="primary", width="stretch"):
                with st.spinner("Calcul de la carte de chaleur..."):
                    png, erreur = appeler_explain(fichier)
                if erreur:
                    st.error(erreur)
                    return
                carte = {"cle": cle, "png": png}
                st.session_state["carte"] = carte
            else:
                st.caption("La carte est calculée à la demande (quelques secondes).")
                return

        vue = (
            st.segmented_control(
                "Affichage",
                ["Côte à côte", "Image originale", "Carte de chaleur"],
                default="Côte à côte",
                key="vue_carte",
                label_visibility="collapsed",
            )
            or "Côte à côte"
        )
        b64_original = original_base64(fichier)
        b64_carte = base64.b64encode(carte["png"]).decode()
        vue_originale = bloc_vue_carte(
            "Image originale", "orig", b64_original, "Radiographie redimensionnée (224 × 224), comme vue par le modèle."
        )
        vue_carte = bloc_vue_carte(
            "Carte de chaleur", "heat", b64_carte, "Zones ayant le plus influencé la décision du modèle."
        )
        if vue == "Côte à côte":
            col_a, col_b = st.columns(2, gap="large")
            col_a.markdown(vue_originale, unsafe_allow_html=True)
            col_b.markdown(vue_carte, unsafe_allow_html=True)
        elif vue == "Image originale":
            st.markdown(vue_originale, unsafe_allow_html=True)
        else:
            st.markdown(vue_carte, unsafe_allow_html=True)

        st.markdown(bloc_legende_carte(), unsafe_allow_html=True)
        st.markdown(bloc_note_carte(), unsafe_allow_html=True)
        st.download_button(
            "Télécharger la carte (PNG)",
            data=carte["png"],
            file_name="carte_de_chaleur.png",
            mime="image/png",
            key="telecharger_carte",
            width="stretch",
        )


def ouvrir_selecteur_fichiers() -> None:
    """Clique sur le champ de fichier de Streamlit pour ouvrir la fenêtre de choix.

    Le navigateur peut refuser (il exige un clic récent) : la zone de dépôt reste alors utilisable.
    """
    try:
        components.html(
            """<script>
            const doc = window.parent.document;
            const essai = setInterval(() => {
              const champ = doc.querySelector('[data-testid="stFileUploader"] input[type="file"]');
              if (champ) { clearInterval(essai); champ.click(); }
            }, 100);
            setTimeout(() => clearInterval(essai), 3000);
            </script>""",
            height=0,
        )
    except Exception:
        pass


def retirer_image(ouvrir_dialogue: bool = False) -> None:
    """Retire l'image : nouvelle clé du téléversement, la zone de dépôt revient vide.

    Avec ouvrir_dialogue=True, la fenêtre de choix de fichier s'ouvre aussitôt après.
    """
    st.session_state["upload_n"] = st.session_state.get("upload_n", 0) + 1
    st.session_state["ouvrir_dialogue"] = ouvrir_dialogue
    st.session_state.pop("analyse", None)
    st.session_state.pop("rapport", None)
    st.session_state.pop("carte", None)
    st.rerun()


def miniature_base64(image: Image.Image) -> str:
    """Version réduite en JPEG pour l'aperçu (la vraie image part telle quelle à l'API)."""
    petite = image.convert("RGB")
    petite.thumbnail((1000, 1000))
    tampon = io.BytesIO()
    petite.save(tampon, format="JPEG", quality=85)
    return base64.b64encode(tampon.getvalue()).decode()


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def page_analyse() -> None:
    st.markdown(bloc_topnav(PAGES["analyse"][2]), unsafe_allow_html=True)

    message = st.session_state.get("message")
    if message:
        st.markdown(f'<div class="pv-soon">{esc(message)}</div>', unsafe_allow_html=True)

    st.markdown(bloc_hero(), unsafe_allow_html=True)
    resultat_affiche = False
    zone_etapes = st.empty()

    col_gauche, col_droite = st.columns(2, gap="large")

    # ---------- Carte 1 : envoi et aperçu ----------
    image = None
    fichier = None
    zone_image = None
    b64 = ""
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
                key=f"upload_{st.session_state.get('upload_n', 0)}",
            )
            if st.session_state.pop("ouvrir_dialogue", False) and fichier is None:
                ouvrir_selecteur_fichiers()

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

            if image is None:
                st.caption("Formats acceptés : PNG, JPG, JPEG. Taille maximale : 10 Mo.")
            else:
                # Image chargée : la zone de dépôt laisse la place à la visionneuse.
                st.markdown(
                    "<style>.st-key-carte_gauche [data-testid='stFileUploader']{display:none;}</style>",
                    unsafe_allow_html=True,
                )
                col_info, col_croix = st.columns([9, 1], vertical_alignment="center")
                col_info.markdown(
                    f'<div class="pv-fileinfo">{esc(str(image.format))} · {fichier.size / 1024:.0f} Ko · '
                    f"{image.width} × {image.height} px</div>",
                    unsafe_allow_html=True,
                )
                if col_croix.button("✕", key="retirer_image", help="Retirer l'image"):
                    retirer_image()
                b64 = miniature_base64(image)
                zone_image = st.empty()
                zone_image.markdown(bloc_scan(b64, False), unsafe_allow_html=True)
                if st.button("Changer d'image", key="changer_image", icon=":material/restart_alt:", width="stretch"):
                    retirer_image(ouvrir_dialogue=True)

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
                    st.session_state.pop("carte", None)
                    debut = time.time()
                    zone_image.markdown(bloc_scan(b64, True), unsafe_allow_html=True)
                    with st.spinner("Analyse en cours..."):
                        res, erreur = appeler_api(fichier)
                        reste = SCAN_MIN_SECONDES - (time.time() - debut)
                        if reste > 0:
                            time.sleep(reste)
                    zone_image.markdown(bloc_scan(b64, False), unsafe_allow_html=True)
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
                    resultat_affiche = True
                    exporter_rapport(fichier, cle)
                    section_relecture(analyse)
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

    # Les étapes dépendent de l'image chargée, connue seulement ici.
    zone_etapes.markdown(bloc_etapes(1 if image is None else 3), unsafe_allow_html=True)

    # L'avertissement n'apparaît qu'après une analyse, en bas de page, avant le pied de page.
    if resultat_affiche:
        section_carte_chaleur(fichier, cle)
        st.markdown(bloc_avertissement(), unsafe_allow_html=True)

LIBELLES_VERDICT = {"normal": "Normal", "pneumonia": "Pneumonie"}
LIBELLES_STATUT = {"pending": "En attente", "validated": "Validée", "corrected": "Corrigée"}


def formater_date(valeur_iso: str) -> str:
    try:
        return datetime.fromisoformat(valeur_iso).strftime("%d/%m/%Y %H:%M") + " UTC"
    except (ValueError, TypeError):
        return str(valeur_iso)


def api_get(chemin: str, jeton: str = ""):
    """GET authentifié via api_client. Renvoie (données, None) ou (None, message d'erreur)."""
    r = api_client.get(chemin)
    if isinstance(r, str):
        return None, r

    if r.status_code == 200:
        try:
            return r.json(), None
        except ValueError:
            return None, "Réponse inattendue de l'API."
    if r.status_code == 401:
        return None, "Session expirée : reconnecte-toi."
    if r.status_code == 404:
        return None, "Analyse introuvable."
    if r.status_code == 429:
        return None, message_429(r)
    return None, "Impossible de charger les données."


def page_historique() -> None:
    st.markdown(bloc_topnav(PAGES["historique"][2]), unsafe_allow_html=True)

    # Contrat avec l'US11 : le jeton est stocké ici après la connexion.
    jeton = st.session_state.get("jeton")
    if not jeton:
        st.markdown(
            '<div class="pv-soon">Connecte-toi pour consulter tes analyses.</div>',
            unsafe_allow_html=True,
        )
        return  # pas de st.stop() : le pied de page doit rester affiché

    analyses, erreur = api_get("/analyses")
    if erreur:
        st.error(erreur)
        return
    if not analyses:
        st.markdown(
            '<div class="pv-soon">Aucune analyse enregistrée pour le moment.</div>',
            unsafe_allow_html=True,
        )
        return

    st.dataframe(
        [
            {
                "N°": a["id"],
                "Date": formater_date(a["created_at"]),
                "Verdict": LIBELLES_VERDICT.get(a["label"], a["label"]),
                "Probabilité": f"{round(a['confidence'] * 100)} %",
                "Statut": LIBELLES_STATUT.get(a["status"], a["status"]),
            }
            for a in analyses
        ],
        hide_index=True,
        width="stretch",
    )

    choix = st.selectbox(
        "Voir le détail d'une analyse",
        [a["id"] for a in analyses],
        format_func=lambda i: f"Analyse n°{i}",
    )
    detail, erreur = api_get(f"/analyses/{choix}")
    if erreur:
        st.error(erreur)
        return

    lignes = [
        ("Date", formater_date(detail["created_at"])),
        ("Verdict du modèle", LIBELLES_VERDICT.get(detail["label"], detail["label"])),
        ("Probabilité", f"{round(detail['confidence'] * 100)} %"),
        ("Statut", LIBELLES_STATUT.get(detail["status"], detail["status"])),
    ]
    if detail.get("corrected_label"):
        lignes.append(
            ("Verdict corrigé", LIBELLES_VERDICT.get(detail["corrected_label"], detail["corrected_label"]))
        )
    st.markdown(
        html(
            '<div class="pv-meta">'
            + "".join(f"<div><span>{esc(k)}</span><b>{esc(v)}</b></div>" for k, v in lignes)
            + "</div>"
        ),
        unsafe_allow_html=True,
    )

def page_bientot(cle: str) -> None:
    st.markdown(bloc_topnav(PAGES[cle][2]), unsafe_allow_html=True)
    st.markdown(f'<div class="pv-soon">{esc(BIENTOT[cle])}</div>', unsafe_allow_html=True)


def page_dashboard() -> None:
    st.markdown(bloc_topnav(PAGES["dashboard"][2]), unsafe_allow_html=True)
    jeton = st.session_state.get("jeton")
    if not jeton:
        st.markdown(
            '<div class="pv-soon">Connecte-toi pour consulter ton tableau de bord.</div>',
            unsafe_allow_html=True,
        )
        return  # pas de st.stop() : le pied de page doit rester affiché
    afficher_tableau_de_bord(api_get, jeton)


if page == "analyse":
    page_analyse()
elif page == "historique":
    page_historique()
elif page == "dashboard":
    page_dashboard()
else:
    page_bientot(page)

st.markdown(bloc_footer(), unsafe_allow_html=True)