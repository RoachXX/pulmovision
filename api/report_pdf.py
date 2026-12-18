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
STATUTS = {
    "pending": "En attente de relecture",
    "validated": "Validé par un relecteur",
    "corrected": "Corrigé par un relecteur",
}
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
                 statut: str | None = None,
                 verdict_corrige: str | None = None,
                 date_decision: datetime | None = None) -> tuple[bytes, str]:
    """Renvoie (octets du PDF, identifiant de l'analyse).

    US18 : statut (« pending », « validated » ou « corrected »), verdict_corrige et
    date_decision sont facultatifs. Sans statut, le rapport est identique à celui de l'US17.
    Le résultat du modèle reste toujours affiché ; après une décision, le verdict final
    du relecteur est ajouté.
    """
    if label not in LABELS:
        raise ValueError("Étiquette inconnue.")
    if statut is not None and statut not in STATUTS:
        raise ValueError("Statut inconnu.")
    if statut == "corrected" and verdict_corrige not in LABELS:
        raise ValueError("Verdict corrigé manquant ou inconnu.")
    verdict_final = None
    if statut == "validated":
        verdict_final = label
    elif statut == "corrected":
        verdict_final = verdict_corrige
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
    if statut is not None:
        lignes.append(("Statut", STATUTS[statut]))
        if date_decision is not None and statut != "pending":
            lignes.append(("Date de la décision", date_decision.strftime("%d/%m/%Y %H:%M")))
        if verdict_final is not None:
            lignes.append(("Verdict final (relecteur)", f"<b>{LABELS[verdict_final]}</b>"))
    cellules = []
    for nom, valeur in lignes:
        if nom == "Résultat":
            style = verdict
        elif nom == "Verdict final (relecteur)":
            style = ParagraphStyle("verdict_final", parent=verdict, textColor=COULEURS[verdict_final])
        else:
            style = normal
        cellules.append([Paragraph(nom, normal), Paragraph(valeur, style)])
    tableau = Table(cellules, colWidths=[5 * cm, 11 * cm])
    tableau.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBE7DE")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF6FB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))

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
        _image_flowable(image, 16 * cm, 10 * cm),
        Spacer(1, 0.6 * cm),
        Paragraph(f"<b>Avertissement.</b> {AVERTISSEMENT}", alerte),
    ])
    return buffer.getvalue(), analysis_id