"""
ai_backend/scoring/pdf_report.py
----------------------------------
Génère un rapport PDF détaillé après chaque session de simulation AVA.
Utilise ReportLab pour créer un document structuré et professionnel.

Usage:
    from ai_backend.scoring.pdf_report import generate_session_report
    pdf_bytes = generate_session_report(score_data, messages, config, coach_feedback)
"""

import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# ── Palette couleurs VITAL SA ────────────────────────────────────────────────
VITAL_BLUE      = colors.HexColor("#1a5276")
VITAL_BLUE_LIGHT= colors.HexColor("#2980b9")
VITAL_GREEN     = colors.HexColor("#27ae60")
VITAL_ORANGE    = colors.HexColor("#f39c12")
VITAL_RED       = colors.HexColor("#e74c3c")
VITAL_GREY_BG   = colors.HexColor("#f4f6f7")
VITAL_GREY_LINE = colors.HexColor("#d5d8dc")
WHITE           = colors.white
BLACK           = colors.HexColor("#1b2631")


def _score_color(score: float):
    if score >= 8:
        return VITAL_GREEN
    elif score >= 6:
        return VITAL_ORANGE
    return VITAL_RED


def _score_emoji_text(score: float) -> str:
    if score >= 8:
        return "EXCELLENT"
    elif score >= 6:
        return "BIEN"
    return "A AMELIORER"


def _build_styles():
    base = getSampleStyleSheet()

    styles = {
        "title": ParagraphStyle(
            "ReportTitle",
            fontSize=22,
            textColor=WHITE,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle",
            fontSize=11,
            textColor=colors.HexColor("#d6eaf8"),
            alignment=TA_CENTER,
            fontName="Helvetica",
            spaceAfter=0,
        ),
        "section": ParagraphStyle(
            "Section",
            fontSize=13,
            textColor=VITAL_BLUE,
            fontName="Helvetica-Bold",
            spaceBefore=14,
            spaceAfter=6,
            borderPad=4,
        ),
        "body": ParagraphStyle(
            "Body",
            fontSize=10,
            textColor=BLACK,
            fontName="Helvetica",
            spaceAfter=4,
            leading=14,
        ),
        "body_bold": ParagraphStyle(
            "BodyBold",
            fontSize=10,
            textColor=BLACK,
            fontName="Helvetica-Bold",
            spaceAfter=4,
        ),
        "small": ParagraphStyle(
            "Small",
            fontSize=9,
            textColor=colors.HexColor("#7f8c8d"),
            fontName="Helvetica",
            spaceAfter=2,
        ),
        "score_big": ParagraphStyle(
            "ScoreBig",
            fontSize=36,
            textColor=VITAL_BLUE,
            fontName="Helvetica-Bold",
            alignment=TA_CENTER,
        ),
        "label_center": ParagraphStyle(
            "LabelCenter",
            fontSize=10,
            textColor=BLACK,
            fontName="Helvetica",
            alignment=TA_CENTER,
        ),
        "feedback": ParagraphStyle(
            "Feedback",
            fontSize=10,
            textColor=BLACK,
            fontName="Helvetica",
            spaceAfter=4,
            leading=15,
            leftIndent=8,
            rightIndent=8,
        ),
        "chat_user": ParagraphStyle(
            "ChatUser",
            fontSize=9,
            textColor=colors.HexColor("#1a5276"),
            fontName="Helvetica-Bold",
            spaceAfter=1,
        ),
        "chat_user_text": ParagraphStyle(
            "ChatUserText",
            fontSize=9,
            textColor=BLACK,
            fontName="Helvetica",
            spaceAfter=5,
            leftIndent=10,
            leading=13,
        ),
        "chat_doc": ParagraphStyle(
            "ChatDoc",
            fontSize=9,
            textColor=colors.HexColor("#6c3483"),
            fontName="Helvetica-Bold",
            spaceAfter=1,
        ),
        "chat_doc_text": ParagraphStyle(
            "ChatDocText",
            fontSize=9,
            textColor=colors.HexColor("#4a235a"),
            fontName="Helvetica",
            spaceAfter=5,
            leftIndent=10,
            leading=13,
        ),
    }
    return styles


# ── Label humains pour les critères ─────────────────────────────────────────
SCORE_LABELS = {
    "preparation":         "Préparation (objectif & plan)",
    "ouverture_permission":"Ouverture / Permission",
    "gestion_temps":       "Gestion du temps",
    "sondage":             "Sondage (questions)",
    "ecoute_active":       "Ecoute active",
    "synthese":            "Synthèse (QARE)",
    "argumentation":       "Argumentation",
    "preuves":             "Preuves / crédibilité",
    "gestion_objections":  "Gestion des objections",
    "adaptation_profil":   "Adaptation au profil médecin",
    "closing_engagement":  "Closing & engagement",
    "crm_tracabilite":     "CRM / traçabilité",
    "conformite_prudence": "Conformité & prudence",
    "resilience_terrain":  "Résilience terrain",
}


def generate_session_report(
    score_data: dict,
    messages: list,
    config: dict,
    coach_feedback: str = "",
    visit_number: int = 1,
) -> bytes:
    """
    Génère un rapport PDF complet de la session de simulation.

    Args:
        score_data:     Dictionnaire retourné par scorer.score_visit()
        messages:       Liste des messages [{"role": ..., "content": ...}]
        config:         Configuration de la session (médecin, produit, difficulté…)
        coach_feedback: Texte du feedback coach (optionnel)
        visit_number:   Numéro de la simulation pour le titre

    Returns:
        bytes: Contenu du fichier PDF prêt à être téléchargé
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2*cm,
        rightMargin=2*cm,
        topMargin=3*cm,
        bottomMargin=2*cm,
        title=f"Rapport AVA — Session #{visit_number}",
        author="AVA — VITAL SA",
    )

    styles = _build_styles()
    story = []

    # ────────────────────────────────────────────────────────────────────────
    # 1. BANDEAU HEADER
    # ────────────────────────────────────────────────────────────────────────
    now = datetime.now().strftime("%d/%m/%Y à %H:%M")
    header_data = [[
        Paragraph(f"AVA — Rapport de Simulation #{visit_number}", styles["title"]),
    ]]
    header_sub = [[
        Paragraph(f"VITAL SA · Formation Visiteurs Médicaux · Généré le {now}", styles["subtitle"]),
    ]]

    header_table = Table(header_data, colWidths=[17*cm])
    header_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), VITAL_BLUE),
        ("ROUNDEDCORNERS", [6, 6, 6, 6]),
        ("TOPPADDING", (0,0), (-1,-1), 14),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
        ("LEFTPADDING", (0,0), (-1,-1), 12),
    ]))
    story.append(header_table)

    sub_table = Table(header_sub, colWidths=[17*cm])
    sub_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), VITAL_BLUE_LIGHT),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 10),
        ("LEFTPADDING", (0,0), (-1,-1), 12),
    ]))
    story.append(sub_table)
    story.append(Spacer(1, 14))

    # ────────────────────────────────────────────────────────────────────────
    # 2. FICHE SESSION
    # ────────────────────────────────────────────────────────────────────────
    story.append(Paragraph("📋 Fiche de session", styles["section"]))
    story.append(HRFlowable(width="100%", thickness=1, color=VITAL_GREY_LINE))
    story.append(Spacer(1, 6))

    session_rows = [
        ["Médecin simulé", config.get("doctor_name", "—"), "Spécialité", config.get("doctor_specialty", "—")],
        ["Style relationnel", config.get("doctor_style", "—"), "Difficulté", config.get("difficulty", "—")],
        ["Produit présenté", config.get("product_focus", "—"), "Format visite", config.get("visit_format", "—")],
        ["Nombre d'échanges", str(len(messages)), "Niveau détecté", score_data.get("niveau_detecte", "—")],
    ]

    session_table = Table(session_rows, colWidths=[4*cm, 5.5*cm, 4*cm, 3.5*cm])
    session_table.setStyle(TableStyle([
        ("FONTNAME",    (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTNAME",    (2,0), (2,-1), "Helvetica-Bold"),
        ("FONTNAME",    (1,0), (1,-1), "Helvetica"),
        ("FONTNAME",    (3,0), (3,-1), "Helvetica"),
        ("FONTSIZE",    (0,0), (-1,-1), 9),
        ("TEXTCOLOR",   (0,0), (0,-1), VITAL_BLUE),
        ("TEXTCOLOR",   (2,0), (2,-1), VITAL_BLUE),
        ("BACKGROUND",  (0,0), (-1,-1), VITAL_GREY_BG),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [WHITE, VITAL_GREY_BG]),
        ("GRID",        (0,0), (-1,-1), 0.5, VITAL_GREY_LINE),
        ("TOPPADDING",  (0,0), (-1,-1), 5),
        ("BOTTOMPADDING",(0,0), (-1,-1), 5),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
    ]))
    story.append(session_table)
    story.append(Spacer(1, 14))

    # ────────────────────────────────────────────────────────────────────────
    # 3. SCORE GLOBAL
    # ────────────────────────────────────────────────────────────────────────
    story.append(Paragraph("🏆 Score global", styles["section"]))
    story.append(HRFlowable(width="100%", thickness=1, color=VITAL_GREY_LINE))
    story.append(Spacer(1, 6))

    global_score = score_data.get("score_global", 0)
    score_col = _score_color(global_score)
    engagement = "✅ Oui" if score_data.get("engagement_obtenu") else "❌ Non"

    score_display = [[
        Paragraph(f"{global_score}/10", ParagraphStyle(
            "BigScore", fontSize=38, textColor=score_col,
            fontName="Helvetica-Bold", alignment=TA_CENTER
        )),
        Paragraph(f"<b>Niveau</b><br/>{score_data.get('niveau_detecte','—')}<br/><br/><b>Engagement obtenu</b><br/>{engagement}", styles["label_center"]),
        Paragraph(f"<b>Appréciation</b><br/>{_score_emoji_text(global_score)}", ParagraphStyle(
            "Appreciation", fontSize=11,
            textColor=score_col, fontName="Helvetica-Bold",
            alignment=TA_CENTER
        )),
    ]]
    score_table = Table(score_display, colWidths=[5.5*cm, 5.5*cm, 6*cm])
    score_table.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), VITAL_GREY_BG),
        ("BOX",           (0,0), (-1,-1), 1, VITAL_GREY_LINE),
        ("INNERGRID",     (0,0), (-1,-1), 0.5, VITAL_GREY_LINE),
        ("TOPPADDING",    (0,0), (-1,-1), 14),
        ("BOTTOMPADDING", (0,0), (-1,-1), 14),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.append(score_table)
    story.append(Spacer(1, 14))

    # Commentaire global
    if score_data.get("commentaire_global"):
        comment_data = [[Paragraph(f"💬 {score_data['commentaire_global']}", styles["feedback"])]]
        comment_table = Table(comment_data, colWidths=[17*cm])
        comment_table.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,-1), colors.HexColor("#eaf4fc")),
            ("BOX",           (0,0), (-1,-1), 1, VITAL_BLUE_LIGHT),
            ("TOPPADDING",    (0,0), (-1,-1), 10),
            ("BOTTOMPADDING", (0,0), (-1,-1), 10),
            ("LEFTPADDING",   (0,0), (-1,-1), 12),
            ("RIGHTPADDING",  (0,0), (-1,-1), 12),
        ]))
        story.append(comment_table)
        story.append(Spacer(1, 14))

    # ────────────────────────────────────────────────────────────────────────
    # 4. SCORES DÉTAILLÉS (14 critères)
    # ────────────────────────────────────────────────────────────────────────
    story.append(Paragraph("📊 Scores détaillés — 14 critères", styles["section"]))
    story.append(HRFlowable(width="100%", thickness=1, color=VITAL_GREY_LINE))
    story.append(Spacer(1, 6))

    detailed_scores = score_data.get("scores", {})

    # Header
    criteria_rows = [
        [
            Paragraph("<b>Critère</b>", styles["body_bold"]),
            Paragraph("<b>Score</b>", ParagraphStyle("H", fontSize=10, fontName="Helvetica-Bold", alignment=TA_CENTER)),
            Paragraph("<b>Barre</b>", ParagraphStyle("H", fontSize=10, fontName="Helvetica-Bold", alignment=TA_CENTER)),
        ]
    ]

    for key, label in SCORE_LABELS.items():
        val = detailed_scores.get(key, 0)
        col = _score_color(val)
        # Barre visuelle simple via texte répété
        filled = int(val)
        bar = "█" * filled + "░" * (10 - filled)

        criteria_rows.append([
            Paragraph(label, styles["body"]),
            Paragraph(f"<b>{val}/10</b>", ParagraphStyle(
                "ScoreCell", fontSize=10, fontName="Helvetica-Bold",
                textColor=col, alignment=TA_CENTER
            )),
            Paragraph(f'<font color="#{"%02x%02x%02x" % (int(col.red*255), int(col.green*255), int(col.blue*255))}">{bar}</font>',
                      ParagraphStyle("Bar", fontSize=9, fontName="Courier", alignment=TA_CENTER)),
        ])

    criteria_table = Table(criteria_rows, colWidths=[8*cm, 2.5*cm, 6.5*cm])
    criteria_table.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0), VITAL_BLUE),
        ("TEXTCOLOR",     (0,0), (-1,0), WHITE),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [WHITE, VITAL_GREY_BG]),
        ("GRID",          (0,0), (-1,-1), 0.4, VITAL_GREY_LINE),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 8),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.append(criteria_table)
    story.append(Spacer(1, 14))

    # ────────────────────────────────────────────────────────────────────────
    # 5. POINTS FORTS & POINTS À AMÉLIORER
    # ────────────────────────────────────────────────────────────────────────
    points_forts = score_data.get("points_forts", [])
    points_ameliorer = score_data.get("points_ameliorer", [])

    if points_forts or points_ameliorer:
        story.append(Paragraph("✅ Points forts & axes d'amélioration", styles["section"]))
        story.append(HRFlowable(width="100%", thickness=1, color=VITAL_GREY_LINE))
        story.append(Spacer(1, 6))

    if points_forts:
        for pt in points_forts:
            pt_data = [[Paragraph(f"✅ {pt}", styles["feedback"])]]
            pt_table = Table(pt_data, colWidths=[17*cm])
            pt_table.setStyle(TableStyle([
                ("BACKGROUND",    (0,0), (-1,-1), colors.HexColor("#eafaf1")),
                ("BOX",           (0,0), (-1,-1), 1, VITAL_GREEN),
                ("LEFTBORDER",    (0,0), (0,-1), 4, VITAL_GREEN),
                ("TOPPADDING",    (0,0), (-1,-1), 7),
                ("BOTTOMPADDING", (0,0), (-1,-1), 7),
                ("LEFTPADDING",   (0,0), (-1,-1), 12),
            ]))
            story.append(pt_table)
            story.append(Spacer(1, 4))

    if points_ameliorer:
        story.append(Spacer(1, 6))
        for pt in points_ameliorer:
            critere    = pt.get("critere", "")
            observation= pt.get("observation", "")
            action     = pt.get("action", "")

            block_content = (
                f"<b>📌 {critere}</b><br/>"
                f"{observation}<br/>"
                f'<font color="#1a5276">💡 Action : {action}</font>'
            )
            pt_data = [[Paragraph(block_content, styles["feedback"])]]
            pt_table = Table(pt_data, colWidths=[17*cm])
            pt_table.setStyle(TableStyle([
                ("BACKGROUND",    (0,0), (-1,-1), colors.HexColor("#fef9e7")),
                ("BOX",           (0,0), (-1,-1), 1, VITAL_ORANGE),
                ("TOPPADDING",    (0,0), (-1,-1), 7),
                ("BOTTOMPADDING", (0,0), (-1,-1), 7),
                ("LEFTPADDING",   (0,0), (-1,-1), 12),
                ("RIGHTPADDING",  (0,0), (-1,-1), 12),
            ]))
            story.append(pt_table)
            story.append(Spacer(1, 4))

    # Mots tueurs
    mots_tueurs = score_data.get("mots_tueurs_detectes", [])
    if mots_tueurs:
        story.append(Spacer(1, 6))
        mt_text = ", ".join(mots_tueurs)
        mt_data = [[Paragraph(f"<b>⚠️ Mots/formulations à éviter détectés :</b> {mt_text}", styles["feedback"])]]
        mt_table = Table(mt_data, colWidths=[17*cm])
        mt_table.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,-1), colors.HexColor("#fdedec")),
            ("BOX",           (0,0), (-1,-1), 1, VITAL_RED),
            ("TOPPADDING",    (0,0), (-1,-1), 8),
            ("BOTTOMPADDING", (0,0), (-1,-1), 8),
            ("LEFTPADDING",   (0,0), (-1,-1), 12),
        ]))
        story.append(mt_table)

    story.append(Spacer(1, 14))

    # ────────────────────────────────────────────────────────────────────────
    # 6. FEEDBACK COACH
    # ────────────────────────────────────────────────────────────────────────
    if coach_feedback:
        story.append(Paragraph("🎓 Feedback Coach AVA", styles["section"]))
        story.append(HRFlowable(width="100%", thickness=1, color=VITAL_GREY_LINE))
        story.append(Spacer(1, 6))

        # Nettoyage basique des emojis/markdown pour ReportLab
        clean_feedback = (coach_feedback
            .replace("**", "")
            .replace("##", "")
            .replace("🟢", "[+]")
            .replace("🔴", "[-]")
            .replace("🎯", "[->]")
        )

        coach_data = [[Paragraph(clean_feedback, styles["feedback"])]]
        coach_table = Table(coach_data, colWidths=[17*cm])
        coach_table.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,-1), colors.HexColor("#f4ecf7")),
            ("BOX",           (0,0), (-1,-1), 1, colors.HexColor("#8e44ad")),
            ("LEFTBORDER",    (0,0), (0,-1), 4, colors.HexColor("#8e44ad")),
            ("TOPPADDING",    (0,0), (-1,-1), 10),
            ("BOTTOMPADDING", (0,0), (-1,-1), 10),
            ("LEFTPADDING",   (0,0), (-1,-1), 14),
            ("RIGHTPADDING",  (0,0), (-1,-1), 14),
        ]))
        story.append(coach_table)
        story.append(Spacer(1, 14))

    # ────────────────────────────────────────────────────────────────────────
    # 7. TRANSCRIPTION DE LA CONVERSATION
    # ────────────────────────────────────────────────────────────────────────
    if messages:
        story.append(Paragraph("💬 Transcription de la simulation", styles["section"]))
        story.append(HRFlowable(width="100%", thickness=1, color=VITAL_GREY_LINE))
        story.append(Spacer(1, 6))

        doctor_name = config.get("doctor_name", "Médecin")

        for i, msg in enumerate(messages, 1):
            role = msg.get("role", "")
            content = msg.get("content", "")

            if role == "user":
                label = Paragraph(f"[{i}] VM (Visiteur Médical)", styles["chat_user"])
                text  = Paragraph(content, styles["chat_user_text"])
                bg_color = colors.HexColor("#ebf5fb")
                border_color = VITAL_BLUE_LIGHT
            else:
                label = Paragraph(f"[{i}] Dr. {doctor_name}", styles["chat_doc"])
                text  = Paragraph(content, styles["chat_doc_text"])
                bg_color = colors.HexColor("#f5eef8")
                border_color = colors.HexColor("#8e44ad")

            msg_data = [[label], [text]]
            msg_table = Table(msg_data, colWidths=[16.5*cm])
            msg_table.setStyle(TableStyle([
                ("BACKGROUND",    (0,0), (-1,-1), bg_color),
                ("BOX",           (0,0), (-1,-1), 0.8, border_color),
                ("LEFTPADDING",   (0,0), (-1,-1), 10),
                ("RIGHTPADDING",  (0,0), (-1,-1), 10),
                ("TOPPADDING",    (0,0), (0,0), 6),
                ("BOTTOMPADDING", (0,-1), (-1,-1), 6),
                ("TOPPADDING",    (0,1), (-1,-1), 2),
            ]))
            story.append(KeepTogether(msg_table))
            story.append(Spacer(1, 4))

    # ────────────────────────────────────────────────────────────────────────
    # 8. FOOTER
    # ────────────────────────────────────────────────────────────────────────
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1, color=VITAL_GREY_LINE))
    story.append(Spacer(1, 4))
    footer_data = [[
        Paragraph("AVA — Simulateur de Visite Médicale | VITAL SA", styles["small"]),
        Paragraph(f"Rapport généré le {now}", ParagraphStyle(
            "FooterRight", fontSize=9, textColor=colors.HexColor("#7f8c8d"),
            fontName="Helvetica", alignment=TA_RIGHT
        )),
    ]]
    footer_table = Table(footer_data, colWidths=[10*cm, 7*cm])
    footer_table.setStyle(TableStyle([
        ("TOPPADDING",    (0,0), (-1,-1), 0),
        ("BOTTOMPADDING", (0,0), (-1,-1), 0),
    ]))
    story.append(footer_table)

    # ── Build ────────────────────────────────────────────────────────────────
    doc.build(story)
    buffer.seek(0)
    return buffer.read()
