"""Style des maquettes PulmoVision (landing page et connexion) pour Streamlit.

Uniquement de la présentation : aucune logique métier ici.
Les images et les polices sont dans le dossier `assets_pv/`.
"""

import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets_pv"


@lru_cache
def _lire(nom: str) -> str:
    return (ASSETS / nom).read_text(encoding="utf-8")


@lru_cache
def _uri(nom: str) -> str:
    types = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
    donnees = base64.b64encode((ASSETS / nom).read_bytes()).decode()
    return f"data:{types[nom.rsplit('.', 1)[1]]};base64,{donnees}"


def _remplir(texte: str) -> str:
    for cle, nom in (("__LOGO__", "logo.png"), ("__POUMONS__", "poumons.webp"),
                     ("__CARTE__", "carte.jpg"), ("__CTA1__", "cta1.jpg"), ("__CTA2__", "cta2.jpg")):
        if cle in texte:
            texte = texte.replace(cle, _uri(nom))
    return texte


def _injecter_css(css: str) -> None:
    st.html(f"<style>{_lire('polices.css')}\n{css}</style>")


# ---------------------------------------------------------------------------
# Landing page (accueil public)
# ---------------------------------------------------------------------------
_CSS_PLEINE_PAGE = """
header[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stToolbar"] {display:none !important;}
[data-testid="stMainBlockContainer"] {padding:0 !important; max-width:100% !important;}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:0;}
[data-testid="stMain"] {scroll-behavior:smooth;}
"""

_CSS_LANDING = """
[data-testid="stApp"] {background:#F4F8FC !important;}
.pv h1,.pv h2,.pv h3,.pv h4,.pv h5 {padding:0; scroll-margin:0;}
/* ui_commun.py masque toutes les balises footer : on réaffiche celle de la landing */
.pv footer.foot {display:block;}
.pv .foot li, .pv .foot p {font-size:14px;}
.pv h1 {color:#fff !important;}
.pv h2,.pv h3,.pv h4,.pv h5,.pv summary {color:#0A1E33;}
.pv .cta h2 {color:#fff;}
.pv .foot h4 {color:#8AD6EE;}
.pv a, .pv a:visited {color:inherit; text-decoration:none;}
.pv .hero .b1, .pv .cta .b1 {color:#0A1E33;}
.pv .b1 {color:#fff;}
@media (max-width:900px) {
  .pv .w {padding:0 20px;}
  .pv .links, .pv .stage {display:none;}
  .pv .nav {flex-wrap:wrap; height:auto; padding-top:16px; gap:12px;}
  .pv .hg, .pv .fx, .pv .sg, .pv .sx, .pv .tg, .pv .pipe, .pv .fgd {grid-template-columns:1fr;}
  .pv .hg {min-height:0; padding-top:48px; padding-bottom:56px;}
  .pv .hero h1 {font-size:48px;}
  .pv .fx.rev .tx {order:0;}
  .pv .vis > * {max-width:100%;}
  .pv .fb {flex-direction:column;}
}
"""


def landing() -> None:
    """Affiche la landing page complète."""
    _injecter_css(_CSS_PLEINE_PAGE + _remplir(_lire("landing.css")) + _CSS_LANDING)
    st.html(_remplir(_lire("landing.html")))


# ---------------------------------------------------------------------------
# Connexion / inscription
# ---------------------------------------------------------------------------
def _icone(chemin: str) -> str:
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%238AA6C4' "
           f"stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'>{chemin}</svg>")
    return 'url("data:image/svg+xml,' + svg.replace("<", "%3C").replace(">", "%3E") + '")'


_MAIL = _icone("<rect x='2' y='4' width='20' height='16' rx='2'/><path d='m22 7-10 6L2 7'/>")
_CADENAS = _icone("<rect x='4' y='11' width='16' height='10' rx='2'/><path d='M8 11V7a4 4 0 0 1 8 0v4'/>")

_PERSONNE = _icone("<circle cx='12' cy='8' r='4'/><path d='M5 21v-1a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v1'/>")
_BOUCLIER = _icone("<path d='M12 3 5 6v6c0 4.5 3 7.5 7 9 4-1.500 7-4.500 7-9V6Z'/><path d='m9 12 2 2 4-4'/>")

_CSS_AUTH = """
[data-testid="stApp"] {
  background:
    radial-gradient(ellipse 80% 60% at 20% 0%, #0b2a5e 0, transparent 60%),
    radial-gradient(ellipse 70% 60% at 90% 100%, #06304a 0, transparent 60%),
    linear-gradient(160deg, #030b24, #020617 55%, #04122e) !important;
  color:#eaf6ff; font-family:Manrope, system-ui, sans-serif;
}
[data-testid="stMainBlockContainer"] {max-width:1280px !important; padding:20px 32px 32px !important; margin:0 auto;}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:1rem;}

/* connexion : poumons à gauche, formulaire à droite, même en petite fenêtre */
[data-testid="stHorizontalBlock"]:has(.st-key-auth_carte) {display:grid !important;
  grid-template-columns:minmax(0,1fr) minmax(0,1.1fr) !important; align-items:start;}
[data-testid="stHorizontalBlock"]:has(.st-key-auth_carte) > [data-testid="stColumn"] {width:auto !important; min-width:0 !important;}
/* très petit écran (téléphone) : le formulaire seul */
@media (max-width:520px) {
  [data-testid="stHorizontalBlock"]:has(.st-key-auth_carte) {grid-template-columns:minmax(0,1fr) !important;}
  [data-testid="stColumn"]:has(.pva-scene) {display:none !important;}
}

@media (min-width:521px) and (max-width:700px) {
  .st-key-auth_carte {padding:14px !important;}
  .st-key-auth_mode button {padding:0 4px !important;}
}

/* pendant la connexion : écran de chargement qui couvre toute la page */
.pva-attente {position:fixed !important; inset:0; z-index:999999; background:#020617;}

/* bouton retour + marque */
.st-key-auth_retour button {border-radius:999px !important; background:rgba(255,255,255,.04) !important;
  border:1px solid rgba(138,214,238,.2) !important; color:#ddf1f8 !important; padding:8px 18px !important;}
.st-key-auth_retour button:hover {background:rgba(94,197,228,.1) !important; border-color:rgba(138,214,238,.5) !important;}
.st-key-auth_retour button p {font:700 14px Manrope, sans-serif !important;}
.pva-marque {display:flex; align-items:center; gap:12px; font:700 22px Sora, sans-serif; color:#fff;}
.pva-marque img {width:56px; height:56px; border-radius:16px;}
.pva-marque i {font-style:normal; color:#2caa9c;}
.pva-marque.petite {justify-content:flex-end; font-size:18px;}
.pva-marque.petite img {width:44px; height:44px;}

/* colonne de gauche */
.pva-titre {font:800 clamp(2rem,4.2vw,3.6rem)/1.08 Sora, sans-serif; letter-spacing:-.025em; color:#fff; margin:28px 0 16px;}
.pva-titre span {display:block; background:linear-gradient(90deg,#5ec5e4,#8ad6ee,#6fccc0);
  -webkit-background-clip:text; background-clip:text; color:transparent;}
.pva-texte {max-width:28rem; font:500 15.5px/1.65 Manrope, sans-serif; color:#9db8d6; margin:0;}
.pva-scene {position:relative; width:min(100%,430px); aspect-ratio:1; margin-top:8px; perspective:900px;}
.pva-halo {position:absolute; inset:16%; border-radius:50%; filter:blur(12px);
  background:radial-gradient(circle, rgba(94,197,228,.2), rgba(31,106,158,.08) 55%, transparent 72%);}
.pva-onde {position:absolute; inset:13%; border-radius:50%; border:1px solid rgba(138,214,238,.4); animation:pvOnde 4.6s ease-out infinite;}
.pva-onde.b {animation-delay:2.3s; border-color:rgba(111,204,192,.3);}
@keyframes pvOnde {from {transform:scale(.72); opacity:.55;} to {transform:scale(1.25); opacity:0;}}
.pva-orbite {position:absolute; inset:4%; border-radius:50%; border:1px solid rgba(138,214,238,.35); animation:pvOrb 26s linear infinite;}
.pva-orbite.b {inset:-2%; border-color:rgba(94,197,228,.25); animation:pvOrb2 34s linear infinite;}
.pva-orbite::after {content:""; position:absolute; top:-5px; left:50%; width:10px; height:10px; border-radius:50%;
  background:#8ad6ee; box-shadow:0 0 16px 5px rgba(94,197,228,.7);}
@keyframes pvOrb {from {transform:rotate(-14deg) rotateX(68deg) rotate(0);} to {transform:rotate(-14deg) rotateX(68deg) rotate(1turn);}}
@keyframes pvOrb2 {from {transform:rotate(18deg) rotateX(72deg) rotate(1turn);} to {transform:rotate(18deg) rotateX(72deg) rotate(0);}}
.pva-poumons {position:absolute; inset:4%; perspective:1300px; animation:pvSouffle 6.5s ease-in-out infinite;
  filter:drop-shadow(0 0 34px rgba(94,197,228,.35));}
@keyframes pvSouffle {0%,100% {transform:scale(1) rotate(-1.2deg);} 50% {transform:scale(1.045) rotate(1.2deg);}}
.pva-tourne, .pva-plan {position:absolute; inset:0; transform-style:preserve-3d;}
.pva-tourne {animation:pvTour 22s linear infinite;}
.pva-plan.b {transform:rotateY(90deg);}
.pva-plan div {position:absolute; inset:0; background:url(__POUMONS__) center/cover; mix-blend-mode:screen; animation:pvFondu 22s linear infinite;}
.pva-plan.b div {animation-delay:-5.5s;}
@keyframes pvTour {to {transform:rotateY(1turn);}}
@keyframes pvFondu {0%,50%,100% {opacity:1;} 12.5%,37.5%,62.5%,87.5% {opacity:.5;} 25%,75% {opacity:0;}}

/* carte de verre */
.st-key-auth_carte {max-width:520px; margin:28px auto 0; padding:36px !important; border-radius:28px;
  border:1px solid rgba(138,214,238,.22) !important;
  background:linear-gradient(155deg, rgba(30,64,130,.42), rgba(6,20,48,.62) 55%, rgba(11,46,74,.5));
  backdrop-filter:blur(22px) saturate(1.4);
  box-shadow:0 30px 80px rgba(0,0,0,.55), 0 0 70px rgba(94,197,228,.1);}
.pva-h2 {font:700 26px Sora, sans-serif; letter-spacing:-.025em; color:#fff;}
.pva-sous {font:500 14px/1.6 Manrope, sans-serif; color:#9db8d6; margin-top:6px;}

/* sélecteur Connexion / Inscription */
.st-key-auth_mode, .st-key-auth_mode [data-testid="stButtonGroup"], .st-key-auth_mode [data-testid="stButtonGroup"] > div {width:100% !important;}
.st-key-auth_mode [data-testid="stButtonGroup"] > div:has(button) {display:grid !important; grid-template-columns:1fr 1fr; gap:0;
  padding:6px; border-radius:16px; border:1px solid rgba(138,214,238,.15); background:rgba(8,31,56,.7);}
.st-key-auth_mode button {width:100% !important; max-width:none !important; min-height:42px; border:0 !important;
  border-radius:12px !important; background:transparent !important; color:rgba(200,228,239,.6) !important;}
.st-key-auth_mode button p {font:800 14px Manrope, sans-serif !important;}
.st-key-auth_mode button[aria-checked="true"], .st-key-auth_mode button[kind="segmented_controlActive"] {color:#fff !important;
  background:linear-gradient(90deg,#2b86b8,#3aa9cc,#5ec5e4) !important; box-shadow:0 6px 22px rgba(14,165,233,.5);}

/* messages d'erreur */
.st-key-auth_carte [data-testid="stAlertContainer"] {background:rgba(214,69,69,.16) !important; border:1px solid rgba(255,150,150,.35); border-radius:14px;}
.st-key-auth_carte [data-testid="stAlertContainer"] p {color:#ffd6d6 !important; font-family:Manrope, sans-serif;}

/* champs */
.st-key-auth_carte [data-testid="stTextInputRootElement"] {height:58px; border-radius:16px !important;
  border:1px solid rgba(138,214,238,.2) !important; background:rgba(12,43,74,.6) !important; padding-left:44px;
  background-repeat:no-repeat !important;}
.st-key-auth_carte [data-testid="stTextInputRootElement"]:focus-within {border-color:rgba(94,197,228,.85) !important;
  box-shadow:0 0 0 4px rgba(94,197,228,.14), 0 0 22px rgba(94,197,228,.22);}
.st-key-auth_nom [data-testid="stTextInputRootElement"], .st-key-auth_prenom [data-testid="stTextInputRootElement"] {background:__PERSONNE__ 16px center / 20px no-repeat, rgba(12,43,74,.6) !important;}
.st-key-auth_password_confirm [data-testid="stTextInputRootElement"] {background:__BOUCLIER__ 16px center / 20px no-repeat, rgba(12,43,74,.6) !important;}
.st-key-auth_email [data-testid="stTextInputRootElement"] {background:__MAIL__ 16px center / 20px no-repeat, rgba(12,43,74,.6) !important;}
.st-key-auth_password [data-testid="stTextInputRootElement"], .st-key-reset_password [data-testid="stTextInputRootElement"],
.st-key-reset_confirmation [data-testid="stTextInputRootElement"] {background:__CADENAS__ 16px center / 20px no-repeat, rgba(12,43,74,.6) !important;}
.st-key-auth_carte [data-testid="stTextInputRootElement"] div {background:transparent !important; border:0 !important;}
.st-key-auth_carte input {color-scheme:dark; background:transparent !important; color:#fff !important; -webkit-text-fill-color:#fff;
  font:600 15px Manrope, sans-serif !important;}
/* suggestion et remplissage automatique du navigateur : texte lisible sur fond sombre */
.st-key-auth_carte input::selection {background:#2b86b8 !important; color:#fff !important; -webkit-text-fill-color:#fff;}
.st-key-auth_carte input:-webkit-autofill {-webkit-text-fill-color:#fff !important; caret-color:#fff;
  -webkit-box-shadow:0 0 0 100px #0c2b4a inset !important;}
.st-key-auth_carte input::placeholder {color:rgba(221,241,248,.55) !important; -webkit-text-fill-color:rgba(221,241,248,.55);}
.st-key-auth_carte [data-testid="stTextInputRootElement"] button {color:#8aa6c4 !important;}
.st-key-auth_carte [data-testid="InputInstructions"] {display:none;}

.st-key-auth_carte [data-testid="stForm"] {padding:0;}

/* cercle d'attente */
.pva-attente {display:flex; justify-content:center; align-items:center; gap:12px; font:600 14px Manrope, sans-serif; color:#c8e4ef;}
.pva-attente span {width:28px; height:28px; border-radius:50% !important; border:3px solid rgba(138,214,238,.2);
  border-top-color:#5ec5e4; animation:pvRoue .8s linear infinite;}
@keyframes pvRoue {to {transform:rotate(360deg);}}

/* boutons */
.st-key-auth_submit button {min-height:56px; border-radius:16px !important; border:0 !important; color:#fff !important;
  background:linear-gradient(100deg,#11426d,#2b86b8 45%,#48b4d6 75%,#2caa9c) !important; background-size:190% 100% !important;
  box-shadow:0 12px 34px rgba(43,143,174,.42), inset 0 0 0 1px rgba(200,228,239,.25);
  transition:background-position .7s ease, box-shadow .35s ease;}
.st-key-auth_submit button:hover {background-position:95% 50% !important; box-shadow:0 16px 44px rgba(94,197,228,.5);}
.st-key-auth_submit button p {font:800 15.5px Manrope, sans-serif !important;}
.st-key-auth_submit button p::after {content:"  →";}
.pva-question {text-align:center; font:500 14px Manrope, sans-serif; color:#9db8d6;}
.st-key-auth_bascule {display:flex; justify-content:center; align-items:center;}
.st-key-auth_bascule button {background:none !important; border:0 !important; color:#8ad6ee !important; padding:0 !important; min-height:0 !important;}
.st-key-auth_bascule button p {font:700 14px Manrope, sans-serif !important;}
.st-key-auth_oubli {display:flex; align-items:flex-end;}
.st-key-auth_oubli [data-testid="stElementContainer"], .st-key-auth_oubli [data-testid="stButton"] {width:auto !important;}
.st-key-auth_oubli button {background:none !important; border:0 !important; color:#8ad6ee !important; padding:0 !important; min-height:0 !important;}
.st-key-auth_oubli button p {font:700 14px Manrope, sans-serif !important;}
.pva-note {text-align:center; font:500 11.5px Manrope, sans-serif; color:#eaf6ff; border-top:1px solid rgba(200,228,239,.08); padding-top:16px;}
.pva-message {padding:12px 16px; border-radius:14px; font:600 14px Manrope, sans-serif; color:#d3f1ec;
  border:1px solid rgba(111,204,192,.3); background:rgba(44,170,156,.15);}
.pva-pied {margin-top:40px; padding-top:20px; border-top:1px solid rgba(200,228,239,.1);
  font:500 13px Manrope, sans-serif; color:rgba(200,228,239,.45);}
@media (max-width:900px) {
  .pva-marque.petite {display:none;}
  .pva-titre {font-size:2rem;}
}
@media (min-width:521px) and (max-width:700px) {
  .st-key-auth_carte {padding:14px !important;}
  .st-key-auth_carte {padding:24px !important;}
}
"""


def theme_auth() -> None:
    css = _CSS_AUTH.replace("__MAIL__", _MAIL).replace("__CADENAS__", _CADENAS)
    css = css.replace("__PERSONNE__", _PERSONNE).replace("__BOUCLIER__", _BOUCLIER)
    _injecter_css(_CSS_PLEINE_PAGE + _remplir(css))


def marque_auth(petite: bool = False) -> None:
    classe = "pva-marque petite" if petite else "pva-marque"
    st.html(f'<div class="{classe}"><img src="{_uri("logo.png")}" alt="Logo PulmoVision">'
            "<span>Pulmo<i>Vision</i></span></div>")


def presentation_auth(accroche: str) -> None:
    """Colonne de gauche de la page de connexion : titre et poumons animés."""
    plan = "".join(f'<div style="transform:translateZ({z}px)"></div>' for z in (-8, 0, 8))
    marque_auth()
    st.html(_remplir(f"""
    <div class="pva-titre">{accroche}<span>PulmoVision</span></div>
    <p class="pva-texte">L’aide à la lecture des radiographies thoraciques, pensée pour accompagner
    le regard du praticien, en toute clarté.</p>
    <div class="pva-scene" aria-hidden="true">
      <span class="pva-onde"></span><span class="pva-onde b"></span><span class="pva-halo"></span>
      <span class="pva-orbite"></span><span class="pva-orbite b"></span>
      <div class="pva-poumons"><div class="pva-tourne">
        <div class="pva-plan">{plan}</div><div class="pva-plan b">{plan}</div>
      </div></div>
    </div>
    """))


# ---------------------------------------------------------------------------
# Application (utilisateur connecté) : même palette et mêmes polices que la landing
# ---------------------------------------------------------------------------
_CSS_APP = """
/* Les couleurs de ui_commun.py passent au bleu de la landing page : on redéfinit ses variables. */
:root {
  --ink:#0A1E33; --muted:#4A6478; --border:#D6E4F0;
  --mint-50:#F4F8FC; --mint-100:#E8F2FA; --mint-200:#C8E4EF; --mint-400:#5EC5E4;
  --accent:#1F6A9E; --btn:#1F6A9E; --btn2:#2B86B8;
  --side-bg:#0A2440; --side-ink:#EAF6FF; --side-muted:#A9C4DC; --side-accent:#8AD6EE; --side-border:rgba(200,228,239,.18);
  --ring-track:#E8F2FA; --shadow:rgba(31,106,158,.28);
}
html, body, .stApp, .stApp button, .stApp input {font-family:Manrope, system-ui, sans-serif;}
.stApp {background:linear-gradient(180deg,#E8F2FA,#F4F8FC 520px);}

/* titres */
.pv-crumb b, .pv-card-title, .pv-result h3, .pv-footer .logo b, .pv-brand b, .pv-hm-cap b {
  font-family:'Bricolage Grotesque', sans-serif;}

/* arrondis de la landing (ui_commun met tout à angle droit) */
.st-key-carte_gauche, .st-key-carte_droite, .st-key-carte_chaleur {border-radius:18px;}
.pv-soon, .pv-alert, .pv-empty, .pv-meta, .pv-result, .pv-stage, .pv-hm-stage, .pv-fileinfo,
[data-testid="stFileUploader"] section, [data-testid="stDataFrame"] {border-radius:14px; overflow:hidden;}
.pv-tag, .pv-step, .pv-card-title span, .pv-badge, .pv-hm-tag, .stApp .stButton > button,
.stApp .stDownloadButton > button {border-radius:999px;}
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
  background:linear-gradient(120deg,#1F6A9E,#2B86B8 45%,#5EC5E4); color:#fff;}
section[data-testid="stSidebar"] .stButton > button:hover {background:rgba(255,255,255,.1); color:#fff;}
section[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {
  background:linear-gradient(120deg,#2B86B8,#5EC5E4);}
section[data-testid="stSidebar"] .stButton p, section[data-testid="stSidebar"] summary,
section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {color:var(--side-ink);}
.pv-profil-btn:hover, .pv-profil:focus-within .pv-profil-btn {background:rgba(255,255,255,.1);}
.pv-profil-btn .av {color:#1F6A9E;}
.pv-footer {background:linear-gradient(180deg,#0A2440,#06192C);}

/* bandeau d'accueil */
.pvx-hero {display:grid; grid-template-columns:1.3fr 1fr; align-items:center; gap:24px; overflow:hidden; padding:40px 48px;
  border-radius:24px; color:#fff; margin-top:8px;
  background:radial-gradient(60% 55% at 8% 100%, rgba(44,170,156,.28), transparent 70%),
             radial-gradient(55% 60% at 82% 30%, rgba(43,134,184,.3), transparent 70%),
             linear-gradient(150deg,#06192C,#0A2440 50%,#11426D);}
.pvx-hero small {font-size:12px; letter-spacing:.2em; text-transform:uppercase; font-weight:700; color:#8AD6EE;}
.pvx-hero .t {font:300 clamp(32px,3.8vw,52px)/1.05 'Bricolage Grotesque', sans-serif; letter-spacing:-.04em; margin:16px 0;}
.pvx-hero .t b {font-weight:700; background:linear-gradient(92deg,#5EC5E4,#2CAA9C); -webkit-background-clip:text;
  background-clip:text; color:transparent;}
.pvx-hero p {color:#DDF1F8; max-width:500px; margin:0;}
.pvx-hero img {width:100%; max-width:320px; justify-self:center; mix-blend-mode:screen;
  -webkit-mask-image:radial-gradient(closest-side,#000 62%,transparent 100%);
  mask-image:radial-gradient(closest-side,#000 62%,transparent 100%); animation:pvx-br 5.5s ease-in-out infinite;}
@keyframes pvx-br {50% {transform:scale(1.045);}}
@media (max-width:900px) {.pvx-hero {grid-template-columns:1fr; padding:28px;} .pvx-hero img {display:none;}}
"""


def theme_application() -> None:
    _injecter_css(_CSS_APP)


def bloc_hero() -> str:
    return (
        '<div class="pvx-hero"><div><small>Imagerie médicale · Intelligence artificielle</small>'
        '<div class="t">Voir plus clair dans <b>chaque</b> radiographie.</div>'
        "<p>PulmoVision indique la probabilité d'une pneumonie et montre la zone qui a guidé le modèle.</p></div>"
        f'<img src="{_uri("poumons.webp")}" alt=""></div>'
    )