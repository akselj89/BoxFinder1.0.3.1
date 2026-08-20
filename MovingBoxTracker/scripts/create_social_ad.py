from pathlib import Path
import math
import numpy as np
import imageio.v2 as imageio
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "marketing"
OUT_DIR.mkdir(exist_ok=True)
OUT = OUT_DIR / "boxfinder-fast-social-ad.mp4"
LOGO_PATH = ROOT / "assets" / "boxfinder-mark-transparent.png"
APP_ICON_PATH = ROOT / "assets" / "boxfinder-icon-1024.png"

W, H = 1080, 1920
FPS = 30
DURATION = 15
TOTAL = FPS * DURATION

BG_TOP = np.array([9, 8, 22], dtype=np.float32)
BG_BOTTOM = np.array([22, 18, 48], dtype=np.float32)
ACCENT = (79, 110, 247)
PURPLE = (167, 139, 250)
GOLD = (247, 194, 79)
TEXT = (248, 248, 255)
MUTED = (194, 194, 220)


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()

FONT_HUGE = font(112, True)
FONT_BIG = font(86, True)
FONT_MED = font(56, True)
FONT_SMALL = font(36, False)
FONT_SMALL_B = font(38, True)
FONT_TINY = font(28, False)

logo = Image.open(LOGO_PATH).convert("RGBA")
app_icon = Image.open(APP_ICON_PATH).convert("RGBA")


def ease(x):
    x = max(0, min(1, x))
    return 1 - (1 - x) ** 3


def smooth(x):
    x = max(0, min(1, x))
    return x * x * (3 - 2 * x)


def base_bg(t):
    y = np.linspace(0, 1, H)[:, None]
    grad = BG_TOP * (1 - y) + BG_BOTTOM * y
    arr = np.repeat(grad[:, None, :], W, axis=1)
    cx = 0.5 + 0.13 * math.sin(t * 0.45)
    cy = 0.25 + 0.08 * math.cos(t * 0.33)
    xx, yy = np.meshgrid(np.linspace(0, 1, W), np.linspace(0, 1, H))
    glow = np.exp(-(((xx - cx) ** 2) / 0.08 + ((yy - cy) ** 2) / 0.035))
    arr += glow[..., None] * np.array([58, 72, 180]) * 0.75
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB").convert("RGBA")


def text_size(draw, text, fnt):
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def draw_center(draw, y, text, fnt, fill=TEXT, spacing=0, max_width=None):
    lines = text.split("\n")
    line_heights = []
    widths = []
    for line in lines:
        w, h = text_size(draw, line, fnt)
        widths.append(w)
        line_heights.append(h)
    total_h = sum(line_heights) + spacing * (len(lines) - 1)
    cy = y - total_h / 2
    for line, w, h in zip(lines, widths, line_heights):
        draw.text(((W - w) / 2, cy), line, font=fnt, fill=fill)
        cy += h + spacing


def rounded_rect_layer(size, radius, fill, outline=None, width=1):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=fill, outline=outline, width=width)
    return layer


def paste_center(img, overlay, center, scale=1.0, opacity=1.0):
    ov = overlay
    if scale != 1.0:
        ov = overlay.resize((max(1, int(overlay.width * scale)), max(1, int(overlay.height * scale))), Image.Resampling.LANCZOS)
    if opacity < 1.0:
        alpha = ov.getchannel("A").point(lambda p: int(p * opacity))
        ov = ov.copy()
        ov.putalpha(alpha)
    img.alpha_composite(ov, (int(center[0] - ov.width / 2), int(center[1] - ov.height / 2)))


def draw_box(img, x, y, s, angle=0, fill=(151, 103, 61, 255)):
    box = Image.new("RGBA", (int(s * 1.3), int(s * 1.15)), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    w, h = box.size
    d.rounded_rectangle((w * .16, h * .23, w * .86, h * .88), radius=int(s * .08), fill=fill, outline=(240, 190, 110, 140), width=max(2, int(s * .018)))
    d.polygon([(w*.16,h*.23),(w*.34,h*.08),(w*.62,h*.08),(w*.86,h*.23)], fill=(186, 128, 72, 255))
    d.line((w*.50,h*.08,w*.50,h*.88), fill=(112, 72, 42, 120), width=max(2, int(s*.025)))
    d.line((w*.25,h*.48,w*.75,h*.48), fill=(90, 58, 38, 100), width=max(2, int(s*.018)))
    if angle:
        box = box.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    img.alpha_composite(box, (int(x), int(y)))


def phone_mock(progress):
    phone = Image.new("RGBA", (640, 1040), (0, 0, 0, 0))
    shadow = rounded_rect_layer((640, 1040), 82, (0, 0, 0, 170)).filter(ImageFilter.GaussianBlur(22))
    phone.alpha_composite(shadow, (0, 0))
    body = rounded_rect_layer((590, 990), 74, (18, 18, 36, 255), (255, 255, 255, 46), 3)
    phone.alpha_composite(body, (25, 25))
    screen = rounded_rect_layer((530, 910), 46, (13, 13, 28, 255), (255, 255, 255, 28), 2)
    phone.alpha_composite(screen, (55, 65))
    d = ImageDraw.Draw(phone)
    d.rounded_rectangle((240, 44, 400, 62), 9, fill=(5, 5, 12, 255))
    d.text((92, 112), "BoxFinder", font=font(39, True), fill=TEXT)
    d.rounded_rectangle((90, 180, 500, 255), 24, fill=(79, 110, 247, 55), outline=(122, 144, 255, 90), width=2)
    d.text((120, 198), "Apartment move", font=font(30, True), fill=TEXT)
    d.text((120, 232), "12 boxes • 86 items", font=font(21), fill=MUTED)
    rows = [
        ("Box 4", "Kitchen • coffee maker, mugs", GOLD),
        ("Box 7", "Bedroom • chargers, books", ACCENT),
        ("Box 12", "Storage • winter jackets", PURPLE),
    ]
    y = 300
    for i, (title, sub, color) in enumerate(rows):
        offset = int((1 - ease(progress - i * 0.08)) * 80) if progress < 1 else 0
        alpha = int(255 * smooth(min(1, max(0, progress * 1.5 - i * .2))))
        card = rounded_rect_layer((410, 112), 22, (255, 255, 255, 16), (255, 255, 255, 30), 2)
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle((22, 25, 74, 77), 14, fill=color + (60,))
        cd.text((96, 24), title, font=font(27, True), fill=TEXT + (alpha,))
        cd.text((96, 61), sub, font=font(19), fill=MUTED + (alpha,))
        phone.alpha_composite(card, (90 + offset, y))
        y += 136
    d.rounded_rectangle((92, 752, 498, 822), 28, fill=ACCENT + (255,))
    d.text((178, 769), "Find items fast", font=font(29, True), fill=TEXT)
    return phone


def draw_feature_pill(img, x, y, text, color, alpha=255):
    layer = rounded_rect_layer((760, 92), 34, (255, 255, 255, 18), (255, 255, 255, 42), 2)
    d = ImageDraw.Draw(layer)
    d.ellipse((30, 26, 70, 66), fill=color + (alpha,))
    d.text((94, 25), text, font=FONT_SMALL_B, fill=TEXT + (alpha,))
    if alpha < 255:
        a = layer.getchannel("A").point(lambda p: int(p * alpha / 255))
        layer.putalpha(a)
    img.alpha_composite(layer, (int(x), int(y)))


def frame(i):
    t = i / FPS
    img = base_bg(t)
    d = ImageDraw.Draw(img)

    for k in range(7):
        bx = 80 + k * 165 + 18 * math.sin(t * 1.5 + k)
        by = 1450 + 60 * math.sin(t * 1.1 + k * .8)
        draw_box(img, bx, by, 92 + (k % 3) * 12, angle=math.sin(t + k) * 7)

    if t < 2.3:
        p = ease(t / 0.65)
        draw_center(d, 430 - 80 * (1 - p), "Moving soon?", FONT_HUGE, TEXT)
        draw_center(d, 595, "Don’t lose track\nof every box.", FONT_MED, MUTED, spacing=16)
        draw_box(img, 410, 880, 260, angle=-8 + 5 * math.sin(t * 2))
    elif t < 4.7:
        p = ease((t - 2.3) / .55)
        draw_center(d, 360, "Stop opening\nbox after box.", FONT_BIG, TEXT, spacing=18)
        pill_alpha = int(255 * p)
        draw_feature_pill(img, 160, 780, "Search what’s inside", ACCENT, pill_alpha)
        draw_feature_pill(img, 160, 900, "Add photos and notes", PURPLE, pill_alpha)
        draw_feature_pill(img, 160, 1020, "Share with family", GOLD, pill_alpha)
    elif t < 7.4:
        p = ease((t - 4.7) / .75)
        paste_center(img, logo, (W / 2, 470), scale=0.34 + 0.05 * math.sin(t * 3), opacity=p)
        draw_center(d, 830, "Meet\nBoxFinder", FONT_HUGE, TEXT, spacing=12)
        draw_center(d, 1060, "Your moving boxes,\norganized.", FONT_MED, MUTED, spacing=14)
    elif t < 11.3:
        p = ease((t - 7.4) / .75)
        ph = phone_mock(p)
        paste_center(img, ph, (W / 2, 870), scale=0.82, opacity=1)
        top = "Create. Photo. Search." if t < 9.4 else "Share projects\nwith one link."
        draw_center(d, 260, top, FONT_MED, TEXT, spacing=12)
    elif t < 13.2:
        p = ease((t - 11.3) / .55)
        draw_center(d, 390, "Find the thing\nyou packed first.", FONT_BIG, TEXT, spacing=16)
        y = 830
        for idx, txt in enumerate(["Coffee maker", "Passport", "Phone chargers"]):
            alpha = int(255 * smooth(max(0, min(1, p * 1.4 - idx * .22))))
            draw_feature_pill(img, 160, y + idx * 128, txt, [ACCENT, GOLD, PURPLE][idx], alpha)
    else:
        p = ease((t - 13.2) / .65)
        paste_center(img, app_icon, (W / 2, 450), scale=0.34, opacity=p)
        draw_center(d, 820, "BoxFinder", FONT_HUGE, TEXT)
        draw_center(d, 1015, "Organize your move.\nFind anything fast.", FONT_MED, MUTED, spacing=16)
        cta = rounded_rect_layer((720, 104), 42, ACCENT + (255,), None, 0)
        cd = ImageDraw.Draw(cta)
        cd.text((118, 28), "Download on the App Store", font=FONT_SMALL_B, fill=TEXT)
        paste_center(img, cta, (W / 2, 1280), scale=1, opacity=p)

    vignette = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vignette)
    vd.rectangle((0, 0, W, 170), fill=(0, 0, 0, 35))
    vd.rectangle((0, H - 220, W, H), fill=(0, 0, 0, 45))
    img.alpha_composite(vignette)
    return np.asarray(img.convert("RGB"))

writer = imageio.get_writer(
    OUT,
    fps=FPS,
    codec="libx264",
    quality=8,
    pixelformat="yuv420p",
    macro_block_size=1,
)
for i in range(TOTAL):
    writer.append_data(frame(i))
writer.close()
print(OUT)
