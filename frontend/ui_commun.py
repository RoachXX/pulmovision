import base64
from html import escape as esc
from pathlib import Path

LOGO = Path(__file__).parent / "assets" / "logo.png"

# Utilisateur affiché en haut à droite (avatar = initiales nom + prénom).
UTILISATEUR_PRENOM = "Hanan"
UTILISATEUR_NOM = "Esskoury"
ROLE = "Médecin"  # ou "Radiologue", "Photographe"...
INITIALES = (UTILISATEUR_NOM[:1] + UTILISATEUR_PRENOM[:1]).upper()
NOM_COMPLET = f"{UTILISATEUR_PRENOM} {UTILISATEUR_NOM}"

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
