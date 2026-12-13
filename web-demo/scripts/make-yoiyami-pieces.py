# 山口さんの紙片の絵（12/7、2Dデザイナーのスレッド）を、ゲームの紙片の形にそろえる。
#   python -I -X utf8 scripts/make-yoiyami-pieces.py
# 元の絵は art/yoiyami-src/piece/ にそのまま置いてある（768×768、うす紫の紙に黒い絵）。
# 絵柄と紙の形は元のまま、紙の色と縁だけ、ほかの紙片と同じく紙片の種類（昼・夜・街灯・特別）の色にする。幅 160px。
import os
import numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'art', 'yoiyami-src', 'piece')
OUT = os.path.join(HERE, '..', 'public', 'yoiyami', 'img', 'piece')
COLOR = {  # 紙の色, 縁の色（今の紙片から取った色）
    'day': ((255, 195, 122), (205, 133, 63)),
    'night': ((157, 180, 255), (87, 105, 199)),
    'lamp': ((236, 230, 216), (168, 157, 137)),
    'special': ((255, 255, 255), (255, 148, 143)),
}
PIECES = [  # 元の絵, 書き出す名前, 種類
    ('yamaguchi-toshokan.png', 'p37.png', 'special'),     # 図書館
    ('yamaguchi-digital.png', 'p31.png', 'special'),      # デジタル
    ('yamaguchi-chakkari.png', 'p04.png', 'night'),       # ちゃっかり
    ('yamaguchi-kichoumen.png', 'p21.png', 'day'),        # 几帳面（風船を取る）
    ('yamaguchi-jiyuuhonpou.png', 'p22.png', 'lamp'),     # 自由奔放（風船を離す）
    ('yamaguchi-freeschool.png', 'p16.png', 'special'),   # フリースクール
    ('yamaguchi-seijitsu.png', 'p03.png', 'day'),         # 誠実
]
for src, out, kind in PIECES:
    im = Image.open(os.path.join(SRC, src)).convert('RGBA')
    a = np.asarray(im).astype(float)
    alpha = a[..., 3] / 255
    ink = 1 - np.clip((a[..., :3].mean(-1) - 20) / 120, 0, 1)  # 黒い絵の濃さ
    fill, edge = (np.array(c, float) for c in COLOR[kind])
    # 縁: 紙の形を 10px 太らせた所
    m = Image.fromarray((alpha > 0.5).astype(np.uint8) * 255)
    grown = np.asarray(m.filter(ImageFilter.MaxFilter(21))).astype(float) / 255
    grown = np.asarray(Image.fromarray((grown * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(float) / 255
    paper = fill * (1 - ink[..., None]) + np.array([2, 2, 3], float) * ink[..., None]
    rgb = edge * (1 - alpha[..., None]) + paper * alpha[..., None]
    outa = np.maximum(alpha, grown)
    res = Image.fromarray(np.dstack([rgb, outa * 255]).clip(0, 255).astype(np.uint8), 'RGBA')
    res = res.crop(res.getbbox())
    w, h = res.size
    res = res.resize((160, round(h * 160 / w)), Image.LANCZOS)
    res.save(os.path.join(OUT, out), optimize=True)
    print(out, res.size)
