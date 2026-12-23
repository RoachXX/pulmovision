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

from gemini_report import TEXTE_SECOURS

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
# Couleurs du site (voir frontend/ui_commun.py).
ENCRE = colors.black  # texte courant
VERT = colors.HexColor("#178560")
GRIS = colors.HexColor("#5B7A70")
BANDEAU = colors.HexColor("#BDEBD6")
FOND = colors.HexColor("#F2FBF7")
BORDURE = colors.HexColor("#C6EEDD")
FOND_AVERT = colors.HexColor("#FFF5E4")
TEXTE_AVERT = colors.HexColor("#7A5200")
COULEURS = {"normal": colors.HexColor("#1FA578"), "pneumonia": colors.HexColor("#D64545")}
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
    petit = ParagraphStyle("petit_signature", parent=normal, fontSize=8.5, leading=11,
                           textColor=GRIS)
    tableau = Table(
        [[Paragraph("Nom et prénom du médecin", petit), Paragraph("Date", petit),
          Paragraph("Signature et cachet", petit)],
         ["", "", ""]],
        colWidths=[6 * cm, 3.5 * cm, 6.5 * cm],
        rowHeights=[0.6 * cm, 1.9 * cm],
    )
    tableau.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, BORDURE),
        ("INNERGRID", (0, 0), (-1, -1), 0.8, BORDURE),
        ("BACKGROUND", (0, 0), (-1, 0), FOND),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return tableau


def _bloc_avertissement(phrases: list[str], petit: ParagraphStyle) -> Table:
    """Encadré crème avec texte brun, comme l'avertissement du site."""
    style = ParagraphStyle("avert", parent=petit, fontSize=8.5, leading=12,
                           textColor=TEXTE_AVERT)
    tableau = Table(
        [[Paragraph("<b>Avertissement.</b> " + " ".join(phrases), style)]],
        colWidths=[16 * cm],
    )
    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FOND_AVERT),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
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
    suivi de l'encadré vide (nom, date, signature, cachet), et les images passent en annexe.
    Un seul avertissement figure à la fin du rapport.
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
    normal = ParagraphStyle("normal", parent=styles["Normal"], fontSize=10, leading=13.5,
                            textColor=ENCRE)
    titre = ParagraphStyle("titre", parent=normal, fontName="Helvetica-Bold", fontSize=14,
                           leading=18, alignment=1)
    centre = ParagraphStyle("centre", parent=normal, alignment=1, fontSize=8.5, leading=11,
                            textColor=GRIS)
    droite = ParagraphStyle("droite", parent=normal, alignment=2, fontSize=9, leading=13)
    section = ParagraphStyle("section", parent=normal, fontName="Helvetica-Bold", fontSize=10,
                             textColor=VERT)
    texte_style = ParagraphStyle("texte", parent=normal, alignment=4, spaceAfter=5)
    petit = ParagraphStyle("petit", parent=normal, fontSize=8, leading=10.5, textColor=GRIS)

    def rubrique(nom):
        titre_section = Table([[Paragraph(nom, section)]], colWidths=[16 * cm])
        titre_section.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, -1), 1, BORDURE),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        return [Spacer(1, 0.25 * cm), titre_section, Spacer(1, 0.2 * cm)]

    def ligne(nom, valeur):
        return Paragraph(f"<b>{nom} :</b> {valeur}", normal)

    def pointilles(nom, n):
        return Paragraph(f"<b>{nom} :</b> <font color='#9FB8AE'>{'.' * n}</font>", normal)

    # En-tête : bandeau aux couleurs du site.
    logo = _logo_flowable(1.6 * cm, 1.7 * cm)
    nom_app = Paragraph(
        "<font size='17'><b>Pulmo<font color='#0B6B4B'>Vision</font></b></font><br/>"
        "Imagerie thoracique · Prototype académique",
        ParagraphStyle("etab", parent=normal, fontSize=8.5, leading=17))
    references = Paragraph(
        f"<b>Identifiant d'analyse :</b> {analysis_id}<br/>"
        f"<b>Date et heure :</b> {created_at.strftime('%d/%m/%Y %H:%M')}", droite)
    entete = Table([[logo or "", nom_app, references]], colWidths=[2.3 * cm, 7 * cm, 6.7 * cm])
    entete.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BANDEAU),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, -1), 2, VERT),
    ]))
    elements = [
        entete, Spacer(1, 0.4 * cm),
        Paragraph("COMPTE RENDU DE RADIOGRAPHIE THORACIQUE", titre),
        Paragraph("Rapport d'analyse d'une radiographie thoracique", centre),
    ]

    # Identification : remplie à la main, l'application n'enregistre aucune donnée du patient.
    patient = Table(
        [[pointilles("Nom et prénom du patient", 38), pointilles("Âge", 14)],
         [pointilles("Sexe", 24), pointilles("N° de dossier", 14)],
         [pointilles("Médecin prescripteur", 46), ""]],
        colWidths=[10.5 * cm, 5.5 * cm],
    )
    patient.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, BORDURE),
        ("BACKGROUND", (0, 0), (-1, -1), FOND),
        ("SPAN", (0, 2), (1, 2)),
    ]))
    elements += [*rubrique("IDENTIFICATION DU PATIENT"), patient,
                 *rubrique("INDICATION"), pointilles("Motif de l'examen", 90),
                 *rubrique("TECHNIQUE"),
                 Paragraph("Radiographie thoracique. Analyse assistée par ordinateur.", normal),
                 ligne("Modèle utilisé", MODEL_ID)]

    if texte_medecin:
        elements += rubrique("Compte rendu")
        elements += [Paragraph(escape(p.strip()).replace("\n", "<br/>"), texte_style)
                     for p in texte_medecin.strip().split("\n\n") if p.strip()]

    couleur = COULEURS[verdict_final or label]

    def fort(cle):
        return f"<font color='#{COULEURS[cle].hexval()[2:]}' size='13'><b>{LABELS[cle]}</b></font>"

    lignes = [ligne("Résultat", fort(label)), ligne("Probabilité", f"{pct} %")]
    if statut is not None:
        lignes.append(ligne("Statut", STATUTS[statut]))
        if date_decision is not None and statut != "pending":
            lignes.append(
                ligne("Date de la décision", date_decision.strftime("%d/%m/%Y %H:%M")))
    if verdict_final is not None:
        lignes.append(ligne("Verdict final (relecteur)", fort(verdict_final)))
    conclusion = Table([[p] for p in lignes], colWidths=[16 * cm])
    conclusion.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FOND),
        ("LINEBEFORE", (0, 0), (0, -1), 4, couleur),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elements.append(KeepTogether([*rubrique("CONCLUSION"), conclusion]))

    # Images : en annexe si un compte rendu existe, sinon sur la même page.
    taille = 7.4 * cm if texte_medecin else 5 * cm
    if carte is not None:
        original_carre = image.convert("RGB").resize((448, 448))  # même cadrage que la carte
        images = Table(
            [[_image_flowable(original_carre, taille, taille),
              _image_flowable(carte, taille, taille)],
             [Paragraph("Figure 1 : Radiographie", centre),
              Paragraph("Figure 2 : Carte de chaleur", centre)]],
            colWidths=[8 * cm, 8 * cm],
        )
        images.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"),
                                    ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        bloc_images = [images]
    else:
        bloc_images = [_image_flowable(image, 16 * cm, taille)]
        if carte_indisponible:
            bloc_images.append(
                Paragraph("Carte de chaleur non disponible pour cette analyse.", centre))

    # Un seul avertissement, à la fin : les phrases s'ajoutent selon le contenu du rapport.
    phrases = [AVERTISSEMENT]
    if texte_medecin and texte_medecin != TEXTE_SECOURS:
        phrases.append(MENTION_IA)
    if carte is not None:
        phrases.append(MENTION_CARTE)
    avertissement = _bloc_avertissement(phrases, petit)

    if texte_medecin:
        elements += [Spacer(1, 0.35 * cm), KeepTogether([_bloc_signature(normal)]),
                     PageBreak(), *rubrique("ANNEXE : IMAGERIE"), *bloc_images]
    else:
        elements += [*rubrique("IMAGERIE"), *bloc_images]
    elements += [Spacer(1, 0.3 * cm), avertissement]

    def pied_de_page(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(VERT)
        canvas.line(2.5 * cm, 1.3 * cm, A4[0] - 2.5 * cm, 1.3 * cm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(GRIS)
        canvas.drawString(2.5 * cm, 0.8 * cm, f"PulmoVision · Analyse n° {analysis_id}")
        canvas.drawRightString(A4[0] - 2.5 * cm, 0.8 * cm, f"Page {doc.page}")
        canvas.restoreState()

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2.5 * cm - 6, rightMargin=2.5 * cm - 6,
        topMargin=1 * cm, bottomMargin=1.6 * cm,
        title=f"Rapport PulmoVision {analysis_id}",
        author="PulmoVision", creator="PulmoVision", subject="Rapport d'analyse",
    )
    doc.build(elements, onFirstPage=pied_de_page, onLaterPages=pied_de_page)
    return buffer.getvalue(), analysis_id