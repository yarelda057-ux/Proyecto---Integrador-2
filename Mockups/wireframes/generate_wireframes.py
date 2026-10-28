from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


OUT = Path(__file__).parent
W, H = 1600, 1050
BG = "#F4F6F3"
WHITE = "#FFFFFF"
INK = "#202720"
MUTED = "#788279"
LINE = "#E1E6E0"
DARK = "#151A16"
LIME = "#D9EF78"
GREEN = "#487353"
GREEN_BG = "#EDF5EE"
AMBER = "#95651F"
AMBER_BG = "#FFF5E5"
RED = "#A94C42"
RED_BG = "#FFF0ED"
BLUE = "#456B91"
BLUE_BG = "#EDF4FA"

FONT_DIR = Path(r"C:\Windows\Fonts")
REGULAR = FONT_DIR / "comic.ttf"
BOLD = FONT_DIR / "comicbd.ttf"


def font(size=16, bold=False):
    path = BOLD if bold else REGULAR
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default()


def rounded(draw, box, fill=WHITE, outline=LINE, radius=14, width=1):
    # Low-fidelity wireframes use simple rectangular blocks and controls.
    draw.rectangle(box, fill=fill, outline=outline, width=width)


def text(draw, xy, value, size=16, color=INK, bold=False, anchor=None):
    draw.text(xy, value, font=font(size, bold), fill=color, anchor=anchor)


def base(active, title, subtitle):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 250, H), fill=DARK)
    rounded(d, (24, 24, 64, 64), fill=LIME, outline=LIME, radius=11)
    text(d, (44, 44), "SF", 18, DARK, True, "mm")
    text(d, (78, 25), "SMART FIT", 15, WHITE, True)
    text(d, (78, 48), "Gestión de sede", 12, "#B9C0B9")
    text(d, (26, 103), "OPERACIÓN", 10, "#8E9890", True)
    nav = [
        ("Panel", "panel"), ("Socios", "socios"), ("Clientes en riesgo", "risk"),
        ("Acciones de retención", "actions"), ("Asistencias", "attendance"),
        ("Instructores", "instructors"), ("Clases y aforos", "classes"),
        ("Cronogramas", "schedule"), ("Reservas", "bookings"), ("Reportes", "reports"),
    ]
    y = 126
    for label, key in nav:
        if key == active:
            d.rounded_rectangle((14, y, 236, y + 42), radius=9, fill="#29351F")
            c = LIME
        else:
            c = "#C3CBC4"
        text(d, (31, y + 21), "●", 9, c, True, "mm")
        text(d, (51, y + 21), label, 13, c, key == active, "lm")
        y += 46
    d.line((18, 884, 232, 884), fill="#333A34", width=1)
    text(d, (27, 905), "VISTA GENERAL", 10, "#8E9890", True)
    rounded(d, (24, 935, 62, 973), fill="#E7E1D5", outline="#E7E1D5", radius=20)
    text(d, (43, 954), "AD", 11, "#665238", True, "mm")
    text(d, (74, 938), "Administrador", 12, WHITE, True)
    text(d, (74, 959), "Sede Mall del Sur", 11, "#AAB2AB")

    d.rectangle((250, 0, W, 70), fill=WHITE)
    d.line((250, 69, W, 69), fill=LINE, width=1)
    text(d, (285, 34), "Mall del Sur   /", 12, MUTED, anchor="lm")
    text(d, (385, 34), title, 12, INK, True, "lm")
    rounded(d, (1318, 17, 1452, 53), fill=WHITE, outline=LINE, radius=8)
    text(d, (1385, 35), "Sede Mall del Sur  v", 11, INK, anchor="mm")
    rounded(d, (1470, 17, 1508, 55), fill="#E7E1D5", outline="#E7E1D5", radius=20)
    text(d, (1489, 36), "AD", 11, "#665238", True, "mm")

    x = 290
    text(d, (x, 104), title, 28, INK, True)
    text(d, (x, 144), subtitle, 13, MUTED)
    return im, d, x


def button(d, box, label, primary=False):
    rounded(d, box, fill=WHITE, outline=INK, radius=0)
    text(d, ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), label, 11, INK, False, "mm")


def badge(d, x, y, label, kind="green", width=None):
    width = width or max(65, 16 + len(label) * 7)
    d.rectangle((x, y, x + width, y + 25), fill=WHITE, outline=INK, width=1)
    text(d, (x + width / 2, y + 12), label, 10, INK, False, "mm")


def panel_header(d, x, y, title, subtitle=None):
    text(d, (x, y), title, 15, INK, True)
    if subtitle:
        text(d, (x, y + 25), subtitle, 11, MUTED)


def draw_panel():
    im, d, x = base("panel", "Panel", "Vista general de la sede para el rol Administrador")
    button(d, (1375, 97, 1510, 135), "Actualizar vista")
    stats = [
        ("Socios activos evaluados", "1,248", "96% con datos recientes", BLUE),
        ("Riesgo alto", "12", "4 nuevas evaluaciones", RED),
        ("Riesgo medio", "37", "Requieren monitoreo", AMBER),
        ("Acciones registradas", "28", "Durante este mes", GREEN),
    ]
    start, gap, card_w = x, 16, 291
    for i, (label, value, note, color) in enumerate(stats):
        xx = start + i * (card_w + gap)
        rounded(d, (xx, 176, xx + card_w, 292), WHITE, LINE, 12)
        text(d, (xx + 18, 197), label, 11, MUTED)
        d.ellipse((xx + card_w - 48, 190, xx + card_w - 25, 213), fill="#F0F4EB")
        text(d, (xx + card_w - 36, 202), "●", 8, color, True, "mm")
        text(d, (xx + 18, 230), value, 28, INK, True)
        text(d, (xx + 18, 270), note, 10, color)

    left, top, lw, right, rw = x, 314, 785, 1093, 417
    rounded(d, (left, top, left + lw, 690), WHITE, LINE, 12)
    panel_header(d, left + 20, top + 20, "Socios priorizados", "Evaluaciones recientes con mayor probabilidad de abandono")
    button(d, (left + lw - 155, top + 16, left + lw - 20, top + 49), "Ver listado completo")
    headers = [("SOCIO", 0), ("PLAN", 250), ("RIESGO", 355), ("ÚLTIMA VISITA", 465), ("", 650)]
    hy = top + 82
    d.line((left + 20, hy + 22, left + lw - 20, hy + 22), fill=LINE, width=1)
    for label, dx in headers:
        text(d, (left + 22 + dx, hy), label, 9, MUTED, True)
    rows = [
        ("SOC-1042", "Plan Smart", "78%", "16 días", "red"),
        ("SOC-0871", "Plan Black", "71%", "14 días", "red"),
        ("SOC-1196", "Plan Black", "66%", "11 días", "red"),
    ]
    for i, (sid, plan, prob, last, sev) in enumerate(rows):
        ry = hy + 42 + i * 72
        text(d, (left + 22, ry), sid, 12, INK, True)
        text(d, (left + 22, ry + 20), "Socio · membresía activa", 9, MUTED)
        text(d, (left + 272, ry + 8), plan, 10, INK)
        badge(d, left + 377, ry + 1, "Alto", sev, 58)
        text(d, (left + 487, ry + 8), last, 10, INK)
        button(d, (left + 667, ry, left + 754, ry + 30), "Revisar")
        d.line((left + 20, ry + 53, left + lw - 20, ry + 53), fill="#EEF1ED", width=1)

    rounded(d, (right, top, right + rw, 690), WHITE, LINE, 12)
    panel_header(d, right + 20, top + 20, "Evaluaciones de riesgo", "Últimos siete días")
    badge(d, right + rw - 139, top + 17, "Actualizado 23:00", "blue", 119)
    chart_y0, chart_h = top + 300, 160
    values = [52, 76, 63, 101, 86, 128, 98]
    days = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    d.line((right + 30, chart_y0, right + rw - 25, chart_y0), fill=LINE, width=1)
    for i, (v, day) in enumerate(zip(values, days)):
        bx = right + 47 + i * 49
        d.rounded_rectangle((bx, chart_y0 - v, bx + 25, chart_y0 - 2), radius=5, fill="#C8DE88" if i != 6 else "#809A43")
        text(d, (bx + 12, chart_y0 + 17), day, 9, MUTED, anchor="mm")
    rounded(d, (right + 20, top + 335, right + rw - 20, top + 358), fill="#F3F6EC", outline="#F3F6EC", radius=8)
    text(d, (right + 31, top + 346), "Socios con riesgo alto pendientes de seguimiento", 9, "#566734", anchor="lm")

    rounded(d, (x, 711, 1510, 978), WHITE, LINE, 12)
    panel_header(d, x + 20, 731, "Seguimiento del mes", "Actividad del equipo de retención")
    metrics = [("Alertas atendidas", "28", GREEN), ("Seguimientos pendientes", "6", AMBER), ("Socios retenidos", "3", BLUE), ("Sin respuesta", "4", MUTED)]
    for i, (label, value, color) in enumerate(metrics):
        xx = x + 22 + i * 294
        rounded(d, (xx, 786, xx + 265, 940), "#FAFBF9", LINE, 10)
        text(d, (xx + 17, 810), label, 11, MUTED)
        text(d, (xx + 17, 850), value, 25, color, True)
        text(d, (xx + 17, 900), "Sede Mall del Sur · Octubre", 9, MUTED)
    return im


def draw_risk():
    im, d, x = base("risk", "Clientes en riesgo", "Socios priorizados para seguimiento preventivo")
    button(d, (1375, 97, 1510, 135), "Actualizar lista")
    rounded(d, (x, 176, 1510, 238), WHITE, LINE, 11)
    text(d, (x + 18, 194), "Buscar socio", 9, MUTED, True)
    rounded(d, (x + 18, 207, x + 440, 226), "#FFFFFF", LINE, 5)
    text(d, (x + 30, 217), "Nombre o código de socio", 9, "#A0A8A1", anchor="lm")
    text(d, (x + 470, 194), "Nivel de riesgo", 9, MUTED, True)
    rounded(d, (x + 470, 207, x + 680, 226), WHITE, LINE, 5)
    text(d, (x + 483, 217), "Todos los niveles  v", 9, INK, anchor="lm")
    text(d, (x + 710, 194), "Plan", 9, MUTED, True)
    rounded(d, (x + 710, 207, x + 900, 226), WHITE, LINE, 5)
    text(d, (x + 723, 217), "Todos los planes  v", 9, INK, anchor="lm")
    rounded(d, (x, 258, 1510, 969), WHITE, LINE, 12)
    panel_header(d, x + 20, 278, "Listado de socios", "Evaluación más reciente · datos de demostración")
    badge(d, 1387, 276, "49 socios priorizados", "blue", 103)
    top = 326
    columns = [("SOCIO", x + 22), ("PLAN · ANTIGÜEDAD", x + 178), ("NIVEL", x + 337), ("PROBABILIDAD", x + 437), ("FACTORES PRINCIPALES", x + 560), ("ÚLTIMA VISITA", x + 990), ("", x + 1100)]
    for label, xx in columns:
        text(d, (xx, top), label, 9, MUTED, True)
    d.line((x + 20, top + 25, 1490, top + 25), fill=LINE, width=1)
    rows = [
        ("SOC-1042", "Smart · 8 meses", "Alto", "78%", "Menos visitas en las últimas 2 semanas", "16 días", "red"),
        ("SOC-0871", "Black · 14 meses", "Alto", "71%", "Caída de asistencia · sin reservas", "14 días", "red"),
        ("SOC-1196", "Black · 5 meses", "Alto", "66%", "Dos pagos rechazados en 90 días", "11 días", "red"),
        ("SOC-0934", "Smart · 11 meses", "Medio", "48%", "Frecuencia semanal en descenso", "6 días", "amber"),
        ("SOC-1280", "Smart · 3 meses", "Medio", "41%", "Menor uso de clases grupales", "5 días", "amber"),
        ("SOC-0751", "Black · 22 meses", "Medio", "34%", "Asistencia irregular este mes", "4 días", "amber"),
        ("SOC-1118", "Smart · 7 meses", "Bajo", "18%", "Sin señales relevantes", "Hoy", "green"),
        ("SOC-0612", "Black · 16 meses", "Bajo", "12%", "Asistencia estable", "Hoy", "green"),
    ]
    for i, row in enumerate(rows):
        sid, plan, level, prob, factor, last, sev = row
        yy = top + 48 + i * 70
        text(d, (x + 22, yy + 4), sid, 11, INK, True)
        text(d, (x + 22, yy + 23), "Membresía vigente", 9, MUTED)
        text(d, (x + 178, yy + 13), plan, 9, INK)
        badge(d, x + 337, yy + 4, level, sev, 58)
        text(d, (x + 445, yy + 13), prob, 12, RED if sev == "red" else AMBER if sev == "amber" else GREEN, True)
        text(d, (x + 560, yy + 13), factor, 9, INK)
        text(d, (x + 990, yy + 13), last, 9, INK)
        button(d, (x + 1100, yy + 3, x + 1182, yy + 33), "Ver ficha")
        d.line((x + 20, yy + 53, 1490, yy + 53), fill="#EEF1ED", width=1)
    text(d, (x + 22, 930), "Los niveles ayudan al personal a priorizar el seguimiento; no modifican automáticamente la membresía.", 10, MUTED)
    return im


def draw_actions():
    im, d, x = base("actions", "Acciones de retención", "Registro y seguimiento de contactos realizados por el equipo")
    button(d, (1369, 97, 1510, 135), "Exportar listado")
    left, top, lw = x, 176, 760
    rounded(d, (left, top, left + lw, top + 430), WHITE, LINE, 12)
    panel_header(d, left + 22, top + 21, "Registrar acción", "Asocia la intervención con una evaluación de riesgo")
    labels = [("Socio", "SOC-1042  ·  Riesgo alto"), ("Tipo de acción", "Llamada  v"), ("Resultado", "Contactado · requiere seguimiento  v")]
    field_y = top + 72
    for i, (label, value) in enumerate(labels):
        yy = field_y + i * 63
        text(d, (left + 22, yy), label, 10, MUTED, True)
        rounded(d, (left + 22, yy + 18, left + lw - 22, yy + 47), WHITE, LINE, 7)
        text(d, (left + 36, yy + 33), value, 11, INK, anchor="lm")
    text(d, (left + 22, top + 270), "Nota de seguimiento", 10, MUTED, True)
    rounded(d, (left + 22, top + 288, left + lw - 22, top + 335), WHITE, LINE, 7)
    text(d, (left + 36, top + 306), "Resumen de la conversación o compromiso acordado…", 10, "#A0A8A1")
    rounded(d, (left + 22, top + 344, left + lw - 22, top + 369), fill="#F4F6F0", outline="#F4F6F0", radius=7)
    text(d, (left + 35, top + 356), "La acción se guarda con fecha, responsable y evaluación asociada.", 9, "#68744B", anchor="lm")
    button(d, (left + lw - 180, top + 380, left + lw - 22, top + 416), "Guardar acción", True)

    right = 1080
    rounded(d, (right, top, 1510, top + 430), WHITE, LINE, 12)
    panel_header(d, right + 20, top + 21, "Resumen del socio", "Evaluación vinculada")
    badge(d, right + 20, top + 75, "Riesgo alto", "red", 82)
    text(d, (right + 20, top + 122), "Probabilidad estimada", 10, MUTED)
    text(d, (right + 20, top + 145), "78%", 26, RED, True)
    d.line((right + 20, top + 184, 1490, top + 184), fill=LINE, width=1)
    text(d, (right + 20, top + 205), "Factores principales", 11, INK, True)
    factors = [("Asistencia últimas 2 semanas", "−67%"), ("Días desde la última visita", "16"), ("Pagos rechazados · 90 días", "1")]
    for i, (label, value) in enumerate(factors):
        yy = top + 236 + i * 45
        text(d, (right + 20, yy), label, 9, MUTED)
        text(d, (1486, yy), value, 10, INK, True, "ra")
        d.line((right + 20, yy + 23, 1490, yy + 23), fill="#EEF1ED", width=1)

    rounded(d, (x, 624, 1510, 1010), WHITE, LINE, 12)
    panel_header(d, x + 20, 644, "Historial de acciones", "Acciones registradas en la sede")
    badge(d, 1390, 642, "Octubre 2026", "blue", 100)
    headers = [("FECHA", x + 22), ("SOCIO", x + 190), ("NIVEL", x + 395), ("ACCIÓN", x + 510), ("RESPONSABLE", x + 770), ("RESULTADO", x + 1010)]
    for label, xx in headers:
        text(d, (xx, 693), label, 9, MUTED, True)
    d.line((x + 20, 717, 1490, 717), fill=LINE, width=1)
    history = [
        ("06 oct.", "SOC-1042", "Alto", "Llamada", "Retención", "Requiere seguimiento", "red"),
        ("05 oct.", "SOC-0871", "Alto", "Mensaje", "Retención", "Sin respuesta", "red"),
        ("03 oct.", "SOC-0934", "Medio", "Llamada", "Recepción", "Acepta beneficio", "amber"),
    ]
    for i, row in enumerate(history):
        date, sid, level, action, owner, result, sev = row
        yy = 742 + i * 68
        text(d, (x + 22, yy + 8), date, 10, INK)
        text(d, (x + 190, yy + 8), sid, 10, INK, True)
        badge(d, x + 395, yy, level, sev, 58)
        text(d, (x + 510, yy + 8), action, 10, INK)
        text(d, (x + 770, yy + 8), owner, 10, INK)
        text(d, (x + 1010, yy + 8), result, 10, MUTED)
        d.line((x + 20, yy + 46, 1490, yy + 46), fill="#EEF1ED", width=1)
    text(d, (x + 22, 976), "El historial permite revisar la atención brindada y programar próximos seguimientos.", 10, MUTED)
    return im


def main():
    images = {
        "panel.png": draw_panel(),
        "clientes-en-riesgo.png": draw_risk(),
        "acciones-de-retencion.png": draw_actions(),
    }
    for name, image in images.items():
        image.convert("L").convert("RGB").save(OUT / name, format="PNG", optimize=True)


if __name__ == "__main__":
    main()
