import base64
import hashlib
import io
import os
import re
import time
from html import escape as esc
from pathlib import Path
from datetime import datetime

import requests
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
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
LOGO = Path(__file__).parent / "assets" / "logo.png"

# Utilisateur affiché en haut à droite (avatar = initiales nom + prénom).
UTILISATEUR_PRENOM = "Hanan"
UTILISATEUR_NOM = "Esskoury"
ROLE = "Médecin"  # ou "Radiologue", "Photographe"...
INITIALES = (UTILISATEUR_NOM[:1] + UTILISATEUR_PRENOM[:1]).upper()
NOM_COMPLET = f"{UTILISATEUR_PRENOM} {UTILISATEUR_NOM}"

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


def html(s: str) -> str:
    """Évite que Markdown prenne le HTML indenté pour du code."""
    return "".join(ligne.strip() for ligne in s.splitlines())


def logo_uri() -> str:
    if not LOGO.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(LOGO.read_bytes()).decode()


XRAY_SVG = """<svg viewBox="0 0 400 420" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Illustration d'une radiographie thoracique"> <defs> <filter id="blur6"><feGaussianBlur stdDeviation="6"/></filter> <filter id="blur3"><feGaussianBlur stdDeviation="2.5"/></filter> <radialGradient id="bgx" cx="50%" cy="45%" r="75%"><stop offset="0" stop-color="#16382F"/><stop offset="1" stop-color="#07140F"/></radialGradient> </defs> <rect width="400" height="420" fill="url(#bgx)"/> <path d="M58 420C48 300 68 160 140 90C170 58 230 58 260 90C332 160 352 300 342 420Z" fill="#244840" opacity=".95"/> <g filter="url(#blur6)" fill="#06120E"> <path d="M95 150C110 108 160 100 187 132C197 200 197 300 182 347C150 367 110 352 95 300C85 250 85 190 95 150Z"/> <path d="M305 150C290 108 240 100 213 132C203 200 203 300 218 347C250 367 290 352 305 300C315 250 315 190 305 150Z"/> </g> <g filter="url(#blur6)"><ellipse cx="178" cy="300" rx="46" ry="58" fill="#35615A" opacity=".85"/><rect x="184" y="80" width="32" height="300" fill="#3F6B62" opacity=".8"/></g> <rect x="196" y="66" width="8" height="76" rx="4" fill="#06120E" opacity=".7"/> <g fill="#B6D9CE" opacity=".5"><rect x="193" y="88" width="14" height="14" rx="4"/><rect x="193" y="108" width="14" height="14" rx="4"/><rect x="193" y="128" width="14" height="14" rx="4"/><rect x="193" y="148" width="14" height="14" rx="4"/><rect x="193" y="168" width="14" height="14" rx="4"/><rect x="193" y="188" width="14" height="14" rx="4"/><rect x="193" y="208" width="14" height="14" rx="4"/><rect x="193" y="228" width="14" height="14" rx="4"/><rect x="193" y="248" width="14" height="14" rx="4"/><rect x="193" y="268" width="14" height="14" rx="4"/><rect x="193" y="288" width="14" height="14" rx="4"/><rect x="193" y="308" width="14" height="14" rx="4"/><rect x="193" y="328" width="14" height="14" rx="4"/><rect x="193" y="348" width="14" height="14" rx="4"/><rect x="193" y="368" width="14" height="14" rx="4"/></g> <g fill="none" stroke="#CDE9DF" stroke-width="4" stroke-linecap="round" opacity=".34" filter="url(#blur3)"><path d="M196 150 C150 138 105 152 72 208" /><path d="M204 150 C250 138 295 152 328 208" /><path d="M196 180 C150 168 105 182 72 238" /><path d="M204 180 C250 168 295 182 328 238" /><path d="M196 210 C150 198 105 212 72 268" /><path d="M204 210 C250 198 295 212 328 268" /><path d="M196 240 C150 228 105 242 72 298" /><path d="M204 240 C250 228 295 242 328 298" /><path d="M196 270 C150 258 105 272 72 328" /><path d="M204 270 C250 258 295 272 328 328" /><path d="M196 300 C150 288 105 302 72 358" /><path d="M204 300 C250 288 295 302 328 358" /><path d="M196 330 C150 318 105 332 72 388" /><path d="M204 330 C250 318 295 332 328 388" /> <path d="M70 122C120 110 170 125 196 142"/><path d="M330 122C280 110 230 125 204 142"/></g> </svg>"""

CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

:root{
  --ink:#12332A; --muted:#5B7A70; --border:#DCEEE5;
  --mint-50:#F2FBF7; --mint-100:#E3F7EE; --mint-200:#C6EEDD; --mint-400:#5ED3A8;
  --accent:#178560; --btn:#178560; --btn2:#1FA578;
  --side-bg:#BDEBD6; --side-ink:#0F3A2C; --side-muted:#3F6B5A; --side-accent:#0B6B4B; --side-border:#9FD9BF;
  --ok:#1FA578; --danger:#D64545; --ring-track:#E3F1EA; --shadow:rgba(23,133,96,.28);
  --gut:max(2rem, calc((100vw - 262px - 1160px) / 2));
}
html, body, [class*="css"], .stApp { font-family: 'Plus Jakarta Sans', sans-serif; color: var(--ink); }
.stApp { background: #FFFFFF; }
[data-testid="stHeaderActionElements"] { display: none; }  /* masque l'icône de lien à côté des titres */
header[data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu, footer { display: none; }
[data-testid="stSidebarCollapseButton"], [data-testid="stSidebarHeader"] { display: none; }
*, *::before, *::after { border-radius: 0; }

[data-testid="stMain"], [data-testid="stAppViewContainer"], .stApp { overflow-x: hidden; }
.block-container { max-width: none !important; padding: 0 var(--gut) 0 var(--gut) !important; }
.block-container > div > [data-testid="stVerticalBlock"] { gap: 1rem; }
/* Le pied de page reste en bas de la fenêtre, même sur les pages presque vides */
.block-container { min-height: 100vh; display: flex; flex-direction: column; }
.block-container > [data-testid="stVerticalBlock"] { flex: 1 1 auto; }
.block-container > div:not([data-testid="stVerticalBlock"]) { flex: 1 1 auto; display: flex; flex-direction: column; }
.block-container > div:not([data-testid="stVerticalBlock"]) > [data-testid="stVerticalBlock"] { flex: 1 1 auto; }
[data-testid="stElementContainer"]:has(.pv-footer) { margin-top: auto; }

/* ---------- Barre latérale ---------- */
section[data-testid="stSidebar"] { width: 262px !important; min-width: 262px !important; background: var(--side-bg); border-right: 1px solid var(--side-border); }
section[data-testid="stSidebar"] > div { background: var(--side-bg); }
[data-testid="stSidebarUserContent"] { padding: 1.4rem 18px 1.2rem 18px; }
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] { min-height: calc(100vh - 3rem); gap: .25rem; }
.pv-brand { display: flex; align-items: center; gap: .75rem; margin-bottom: 1.6rem; }
.pv-brand img { width: 52px; height: 52px; object-fit: cover; box-shadow: 0 6px 16px -8px rgba(15,58,44,.5); }
.pv-brand b { display: block; font-size: 1.15rem; font-weight: 800; color: var(--side-ink); line-height: 1.1; }
.pv-brand b span { color: var(--side-accent); }
.pv-brand small { display: block; font-size: .66rem; letter-spacing: .12em; font-weight: 700; color: var(--side-muted); text-transform: uppercase; margin-top: .2rem; }
.pv-nav-label { font-size: .66rem; letter-spacing: .16em; font-weight: 700; color: var(--side-muted); text-transform: uppercase; margin: 0 0 .9rem .6rem; }
section[data-testid="stSidebar"] .stButton > button {
  justify-content: flex-start; gap: .6rem; width: 100%; background: transparent; color: var(--side-ink); border: 0; box-shadow: none;
  padding: .62rem .8rem; font-weight: 600; font-size: .9rem; letter-spacing: 0;
}
section[data-testid="stSidebar"] .stButton > button > div { justify-content: flex-start; text-align: left; width: 100%; }
section[data-testid="stSidebar"] .stButton > button:hover { background: rgba(255,255,255,.5); color: var(--side-ink); transform: none; box-shadow: none; }
section[data-testid="stSidebar"] .stButton > button[kind="primary"] { background: #fff; color: var(--side-accent); box-shadow: 0 4px 12px -8px rgba(15,58,44,.5); }

/* ---------- Barre du haut ---------- */
.pv-topnav { display: flex; align-items: center; justify-content: space-between; gap: 1rem; min-height: 62px;
  margin: 0 calc(-1 * var(--gut)); padding: .5rem var(--gut); background: #fff; border-bottom: 1px solid var(--border); }
.pv-crumb { display: flex; align-items: baseline; gap: .6rem; font-size: .88rem; color: var(--muted); }
.pv-crumb i { font-style: normal; color: var(--border); }
.pv-crumb b { color: var(--ink); font-size: 1.02rem; font-weight: 700; }
.pv-tag { display: inline-flex; align-items: center; gap: .5rem; font-size: .7rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
  color: var(--accent); background: var(--mint-50); border: 1px solid var(--mint-200); padding: .45rem .85rem; }
.pv-tag::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--mint-400); }
.pv-soon { padding: .8rem 1.1rem; font-size: .9rem; background: var(--mint-100); border: 1px solid var(--mint-200); color: var(--ink); margin-top: 1rem; }

/* ---------- Menu profil (bas de la barre latérale) ---------- */
/* Menu 100 % CSS : il reste ouvert tant qu'il a le focus, un clic ailleurs le ferme. */
[data-testid="stElementContainer"]:has(.pv-profil) { margin-top: auto; }
.pv-profil { position: relative; border-top: 1px solid var(--side-border); padding-top: .8rem; outline: none; }
.pv-profil-btn { display: flex; align-items: center; gap: .55rem; width: 100%; border-radius: 14px; padding: .45rem .5rem;
  font-weight: 700; font-size: .85rem; color: var(--side-ink); cursor: pointer; user-select: none; }
.pv-profil-btn:hover, .pv-profil:focus-within .pv-profil-btn { background: rgba(255,255,255,.5); }
.pv-profil-btn .av { display: inline-grid; place-items: center; width: 38px; height: 38px; border-radius: 50%; background: #fff; color: var(--side-accent);
  font-weight: 800; font-size: .8rem; letter-spacing: .03em; flex-shrink: 0; box-shadow: 0 4px 12px -8px rgba(15,58,44,.6); }
.pv-profil-btn .nom { flex: 1 1 auto; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pv-profil-btn svg { margin-left: auto; flex-shrink: 0; width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; transition: transform .15s; }
.pv-profil:focus-within .pv-profil-btn svg { transform: rotate(180deg); }
.pv-profil-pop { display: none; position: absolute; left: 0; right: 0; bottom: calc(100% - .8rem + 8px); background: #fff; border: 1px solid var(--border);
  border-radius: 16px; padding: 1rem 1.1rem; box-shadow: 0 16px 40px -18px rgba(15,58,44,.55); z-index: 20; }
.pv-profil:focus-within .pv-profil-pop { display: block; }
.pv-profil-pop b { display: block; font-size: 1.05rem; color: var(--ink); }
.pv-profil-pop small { display: block; color: var(--muted); font-size: .85rem; margin: .15rem 0 .6rem; padding-bottom: .6rem; border-bottom: 1px solid var(--border); }
.pv-profil-pop a.out { display: flex; align-items: center; gap: .6rem; padding: .5rem .2rem; font-weight: 700; font-size: .92rem; color: var(--ink) !important; text-decoration: none !important; }
.pv-profil-pop a.out:hover { background: var(--mint-50); }
.pv-profil-pop a.out svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }

/* ---------- Hero ---------- */
.pv-hero { position: relative; isolation: isolate; display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, .9fr); gap: 3rem; align-items: center; padding: 2rem 0 1.8rem; }
.pv-hero::before { content: ""; position: absolute; z-index: -1; right: -8%; top: -18%; width: 62%; height: 130%; background: radial-gradient(closest-side, var(--mint-100), transparent); }
.pv-pill { display: inline-block; font-size: .68rem; letter-spacing: .14em; font-weight: 700; text-transform: uppercase; color: var(--accent); background: #fff; border: 1px solid var(--mint-200); padding: .35rem .8rem; }
.pv-hero h1 { margin: 1.1rem 0 1rem; padding: 0; font-size: clamp(2.1rem, 4.2vw, 3.5rem); font-weight: 800; line-height: 1.06; letter-spacing: -.025em; color: var(--ink); }
.pv-hero h1 .acc { color: var(--accent); }
.pv-hero p { margin: 0; color: var(--muted); font-size: 1.08rem; max-width: 50ch; }
.pv-visual { position: relative; overflow: hidden; width: 100%; max-width: 460px; justify-self: end; aspect-ratio: 1 / 1.04; background: #07140F; border: 1px solid var(--mint-200); box-shadow: 0 40px 70px -40px rgba(15,58,44,.75); }
.pv-visual svg { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
.pv-visual .tint { position: absolute; inset: 0; background: rgba(23,133,96,.14); }
.pv-visual .grid { position: absolute; inset: 0; background-image: linear-gradient(rgba(94,211,168,.14) 1px, transparent 1px), linear-gradient(90deg, rgba(94,211,168,.14) 1px, transparent 1px); background-size: 28px 28px; }
.pv-visual .line { position: absolute; left: 0; right: 0; top: 0; height: 3px; background: linear-gradient(90deg, transparent, #5ED3A8 20%, #fff 50%, #5ED3A8 80%, transparent); box-shadow: 0 0 20px 7px rgba(94,211,168,.7); animation: pvsweep 3.2s ease-in-out infinite alternate; }
.pv-visual i { position: absolute; width: 30px; height: 30px; border: 3px solid #5ED3A8; }
.pv-visual i:nth-of-type(1) { top: 14px; left: 14px; border-right: 0; border-bottom: 0; }
.pv-visual i:nth-of-type(2) { top: 14px; right: 14px; border-left: 0; border-bottom: 0; }
.pv-visual i:nth-of-type(3) { bottom: 14px; left: 14px; border-right: 0; border-top: 0; }
.pv-visual i:nth-of-type(4) { bottom: 14px; right: 14px; border-left: 0; border-top: 0; }
.pv-chip { position: absolute; left: 50%; transform: translateX(-50%); padding: .3rem .85rem; background: rgba(7,20,15,.82); border: 1px solid rgba(94,211,168,.6); color: #E3F7EE; font-size: .72rem; font-weight: 700; letter-spacing: .05em; white-space: nowrap; }
.pv-chip.top { top: 18px; } .pv-chip.bottom { bottom: 18px; }
@keyframes pvsweep { from { top: 0; } to { top: calc(100% - 3px); } }
@media (prefers-reduced-motion: reduce) { .pv-visual .line, .pv-scan .line { animation: none; top: 50%; } }
@media (max-width: 980px) { .pv-hero { grid-template-columns: minmax(0, 1fr); gap: 2rem; } .pv-visual { justify-self: start; max-width: 420px; } }

/* ---------- Avertissement et étapes ---------- */
.pv-alert { padding: .8rem 1.1rem; font-size: .9rem; background: #FFF8E8; border: 1px solid #F3DDA0; color: #7A5200; }
.pv-alert b { margin-right: .5rem; text-transform: uppercase; font-size: .7rem; letter-spacing: .1em; }
.pv-steps { display: flex; flex-wrap: wrap; gap: .7rem; margin: .2rem 0; }
.pv-step { display: flex; align-items: center; gap: .55rem; font-size: .85rem; font-weight: 600; color: var(--muted); padding: .45rem .9rem; background: #fff; border: 1px solid var(--border); }
.pv-step b { display: inline-flex; width: 22px; height: 22px; border-radius: 50%; align-items: center; justify-content: center; background: var(--mint-100); color: var(--accent); font-size: .75rem; }
.pv-step.active { color: var(--ink); border-color: var(--mint-400); }
.pv-step.active b, .pv-step.done b { background: var(--btn); color: #fff; }
.pv-step.done { color: var(--ink); }

/* ---------- Cartes ---------- */
.st-key-carte_gauche, .st-key-carte_droite { background: #fff; border: 1px solid var(--border); padding: 1.5rem; box-shadow: 0 12px 32px -24px var(--shadow); min-height: 460px; }
.pv-card-title { display: flex; align-items: center; gap: .6rem; font-size: 1.05rem; font-weight: 700; color: var(--ink); margin-bottom: .6rem; }
.pv-card-title span { display: inline-flex; width: 28px; height: 28px; align-items: center; justify-content: center; background: var(--mint-100); color: var(--accent); font-size: .85rem; }

/* ---------- Zone d'envoi ---------- */
[data-testid="stFileUploader"] section { border: 2px dashed var(--mint-400); background: var(--mint-50); padding: 1.4rem; }
[data-testid="stFileUploader"] section:hover { background: var(--mint-100); }
[data-testid="stFileUploader"] button { border: 1px solid var(--btn); color: var(--accent); background: #fff; font-weight: 600; }
[data-testid="stFileUploaderFile"] { padding: .6rem .8rem; background: var(--mint-50); border: 1px solid var(--border); }

/* ---------- Visionneuse et balayage ---------- */
.st-key-retirer_image button { width: 34px; min-height: 34px; height: 34px; padding: 0; border-radius: 50% !important; background: #fff; color: var(--danger);
  border: 1px solid var(--border); box-shadow: none; font-size: .9rem; line-height: 1; }
.st-key-retirer_image button:hover { background: #FDECEC; color: var(--danger); border: 1px solid #F3B9B9; }
.st-key-retirer_image { display: flex; justify-content: flex-end; }
[data-testid="stElementContainer"]:has(iframe[height="0"]) { position: absolute; width: 0; height: 0; overflow: hidden; margin: 0; }
.pv-fileinfo { font-size: .8rem; color: var(--muted); margin: -.2rem 0 0; font-variant-numeric: tabular-nums; }
.pv-stage { position: relative; height: min(54vh, 400px); overflow: hidden; background: #0B0F0E; border: 1px solid var(--border); }
.pv-stage img { display: block; width: 100%; height: 100%; object-fit: contain; }
.pv-scan { position: absolute; inset: 0; pointer-events: none; }
.pv-scan .tint { position: absolute; inset: 0; background: rgba(23,133,96,.22); }
.pv-scan .grid { position: absolute; inset: 0; background-image: linear-gradient(rgba(94,211,168,.22) 1px, transparent 1px), linear-gradient(90deg, rgba(94,211,168,.22) 1px, transparent 1px); background-size: 26px 26px; }
.pv-scan .line { position: absolute; left: 0; right: 0; top: 0; height: 3px; background: linear-gradient(90deg, transparent, #5ED3A8 20%, #fff 50%, #5ED3A8 80%, transparent); box-shadow: 0 0 18px 6px rgba(94,211,168,.75); animation: pvsweep 1.7s ease-in-out infinite alternate; }
.pv-scan .line::after { content: ""; position: absolute; left: 0; right: 0; bottom: 3px; height: 70px; background: linear-gradient(to top, rgba(94,211,168,.45), transparent); }
.pv-scan i { position: absolute; width: 34px; height: 34px; border: 4px solid #5ED3A8; }
.pv-scan i:nth-of-type(1) { top: 12px; left: 12px; border-right: 0; border-bottom: 0; }
.pv-scan i:nth-of-type(2) { top: 12px; right: 12px; border-left: 0; border-bottom: 0; }
.pv-scan i:nth-of-type(3) { bottom: 12px; left: 12px; border-right: 0; border-top: 0; }
.pv-scan i:nth-of-type(4) { bottom: 12px; right: 12px; border-left: 0; border-top: 0; }
.pv-scan .chip { position: absolute; left: 50%; bottom: 16px; transform: translateX(-50%); padding: .35rem .9rem; background: rgba(10,26,21,.85); border: 1px solid #5ED3A8; color: #E3F7EE; font-size: .78rem; font-weight: 700; letter-spacing: .04em; white-space: nowrap; }

/* ---------- Boutons ---------- */
.stButton > button, .stDownloadButton > button {
  background: linear-gradient(135deg, var(--btn), var(--btn2)); color: #fff; border: none; padding: .8rem 1.4rem; font-weight: 700; letter-spacing: .01em;
  box-shadow: 0 10px 22px -12px var(--shadow); transition: transform .15s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover { transform: translateY(-1px); color: #fff; border: none; }
.stButton > button:disabled { background: #8FB3A5; box-shadow: none; }
.st-key-changer_image button, .st-key-exporter_rapport button, .st-key-telecharger_carte button { background: #fff; color: var(--accent); border: 1px solid var(--btn); box-shadow: none; }
.st-key-changer_image button:hover, .st-key-exporter_rapport button:hover, .st-key-telecharger_carte button:hover { background: var(--mint-100); color: var(--accent); border: 1px solid var(--btn); }

/* ---------- Etat vide, résultat, infos ---------- */
.pv-empty { text-align: center; padding: 2.6rem 1rem; color: var(--muted); border: 1.5px dashed var(--border); background: var(--mint-50); }
.pv-empty .ico { font-size: 2.4rem; }
.pv-empty b { display: block; color: var(--ink); margin: .4rem 0 .2rem 0; }
.pv-result { display: flex; align-items: center; gap: 1.4rem; padding: 1.3rem; margin-top: 1rem; background: color-mix(in srgb, var(--c) 8%, #fff); border: 1px solid color-mix(in srgb, var(--c) 35%, #fff); }
.pv-ring { --size: 112px; width: var(--size); height: var(--size); border-radius: 50%; flex-shrink: 0; display: flex; align-items: center; justify-content: center; position: relative; background: conic-gradient(var(--c) calc(var(--p) * 1%), var(--ring-track) 0); }
.pv-ring::before { content: ""; position: absolute; inset: 11px; background: #fff; border-radius: 50%; }
.pv-ring span { position: relative; font-size: 1.5rem; font-weight: 800; color: var(--c); }
.pv-badge { display: inline-block; font-size: .7rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: #fff; background: var(--c); padding: .25rem .65rem; margin-bottom: .45rem; }
.pv-result h3 { margin: 0 0 .3rem 0; padding: 0; font-size: 1.15rem; color: var(--ink); }
.pv-result p { margin: 0; color: var(--muted); font-size: .86rem; }
.pv-meta { margin-top: 1rem; border: 1px solid var(--border); }
.pv-meta div { display: flex; justify-content: space-between; gap: 1rem; padding: .6rem .9rem; font-size: .85rem; border-bottom: 1px solid var(--border); }
.pv-meta div:last-child { border-bottom: none; }
.pv-meta span { color: var(--muted); }
.pv-meta b { color: var(--ink); font-weight: 600; text-align: right; word-break: break-all; }

/* ---------- Espacement des éléments dans les cartes ---------- */
.st-key-carte_gauche > [data-testid="stVerticalBlock"],
.st-key-carte_droite > [data-testid="stVerticalBlock"] { gap: 1.4rem; }
.st-key-carte_droite .pv-result { margin: .2rem 0 .4rem; }
.st-key-carte_droite .pv-meta { margin-top: .4rem; }
.st-key-carte_droite .stButton, .st-key-carte_droite .stDownloadButton { margin-bottom: .2rem; }

/* ---------- Carte de chaleur (US9) ---------- */
.st-key-carte_chaleur { background: #fff; border: 1px solid var(--border); padding: 1.5rem; box-shadow: 0 12px 32px -24px var(--shadow); }
.st-key-carte_chaleur > [data-testid="stVerticalBlock"] { gap: 1.2rem; }
.pv-hm-tag { display: inline-block; font-size: .7rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; padding: .25rem .65rem; margin-bottom: .6rem; }
.pv-hm-tag.orig { color: var(--accent); background: var(--mint-100); border: 1px solid var(--mint-200); }
.pv-hm-tag.heat { color: #fff; background: var(--danger); border: 1px solid var(--danger); }
.pv-hm-stage { background: #0B0F0E; border: 1px solid var(--border); aspect-ratio: 1 / 1; overflow: hidden; max-width: 520px; margin: 0 auto; }
.pv-hm-stage img { display: block; width: 100%; height: 100%; object-fit: contain; }
.pv-hm-cap { font-size: .8rem; color: var(--muted); margin-top: .5rem; text-align: center; }
.pv-legend { max-width: 520px; margin: .2rem auto 0; }
.pv-legend-bar { height: 12px; background: linear-gradient(90deg, #0B1F8F 0%, #00B4D8 35%, #FFE14D 65%, #D62828 100%); }
.pv-legend-labels { display: flex; justify-content: space-between; font-size: .8rem; color: var(--muted); margin-top: .35rem; }

/* ---------- Pied de page ---------- */
.pv-footer { margin: 3rem calc(-1 * var(--gut)) 0; padding: 2.6rem var(--gut) 1.3rem; background: var(--side-bg); color: var(--side-ink); border-top: 1px solid var(--side-border); }
.pv-footer .top { display: grid; grid-template-columns: 1.5fr 1fr 1.2fr 1.2fr; gap: 2.4rem; }
.pv-footer .logo { display: flex; align-items: center; gap: .75rem; }
.pv-footer .logo img { width: 48px; height: 48px; object-fit: cover; box-shadow: 0 6px 16px -8px rgba(15,58,44,.5); }
.pv-footer .logo b { font-size: 1.2rem; font-weight: 800; color: var(--side-ink); }
.pv-footer .logo b span { color: var(--side-accent); }
.pv-footer .brand p { margin: 1rem 0 0; font-size: .88rem; line-height: 1.65; color: var(--side-muted); max-width: 34ch; }
.pv-footer h4 { margin: 0 0 .9rem; padding: 0; font-size: .72rem; letter-spacing: .16em; text-transform: uppercase; color: var(--side-accent); }
.pv-footer ul { list-style: none !important; margin: 0 !important; padding: 0 !important; display: flex; flex-direction: column; gap: .6rem; font-size: .9rem; }
.pv-footer li { margin: 0 !important; padding: 0 !important; list-style: none !important; }
.pv-footer p { margin: 0; }
.pv-footer a { color: var(--side-ink) !important; text-decoration: none !important; cursor: pointer; }
.pv-footer a:hover { color: var(--side-accent) !important; text-decoration: underline !important; }
.pv-footer .bottom { display: flex; justify-content: space-between; gap: .6rem 2rem; flex-wrap: wrap; margin-top: 2rem; padding-top: 1.1rem; border-top: 1px solid var(--side-border); font-size: .8rem; color: var(--side-muted); }
@media (max-width: 980px) { .pv-footer .top { grid-template-columns: repeat(2, minmax(0, 1fr)); } .pv-footer .brand { grid-column: 1 / -1; } }
</style>
""".replace("__INIT__", INITIALES)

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


def bloc_topnav(titre: str) -> str:
    return html(f"""
    <div class="pv-topnav">
      <nav class="pv-crumb"><span>PulmoVision</span><i>/</i><b>{esc(titre)}</b></nav>
      <span class="pv-tag">Prototype académique</span>
    </div>
    """)


def bloc_hero() -> str:
    return html(f"""
    <div class="pv-hero">
      <div>
        <span class="pv-pill">Imagerie médicale · Intelligence artificielle</span>
        <h1>Une aide à la détection de la <span class="acc">pneumonie</span> sur radiographie thoracique</h1>
        <p>Envoie une radiographie : PulmoVision la balaie avec un modèle Vision Transformer, puis affiche le verdict et sa probabilité.</p>
      </div>
      <div class="pv-visual">
        {XRAY_SVG}
        <div class="tint"></div><div class="grid"></div><div class="line"></div>
        <i></i><i></i><i></i><i></i>
        <span class="pv-chip top">Radiographie thoracique</span>
        <span class="pv-chip bottom">Balayage du modèle</span>
      </div>
    </div>
    """)


def bloc_avertissement() -> str:
    return html(
        '<div class="pv-alert"><b>Avertissement</b>Prototype académique, ne remplace pas l\'avis d\'un médecin.</div>'
    )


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


def bloc_footer() -> str:
    uri = logo_uri()
    img = f'<img src="{uri}" alt="Logo PulmoVision">' if uri else ""
    return html(f"""
    <div class="pv-footer">
      <div class="top">
        <div class="brand">
          <div class="logo">{img}<b>Pulmo<span>Vision</span></b></div>
          <p>Outil d'aide à l'analyse de radiographies thoraciques par intelligence artificielle. Prototype à visée pédagogique.</p>
        </div>
        <div><h4>Outil</h4><ul><li><a href="?page=analyse" target="_self">Analyse</a></li><li><a href="?page=historique" target="_self">Historique</a></li><li><a href="?page=dashboard" target="_self">Tableau de bord</a></li></ul></div>
        <div><h4>Le projet</h4><ul><li>Module Agile Project Management</li><li>Cycle ingénieur · 2026-2027</li><li>Modèle Vision Transformer</li></ul></div>
        <div><h4>Établissement</h4><ul><li>Université Cadi Ayyad</li><li>Faculté des Sciences et Techniques</li><li>Marrakech, Maroc</li></ul></div>
      </div>
      <div class="bottom">
        <span>© 2026 PulmoVision · Université Cadi Ayyad · FST Marrakech</span>
        <span>Les résultats ne constituent pas un diagnostic.</span>
      </div>
    </div>
    """)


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
def bloc_profil() -> str:
    return html(f"""
    <div class="pv-profil" tabindex="0">
      <div class="pv-profil-pop">
        <b>{esc(NOM_COMPLET)}</b><small>{esc(ROLE)}</small>
        <a class="out" href="?logout=1" target="_self">
          <svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/></svg>Se déconnecter
        </a>
      </div>
      <div class="pv-profil-btn"><span class="av">{esc(INITIALES)}</span><span class="nom">{esc(NOM_COMPLET)}</span>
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

# Le lien « Se déconnecter » du menu profil ouvre ?logout=1 dans l'adresse.
if st.query_params.get("logout"):
    st.session_state["page"] = "analyse"
    st.session_state["message"] = "Déconnexion : disponible avec l'authentification (Sprint 3)."
    st.session_state.pop("gemini_cle", None)
    st.query_params.clear()

page = st.session_state.get("page", "analyse")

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
                r = requests.post(
                    f"{API_URL}/report",
                    files={"file": (nom_generique(fichier), fichier.getvalue(), fichier.type)},
                    headers=entetes_gemini(),
                    timeout=120,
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


def appeler_explain(fichier):
    """Envoie l'image à POST /explain (US9).

    Renvoie (png, None) si tout va bien, sinon (None, message d'erreur).
    """
    try:
        r = requests.post(
            f"{API_URL}/explain",
            files={"file": (nom_generique(fichier), fichier.getvalue(), fichier.type)},
            timeout=API_TIMEOUT,
        )
    except requests.exceptions.ConnectionError:
        return None, "Serveur arrêté ou injoignable : vérifie que l'API est lancée."
    except requests.exceptions.Timeout:
        return None, "Délai dépassé : la carte de chaleur met trop de temps. Réessaie."
    except requests.exceptions.RequestException:
        return None, "Erreur de communication avec le serveur. Réessaie."

    if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/png"):
        return r.content, None
    if r.status_code in (400, 413, 415, 422):
        return None, f"Fichier refusé : {detail_api(r, 'Fichier refusé par le serveur.')}"
    if r.status_code == 401:
        return None, "Session expirée : reconnecte-toi."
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


def api_get(chemin: str, jeton: str):
    """GET authentifié. Renvoie (données, None) ou (None, message d'erreur)."""
    try:
        r = requests.get(
            f"{API_URL}{chemin}",
            headers={"Authorization": f"Bearer {jeton}"},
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
            return None, "Réponse inattendue de l'API."
    if r.status_code == 401:
        st.session_state.pop("jeton", None)
        return None, "Ta session a expiré. Reconnecte-toi."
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

    analyses, erreur = api_get("/analyses", jeton)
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
    detail, erreur = api_get(f"/analyses/{choix}", jeton)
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