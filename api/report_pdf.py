"""US17 : génération du rapport PDF (contenu fixe, sans IA générative)."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

MODEL_ID = "lxyuan/vit-xray-pneumonia-classification"
AVERTISSEMENT = "Prototype académique, ne remplace pas l'avis d'un médecin."
LABELS = {"normal": "Normal", "pneumonia": "Pneumonie"}
COULEURS = {"normal": colors.HexColor("#2A9D8F"), "pneumonia": colors.HexColor("#D64545")}
VERT = colors.HexColor("#1F5F6B")
LOGO = Path(__file__).parent / "assets" / "logo.png"  # chemin fixe, jamais un nom venant du client


def _image_flowable(image: Image.Image, max_w: float, max_h: float) -> RLImage:
    """Ré-encode l'image en PNG (supprime les métadonnées EXIF) et la met à l'échelle."""
    img = image.convert("RGB")
    img.thumbnail((1200, 1200))
    buf = BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    ratio = min(max_w / img.width, max_h / img.height)
    return RLImage(buf, width=img.width * ratio, height=img.height * ratio)


def _logo_flowable(max_h: float, max_w: float):
    """Logo de l'application, ou None s'il est absent ou illisible."""
    if not LOGO.exists():
        return None
    try:
        with Image.open(LOGO) as logo:
            largeur_px, hauteur_px = logo.size
        ratio = min(max_w / largeur_px, max_h / hauteur_px)
        return RLImage(str(LOGO), width=largeur_px * ratio, height=hauteur_px * ratio,
                       mask="auto")
    except Exception:
        return None


def build_report(image: Image.Image, label: str, confidence: float,
                 analysis_id: str | None = None,
                 created_at: datetime | None = None,
                 carte: Image.Image | None = None,
                 carte_indisponible: bool = False) -> tuple[bytes, str]:
    """Renvoie (octets du PDF, identifiant de l'analyse).

    carte : carte de chaleur superposée à la radiographie (US9), affichée à côté de l'image
    originale. carte_indisponible : signale dans le rapport que la carte n'a pas pu être calculée.
    """
    if label not in LABELS:
        raise ValueError("Étiquette inconnue.")
    analysis_id = analysis_id or uuid4().hex[:12].upper()
    created_at = created_at or datetime.now()
    pct = round(min(max(confidence, 0.0), 1.0) * 100)  # même arrondi que l'interface

    styles = getSampleStyleSheet()
    titre = ParagraphStyle("titre", parent=styles["Title"], textColor=VERT, fontSize=22)
    normal = ParagraphStyle("normal", parent=styles["Normal"], fontSize=11, leading=15)
    verdict = ParagraphStyle("verdict", parent=normal, fontSize=14, leading=18,
                             textColor=COULEURS[label])
    alerte = ParagraphStyle("alerte", parent=normal, textColor=colors.HexColor("#7A5200"),
                            backColor=colors.HexColor("#FFF7E6"), borderPadding=8)

    titre_gauche = ParagraphStyle("titre_gauche", parent=titre, alignment=0)  # aligné à gauche
    logo = _logo_flowable(2 * cm, 2.6 * cm)
    entete_texte = [
        Paragraph("PulmoVision", titre_gauche),
        Paragraph("Rapport d'analyse d'une radiographie thoracique", normal),
    ]
    if logo is not None:
        entete = Table([[logo, entete_texte]], colWidths=[3 * cm, 13 * cm])
        entete.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ]))
        elements_entete = [entete]
    else:
        elements_entete = entete_texte

    lignes = [
        ("Identifiant d'analyse", analysis_id),
        ("Date et heure", created_at.strftime("%d/%m/%Y %H:%M")),
        ("Modèle utilisé", MODEL_ID),
        ("Résultat", f"<b>{LABELS[label]}</b>"),
        ("Probabilité", f"{pct} %"),
    ]
    cellules = []
    for nom, valeur in lignes:
        style = verdict if nom == "Résultat" else normal
        cellules.append([Paragraph(nom, normal), Paragraph(valeur, style)])
    tableau = Table(cellules, colWidths=[5 * cm, 11 * cm])
    tableau.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBE7DE")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF6FB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))

    if carte is not None:
        legende = ParagraphStyle("legende", parent=normal, fontSize=9, leading=12,
                                 alignment=1, textColor=colors.HexColor("#5B7A70"))
        original_carre = image.convert("RGB").resize((448, 448))  # même cadrage que la carte
        images = Table(
            [[_image_flowable(original_carre, 7.6 * cm, 7.6 * cm),
              _image_flowable(carte, 7.6 * cm, 7.6 * cm)],
             [Paragraph("<b>Image originale</b><br/>(recadrée en carré, comme vue par le modèle)", legende),
              Paragraph("<b>Carte de chaleur</b><br/>(zones les plus influentes pour le modèle)",
                        legende)]],
            colWidths=[8 * cm, 8 * cm],
        )
        images.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 1), (-1, 1), 4),
        ]))
        note_carte = Paragraph(
            "<b>Carte de chaleur.</b> La zone colorée, du bleu (influence faible) au rouge "
            "(influence forte), est la région la plus influente pour la décision du modèle. "
            "Ce n'est pas une localisation certaine de lésion ni un diagnostic.",
            alerte,
        )
        corps_images = [images, Spacer(1, 0.5 * cm), note_carte]
    else:
        corps_images = [_image_flowable(image, 16 * cm, 10 * cm)]
        if carte_indisponible:
            corps_images += [Spacer(1, 0.3 * cm),
                             Paragraph("Carte de chaleur non disponible pour cette analyse.", normal)]

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2.5 * cm, rightMargin=2.5 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
        title=f"Rapport PulmoVision {analysis_id}",
        author="PulmoVision", creator="PulmoVision", subject="Rapport d'analyse",
    )
    doc.build([
        *elements_entete,
        Spacer(1, 0.6 * cm),
        tableau,
        Spacer(1, 0.6 * cm),
        *corps_images,
        Spacer(1, 0.6 * cm),
        Paragraph(f"<b>Avertissement.</b> {AVERTISSEMENT}", alerte),
    ])
    return buffer.getvalue(), analysis_id