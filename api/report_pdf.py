"""US17 : génération du rapport PDF (contenu fixe, sans IA générative).

Compte rendu facultatif (texte_medecin) rédigé par Gemini : voir gemini_report.py.
"""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
    Table, TableStyle,
)

MODEL_ID = "lxyuan/vit-xray-pneumonia-classification"
AVERTISSEMENT = "Prototype académique, ne remplace pas l'avis d'un médecin."
MENTION_IA = ("Texte généré par IA à partir de la radiographie et du résultat du modèle, "
              "à relire, modifier et valider par un médecin.")
MENTION_CARTE = ("La zone colorée de la carte de chaleur est la région la plus influente pour le "
                 "modèle ; ce n'est pas une localisation certaine de lésion et ne constitue pas "
                 "un diagnostic.")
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


def _bloc_signature(normal: ParagraphStyle) -> Table:
    """Encadré vide à remplir à la main : le PDF ne paraît jamais déjà signé."""
    petit = ParagraphStyle("petit", parent=normal, fontSize=9, leading=12,
                           textColor=colors.HexColor("#5B7A70"))
    tableau = Table(
        [[Paragraph("Nom et prénom du médecin", petit), Paragraph("Date", petit)],
         ["", ""],
         [Paragraph("Signature et cachet", petit), ""],
         ["", ""]],
        colWidths=[10 * cm, 6 * cm],
        rowHeights=[0.7 * cm, 1.1 * cm, 0.7 * cm, 3 * cm],
    )
    tableau.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#1F5F6B")),
        ("LINEBELOW", (0, 1), (-1, 1), 0.5, colors.HexColor("#CBE7DE")),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#CBE7DE")),
        ("LINEAFTER", (0, 0), (0, 1), 0.5, colors.HexColor("#CBE7DE")),
        ("SPAN", (0, 2), (1, 2)),
        ("SPAN", (0, 3), (1, 3)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return tableau


def build_report(image: Image.Image, label: str, confidence: float,
                 analysis_id: str | None = None,
                 created_at: datetime | None = None,
                 carte: Image.Image | None = None,
                 carte_indisponible: bool = False,
                 *,
                 statut: str | None = None,
                 verdict_corrige: str | None = None,
                 date_decision: datetime | None = None,
                 texte_medecin: str | None = None) -> tuple[bytes, str]:
    """Renvoie (octets du PDF, identifiant de l'analyse).

    Les paramètres après « * » sont obligatoirement passés par mot-clé : l'ordre des
    paramètres de l'US17 et de l'US9 ne change pas.

    US18 : statut (« pending », « validated » ou « corrected »), verdict_corrige et
    date_decision sont facultatifs. Le résultat du modèle reste toujours affiché ; après
    une décision, le verdict final du relecteur est ajouté.

    US9 : carte est la carte de chaleur superposée à la radiographie, affichée à côté de
    l'image originale. carte_indisponible signale que la carte n'a pas pu être calculée.

    Compte rendu : texte_medecin (facultatif) est un texte formel généré par une IA. Il est
    placé sur une 2e page, avec l'encadré vide (nom, date, signature, cachet). Un seul
    avertissement figure à la fin du rapport.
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

    legende = ParagraphStyle("legende", parent=normal, fontSize=9, leading=12,
                             alignment=1, textColor=colors.HexColor("#5B7A70"))
    if carte is not None:
        original_carre = image.convert("RGB").resize((448, 448))  # même cadrage que la carte
        images = Table(
            [[_image_flowable(original_carre, 7.6 * cm, 7.6 * cm),
              _image_flowable(carte, 7.6 * cm, 7.6 * cm)],

             [Paragraph("Radiographie", legende), Paragraph("Carte de chaleur", legende)]],

            colWidths=[8 * cm, 8 * cm],
        )
        images.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 1), (-1, 1), 4),
        ]))
        corps_images = [images]
    else:
        corps_images = [_image_flowable(image, 16 * cm, 10 * cm)]
        if carte_indisponible:
            corps_images += [Spacer(1, 0.3 * cm),
                             Paragraph("Carte de chaleur non disponible pour cette analyse.", legende)]

    # Un seul avertissement, à la fin : les phrases s'ajoutent selon le contenu du rapport.
    phrases = [AVERTISSEMENT]
    if texte_medecin:
        phrases.append(MENTION_IA)
    if carte is not None:
        phrases.append(MENTION_CARTE)
    avertissement = Paragraph("<b>Avertissement.</b> " + " ".join(phrases), alerte)

    if texte_medecin:
        sous_titre = ParagraphStyle("sous_titre", parent=styles["Heading2"], textColor=VERT)
        corps = escape(texte_medecin.strip()).replace("\n", "<br/>")
        fin = [
            *corps_images,
            PageBreak(),
            Paragraph("Compte rendu", sous_titre),
            Paragraph(f"Analyse n° {analysis_id}, du {created_at.strftime('%d/%m/%Y')}", normal),
            Spacer(1, 0.4 * cm),
            Paragraph(corps, normal),
            Spacer(1, 1 * cm),
            KeepTogether([_bloc_signature(normal)]),
            Spacer(1, 1 * cm),
            avertissement,
        ]
    else:
        fin = [*corps_images, Spacer(1, 0.6 * cm), avertissement]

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
        *fin,
    ])
    return buffer.getvalue(), analysis_id