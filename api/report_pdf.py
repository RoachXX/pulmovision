"""US17 : génération du rapport PDF (contenu fixe, sans IA générative).

Compte rendu facultatif (texte_medecin) rédigé par Gemini : voir gemini_report.py.
"""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image as RLImage, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
    Table, TableStyle,
)

from gemini_report import TEXTE_SECOURS

MODEL_ID = "lxyuan/vit-xray-pneumonia-classification"
AVERTISSEMENT = "Prototype académique, ne remplace pas l'avis d'un médecin."
MENTION_IA = "Texte généré par IA, à relire et valider par un médecin."
MENTION_CARTE = ("Les couleurs chaudes montrent la région la plus influente pour le modèle : ce "
                 "n'est pas une localisation certaine de lésion et ne constitue pas un diagnostic.")
LABELS = {"normal": "Normal", "pneumonia": "Pneumonie"}
STATUTS = {
    "pending": "En attente de relecture",
    "validated": "Validé par un relecteur",
    "corrected": "Corrigé par un relecteur",
}
# Couleurs du site (voir frontend/ui_commun.py).
ENCRE = colors.HexColor("#12332A")
VERT = colors.HexColor("#178560")
VERT_FONCE = colors.HexColor("#0B6B4B")
GRIS = colors.HexColor("#5B7A70")
BANDEAU = colors.HexColor("#BDEBD6")
FOND = colors.HexColor("#F2FBF7")
BORDURE = colors.HexColor("#DCEEE5")
MENTHE = colors.HexColor("#C6EEDD")
COULEURS = {"normal": colors.HexColor("#1FA578"), "pneumonia": colors.HexColor("#D64545")}
# Dégradé de la légende de la carte de chaleur, identique à celui du site.
LEGENDE = [(0, "#0B1F8F"), (0.35, "#00B4D8"), (0.65, "#FFE14D"), (1, "#D62828")]
LOGO = Path(__file__).parent / "assets" / "logo.png"  # chemin fixe, jamais un nom venant du client
POLICES = Path(__file__).parent / "assets" / "fonts"


def _polices() -> tuple[str, str]:
    """Police du site (Plus Jakarta Sans, licence OFL), Helvetica si elle est absente."""
    try:
        for nom, style in (("PJS", "Regular"), ("PJS-Bold", "Bold")):
            pdfmetrics.registerFont(TTFont(nom, str(POLICES / f"PlusJakartaSans-{style}.ttf")))
        pdfmetrics.registerFontFamily("PJS", normal="PJS", bold="PJS-Bold",
                                      italic="PJS", boldItalic="PJS-Bold")
        return "PJS", "PJS-Bold"
    except Exception:
        return "Helvetica", "Helvetica-Bold"


POLICE, GRAS = _polices()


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
    """Encadré discret, aux couleurs du site : une ligne par information."""
    titre = ParagraphStyle("avert_titre", parent=petit, fontName=GRAS, textColor=VERT_FONCE)
    tableau = Table(
        [[Paragraph("Avertissement", titre)]] + [[Paragraph(p, petit)] for p in phrases],
        colWidths=[16 * cm],
    )
    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FOND),
        ("LINEBEFORE", (0, 0), (0, -1), 3, MENTHE),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
    ]))
    return tableau


def _legende(style: ParagraphStyle):
    """Barre « Faible / Forte influence », comme sous la carte de chaleur du site."""
    largeur, pas = 7 * cm, 100
    barre = Drawing(largeur, 5)
    for i in range(pas):
        x = i / (pas - 1)
        for (a, ca), (b, cb) in zip(LEGENDE, LEGENDE[1:]):
            if a <= x <= b:
                couleur = colors.linearlyInterpolatedColor(
                    colors.HexColor(ca), colors.HexColor(cb), a, b, x)
                break
        barre.add(Rect(i * largeur / pas, 0, largeur / pas + 0.4, 5,
                       fillColor=couleur, strokeColor=None))
    droite = ParagraphStyle("leg_d", parent=style, alignment=2)
    gauche = ParagraphStyle("leg_g", parent=style, alignment=0)
    tableau = Table([[barre, ""], [Paragraph("Faible influence", gauche),
                                   Paragraph("Forte influence", droite)]],
                    colWidths=[largeur / 2] * 2)
    tableau.setStyle(TableStyle([("SPAN", (0, 0), (1, 0)),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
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
    normal = ParagraphStyle("normal", parent=styles["Normal"], fontName=POLICE, fontSize=9.5,
                            leading=13.5, textColor=ENCRE)
    titre = ParagraphStyle("titre", parent=normal, fontName=GRAS, fontSize=14,
                           leading=18)
    centre = ParagraphStyle("centre", parent=normal, alignment=1, fontSize=8, leading=11,
                            textColor=GRIS)
    droite = ParagraphStyle("droite", parent=normal, alignment=2, fontSize=8, leading=12,
                            textColor=GRIS)
    section = ParagraphStyle("section", parent=normal, fontName=GRAS, fontSize=10,
                             textColor=VERT)
    texte_style = ParagraphStyle("texte", parent=normal, spaceAfter=5)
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

    # En-tête blanc, comme la barre du haut du site.
    logo = _logo_flowable(1.5 * cm, 1.5 * cm)
    nom_app = Paragraph(
        f"<font name='{GRAS}' size='16'>Pulmo<font color='#0B6B4B'>Vision</font></font><br/>"
        "<font color='#5B7A70'>Imagerie thoracique · Prototype académique</font>",
        ParagraphStyle("etab", parent=normal, fontSize=8, leading=15))
    references = Paragraph(
        f"Identifiant d'analyse : <font color='#12332A'><b>{analysis_id}</b></font><br/>"
        f"Date et heure : <font color='#12332A'><b>"
        f"{created_at.strftime('%d/%m/%Y %H:%M')}</b></font>", droite)
    entete = Table([[logo or "", nom_app, references]], colWidths=[1.9 * cm, 7.4 * cm, 6.7 * cm])
    entete.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, 0), 0),
        ("RIGHTPADDING", (-1, 0), (-1, 0), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LINEBELOW", (0, 0), (-1, -1), 2, BANDEAU),
    ]))
    elements = [
        entete, Spacer(1, 0.4 * cm),
        Paragraph("Compte rendu de radiographie thoracique", titre),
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
    elements += [*rubrique("Identification du patient"), patient,
                 *rubrique("Indication"), pointilles("Motif de l'examen", 90),
                 *rubrique("Technique"),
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
        ("BACKGROUND", (0, 0), (-1, -1),
         colors.linearlyInterpolatedColor(colors.white, couleur, 0, 1, 0.08)),
        ("BOX", (0, 0), (-1, -1), 0.8,
         colors.linearlyInterpolatedColor(colors.white, couleur, 0, 1, 0.35)),
        ("LINEBEFORE", (0, 0), (0, -1), 4, couleur),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elements.append(KeepTogether([*rubrique("Conclusion"), conclusion]))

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
        bloc_images = [images, Spacer(1, 0.15 * cm), _legende(centre)]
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
                     PageBreak(), *rubrique("Annexe : imagerie"), *bloc_images]
    else:
        elements += [*rubrique("Imagerie"), *bloc_images]
    elements += [Spacer(1, 0.3 * cm), avertissement]

    def pied_de_page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(BANDEAU)
        canvas.rect(0, 0, A4[0], 1.25 * cm, stroke=0, fill=1)
        canvas.setFont(POLICE, 7.5)
        canvas.setFillColor(colors.HexColor("#0F3A2C"))
        canvas.drawString(2.5 * cm, 0.5 * cm, f"PulmoVision · Analyse n° {analysis_id}")
        canvas.drawRightString(A4[0] - 2.5 * cm, 0.5 * cm, f"Page {doc.page}")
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