# よいやみの絵の点の大きさと色をそろえる。
# 基準は尾上さんのよいやみ（32×32 点を 144px で出すので、1点 = 4.5px）。
# 背景・ベンチ・空き缶を、画面で 1点 4.5px になる大きさに打ち直し、同じ色の組（夜の色）に減らす。
# 元の絵は web-demo/art/yoiyami-src/ に残してあり、このスクリプトはそこから public/yoiyami/img/ を作り直す。
# 使い方（web-demo で）: python -I -X utf8 scripts/make-yoiyami-art.py
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'art' / 'yoiyami-src'
OUT = ROOT / 'public' / 'yoiyami' / 'img'

DOT = 4.5                      # 画面での1点の大きさ（よいやみと同じ）
H = 160                        # 背景・ベンチの高さ（点）。720 / 4.5
PANEL_W = 482                  # 背景1枚の幅（点）。元絵 1024×340 を高さ 720 にした幅 2168px ≒ 482 × 4.5
BENCH_W = 285                  # ベンチの絵の幅（点）。1280 / 4.5 ≒ 284.4
COLORS = 128                   # ベンチの絵の色の数
END_COLORS = 64                # エンディングの絵1枚の色の数
BG_COLORS = 64                 # 背景5枚で使う色の数（12/14 に 128 から減らした）
SKY_ROWS = 75                  # 空のまだらをまとめる範囲（上から何行）
MAPS_GROUND = {'park': 258}    # index.html の MAPS の ground（元絵の歩道の高さ、元絵 340 行のうち）

# 生成AIで作った続きの絵は、隣の尾上さんの絵（基準）に明るさと色味を合わせる。
# (基準の絵, 基準がどちら側にあるか)。空・建物・地面で色が違うので、横の帯ごとに、つなぎ目に近い所どうしで合わせる。
PANELS = {
    'residential-1': None, 'residential-2': ('residential-1', 'left'),
    'park-1': ('park-2', 'right'), 'park-2': None,
    'school-1': None,
}
# つなぎ目で歩道の高さを合わせるため、絵を上下にずらす量（点、下向きが正）。
# 公園1枚目（生成AI）は歩道が2〜3点低く太いので、3点上げる。住宅街はそろっている。
SHIFT = {'residential-2': 0, 'park-1': -3}


def to_lab(rgb):
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def from_lab(lab):
    fy = (lab[..., 0] + 16) / 116
    fx, fz = fy + lab[..., 1] / 500, fy - lab[..., 2] / 200
    f = np.stack([fx, fy, fz], -1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * np.array([0.95047, 1.0, 1.08883])
    m = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    c = xyz @ m.T
    c = np.where(c > 0.0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(c * 255, 0, 255)


def match(img, ref):
    """img の明るさと色味（Lab の平均とばらつき）を ref に寄せる。"""
    a, b = to_lab(np.asarray(img, float)), to_lab(np.asarray(ref, float))
    for ch in range(3):
        sa, sb = a[..., ch].std() or 1, b[..., ch].std()
        # 濃淡の差は広げない（広げると、生成AIの絵の薄い雲がくっきりした紫になる）
        a[..., ch] = (a[..., ch] - a[..., ch].mean()) * min(1.0, sb / sa) + b[..., ch].mean()
    return Image.fromarray(from_lab(a).round().astype(np.uint8))


def band_match(img, ref, side, band=12, edge=0.6):
    """横の帯ごとに、img のつなぎ目側の色の平均とばらつきを、ref のつなぎ目側に寄せる。帯の境目は行ごとになめらかにつなぐ。"""
    a, b = to_lab(np.asarray(img, float)), to_lab(np.asarray(ref, float))
    wa, wb = int(a.shape[1] * edge), int(b.shape[1] * edge)
    ea = a[:, :wa] if side == 'left' else a[:, -wa:]   # img の、基準に接する側
    eb = b[:, -wb:] if side == 'left' else b[:, :wb]   # ref の、img に接する側
    h = a.shape[0]
    centers, params = [], []
    for y0 in range(0, h, band):
        y1 = min(h, y0 + band)
        pa, pb = ea[y0:y1].reshape(-1, 3), eb[y0:y1].reshape(-1, 3)
        params.append((pa.mean(0), pa.std(0) + 1e-6, pb.mean(0), pb.std(0)))
        centers.append((y0 + y1 - 1) / 2)
    ys = np.arange(h)
    for ch in range(3):
        ma = np.interp(ys, centers, [p[0][ch] for p in params])
        sa = np.interp(ys, centers, [p[1][ch] for p in params])
        mb = np.interp(ys, centers, [p[2][ch] for p in params])
        sb = np.interp(ys, centers, [p[3][ch] for p in params])
        k = np.clip(sb / sa, 0.6, 1.0)[:, None]  # 濃淡の差は広げない
        a[..., ch] = (a[..., ch] - ma[:, None]) * k + mb[:, None]
    return Image.fromarray(from_lab(a).round().astype(np.uint8))


def seam_blend(left, right, edge=16, reach=140, smooth=9):
    """つなぎ目の左右で、行ごとの色の平均を中間の色に寄せる。つなぎ目に近いほど強く、reach 点離れると元のまま。
    絵の形は変えず、明るさと色味だけを動かすので、二重に見えたりはしない。"""
    a, b = to_lab(np.asarray(left, float)), to_lab(np.asarray(right, float))
    ma, mb = a[:, -edge:].mean(1), b[:, :edge].mean(1)
    k = np.ones(smooth) / smooth
    ma = np.stack([np.convolve(np.pad(ma[:, c], smooth // 2, mode='edge'), k, 'valid') for c in range(3)], 1)
    mb = np.stack([np.convolve(np.pad(mb[:, c], smooth // 2, mode='edge'), k, 'valid') for c in range(3)], 1)
    mid = (ma + mb) / 2
    wa = np.clip(1 - (a.shape[1] - 1 - np.arange(a.shape[1])) / reach, 0, 1) ** 1.5
    wb = np.clip(1 - np.arange(b.shape[1]) / reach, 0, 1) ** 1.5
    a += (mid - ma)[:, None, :] * wa[None, :, None]
    b += (mid - mb)[:, None, :] * wb[None, :, None]
    return Image.fromarray(from_lab(a).round().astype(np.uint8)), Image.fromarray(from_lab(b).round().astype(np.uint8))


def median_resize(im, w, h):
    """各点に入る元の画素の、真ん中の色を取る。平均（BOX）より輪郭と顔がにじまない。ベンチの女の子に使う。"""
    a = np.asarray(im).astype(int)
    out = np.zeros((h, w, 3), np.uint8)
    for y in range(h):
        y0, y1 = int(y * im.height / h), int((y + 1) * im.height / h)
        for x in range(w):
            x0, x1 = int(x * im.width / w), int((x + 1) * im.width / w)
            out[y, x] = np.median(a[y0:y1, x0:x1].reshape(-1, 3), 0)
    return Image.fromarray(out)


def despeckle(idx, it=2):
    """色番号の絵で、周り8点のうち同じ色が1点以下の点を、周りで4点以上ある色にする。"""
    for _ in range(it):
        h, w = idx.shape
        p = np.pad(idx, 1, mode='edge')
        nb = np.stack([p[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3) if (dy, dx) != (1, 1)], -1)
        same = (nb == idx[..., None]).sum(-1)
        out = idx.copy()
        for y, x in zip(*np.where(same <= 1)):
            u, c = np.unique(nb[y, x], return_counts=True)
            if c.max() >= 4: out[y, x] = u[c.argmax()]
        idx = out
    return idx


def mode_filter(idx, allow, r, it):
    """allow の色の点だけを、半径 r の中の allow の色で一番多い色にそろえる（まだらを大きな形にまとめる）。"""
    h, w = idx.shape
    for _ in range(it):
        p = np.pad(idx, r, mode='edge')
        win = np.stack([p[dy:dy + h, dx:dx + w] for dy in range(2 * r + 1) for dx in range(2 * r + 1)], -1)
        cols = np.where(allow)[0]
        cnt = np.stack([(win == c).sum(-1) for c in cols], -1)   # 色ごとの数（同数なら番号の小さい色）
        idx = np.where(allow[idx], cols[cnt.argmax(-1)], idx)
    return idx


def save_index(idx, pal, path):
    im = Image.fromarray(idx.astype(np.uint8), 'P')
    im.putpalette(pal.getpalette())
    im.save(path, optimize=True)


def stamp(rgb, x0, y0, rows, colors):
    """文字の絵（rows の各文字が colors の色、'.' は塗らない）を (x0, y0) から置く。"""
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != '.': rgb[y0 + y, x0 + x] = colors[ch]


def draw_school_signs(rgb):
    """学校の廊下の張り紙と扉の札を描き直す（12/14）。生成AIの絵では、読めない記号の集まりになっていた。
    張り紙は「廊下を走るな」（C17）なので、走る人に斜線。女子トイレの扉（C18）は札と、扉のスカートの人の印。"""
    paper, shade, ink, red, tape = (180, 186, 234), (134, 138, 204), (44, 40, 98), (178, 66, 112), (206, 192, 150)
    # 張り紙: 109〜133 列、56〜95 行（25×40 点）
    x0, y0, w, h = 109, 56, 25, 40
    rgb[y0:y0 + h, x0:x0 + w] = paper
    rgb[y0 + h - 1, x0:x0 + w] = shade
    rgb[y0:y0 + h, x0 + w - 1] = shade
    rgb[y0:y0 + 2, x0 + 1:x0 + 5] = tape
    rgb[y0:y0 + 2, x0 + w - 5:x0 + w - 1] = tape
    # 見出しと小さい字（字は読めない大きさなので、太い線と細い線で文の形だけ見せる）
    for x in range(x0 + 3, x0 + w - 3):
        if (x - x0 - 3) % 5 != 4: rgb[y0 + 4:y0 + 6, x] = ink
    for yy, (a, b) in ((y0 + 34, (3, 20)), (y0 + 36, (3, 15))):
        rgb[yy, x0 + a:x0 + b] = shade
    # 禁止の丸と斜線、中に走る人
    cx, cy, r = x0 + 12, y0 + 20, 10
    runner = [
        '.......##..',
        '.......##..',
        '...........',
        '....####...',
        '...#.###.#.',
        '..#..##.#..',
        '.....##....',
        '....###....',
        '...##.##...',
        '..##...#...',
        '.##....##..',
    ]
    stamp(rgb, cx - 5, cy - 5, runner, {'#': ink})
    for y in range(cy - r - 1, cy + r + 2):
        for x in range(cx - r - 1, cx + r + 2):
            d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            if r - 1.5 <= d <= r + 0.5 or (d < r - 1 and abs((x - cx) - (y - cy)) <= 0.8):
                rgb[y, x] = red
    # 扉の上の札: 381〜407 列、60〜65 行。左に小さいスカートの人、右に字の線
    rgb[60:66, 381:408] = paper
    rgb[65, 381:408] = shade
    stamp(rgb, 383, 61, ['.#.', '###', '###', '.#.'], {'#': red})
    for x in range(388, 405):
        if (x - 388) % 4 != 3: rgb[62:64, x] = ink
    # 扉の印: 388〜400 列、71〜85 行（13×15 点）
    rgb[71:86, 388:401] = paper
    rgb[85, 388:401] = shade
    woman = [
        '...###...',
        '...###...',
        '...###...',
        '.........',
        '..#####..',
        '.#######.',
        '.#######.',
        '#########',
        '#########',
        '...#.#...',
        '...#.#...',
        '...#.#...',
    ]
    stamp(rgb, 390, 73, woman, {'#': red})


def clean_school_windows(rgb):
    """学校の廊下の窓ガラスの中を描き直す（12/14）。生成AIの絵では、人の頭のような影やにじんだ模様が入っていた。
    暗いガラスに斜めの光の筋。調べると「外の街灯が、ガラスににじんで見える」（L10）ので、遠くの街灯を小さく置く。"""
    top = [(149, 40, 22, 17), (175, 40, 21, 17), (204, 40, 25, 17), (232, 40, 23, 17), (270, 40, 24, 17), (298, 40, 24, 17), (418, 40, 24, 17), (446, 40, 24, 17)]
    main = [(204, 62, 25, 32), (232, 62, 24, 32), (270, 62, 24, 32), (298, 62, 24, 32), (418, 62, 24, 26), (446, 62, 24, 26)]
    door = [(153, 68, 14, 18), (175, 68, 17, 18)]
    L = rgb.astype(int).sum(-1)
    allbox = top + main + door
    px = np.concatenate([rgb[y:y + h, x:x + w][L[y:y + h, x:x + w] < 170] for x, y, w, h in allbox])
    glass = np.median(px, 0).astype(int)
    hi = np.clip(glass + (26, 26, 40), 0, 255)
    for x, y, w, h in allbox:
        box = rgb[y:y + h, x:x + w]
        box[L[y:y + h, x:x + w] < 260] = glass
    for x, y, w, h in main + door:
        # 左下から右上への光の筋を2本（太い・細い）
        for i in range(h):
            for dx, width in ((w // 3, 2), (w // 3 + 5, 1)):
                c = x + dx + (h - 1 - i) // 2
                for k in range(width):
                    if x + 1 <= c + k < x + w - 1: rgb[y + i, c + k] = hi
    warm, halo = (236, 206, 150), (120, 104, 150)
    for x, y in ((210, 84), (247, 80), (283, 86), (424, 78), (459, 82)):
        rgb[y - 1:y + 2, x - 1:x + 2] = halo
        rgb[y, x] = warm


def draw_school_shoebox(rgb):
    """廊下の右端の下駄箱（L11）を描き直す（12/14）。生成AIの絵では、ガラスの棚のようなざらざらした模様だった。
    調べると「上の段に、上履きが片方だけ残っている」ので、上の段は片方だけ、下の段にはそろった上履きを少し置く。"""
    frame, body, inner, lip, shoe, shoe2 = (92, 150, 232), (62, 62, 186), (34, 32, 104), (78, 80, 196), (196, 200, 238), (150, 154, 220)
    x0, x1, y0, y1 = 437, 479, 88, 119
    rgb[y0:y1 + 1, x0:x1 + 1] = body
    rgb[y0:y0 + 2, x0:x1 + 1] = frame
    rgb[y0:y1 + 1, x0] = frame
    rgb[y0:y1 + 1, x1] = frame
    for r, cy in enumerate((91, 101, 111)):
        for c in range(4):
            cx = x0 + 2 + c * 10
            rgb[cy:cy + 8, cx:cx + 9] = inner
            rgb[cy + 7, cx:cx + 9] = lip
            if r == 0 and c == 2:                     # 上の段: 片方だけ
                rgb[cy + 5:cy + 7, cx + 3:cx + 6] = shoe
                rgb[cy + 6, cx + 3:cx + 6] = shoe2
            elif r > 0 and (r, c) in ((1, 0), (1, 3), (2, 1)):  # 下の段: そろった上履き
                for sx in (cx + 1, cx + 5):
                    rgb[cy + 5:cy + 7, sx:sx + 3] = shoe
                    rgb[cy + 6, sx:sx + 3] = shoe2


def draw_residential_board(rgb):
    """住宅街の掲示板（C07: フリースクールの広告）の2枚の紙を描き直す（12/14）。白い四角とにじみだけだった。
    左は町内のお知らせ（字の線と画びょう）、右はフリースクールのチラシ（色の帯と家の絵）。"""
    paper, shade, line, pin, band, ink = (176, 182, 232), (128, 132, 200), (104, 106, 176), (196, 82, 112), (212, 132, 120), (54, 50, 112)
    # 左: 164〜172 列、90〜101 行
    rgb[90:102, 164:173] = paper
    rgb[101, 164:173] = shade
    rgb[90:102, 172] = shade
    rgb[90, 168] = pin
    for y, (a, b) in ((93, (165, 171)), (95, (165, 170)), (97, (165, 171)), (99, (165, 168))):
        rgb[y, a:b] = line
    # 右: 177〜186 列、91〜105 行
    rgb[91:106, 177:187] = paper
    rgb[105, 177:187] = shade
    rgb[91:106, 186] = shade
    rgb[92:95, 178:186] = band
    house = ['...#...', '..###..', '.#####.', '.##.##.', '.##.##.']
    stamp(rgb, 178, 96, house, {'#': ink})
    rgb[102, 179:185] = line
    rgb[103, 179:184] = line


def draw_park_board(rgb):
    """公園の掲示板（L08:「ボール遊びは昼間だけ」）の2枚の紙に、字の線と、太陽・ボールの絵を入れる（12/14）。何も描いていない四角だった。"""
    paper, line, sun, ball = (176, 182, 232), (104, 106, 176), (214, 160, 96), (54, 50, 112)
    rgb[89:98, 51:58] = paper
    rgb[89:98, 62:68] = paper
    stamp(rgb, 52, 90, ['.#.#.', '..#..', '#####', '..#..', '.#.#.'], {'#': sun})
    rgb[96, 52:57] = line
    stamp(rgb, 63, 90, ['.##.', '#..#', '#..#', '.##.'], {'#': ball})
    rgb[95, 63:67] = line
    rgb[96, 63:66] = line


def draw_residential_cat(rgb):
    """塀の上の猫（C04）に、金色の目と、上の縁の月明かりを入れる（12/14）。色を減らすと、暗い影が後ろの植え込みに溶けて見えなかった。"""
    x0, y0, x1, y1 = 272, 62, 298, 84
    L = rgb[y0:y1, x0:x1].astype(int).sum(-1)
    cat = L < 140
    rim = (60, 58, 132)
    for y in range(1, y1 - y0):
        for x in range(x1 - x0):
            if cat[y, x] and not cat[y - 1, x]: rgb[y0 + y, x0 + x] = rim
    for x in (278, 281):
        rgb[69, x] = (232, 206, 112)
    # 歩行者信号（C03「車の来ない赤信号」）: 上の灯りの人の形がクリーム色で、赤信号に見えなかった。明るさの順に赤くする
    box = rgb[40:53, 176:184]
    Lb = box.astype(int).sum(-1)
    box[Lb > 560] = (238, 98, 106)
    box[(Lb > 420) & (Lb <= 560)] = (196, 70, 88)
    box[(Lb > 330) & (Lb <= 420)] = (128, 58, 96)


def shift(img, dy):
    if not dy: return img
    a = np.asarray(img)
    a = np.concatenate([np.repeat(a[:1], dy, 0), a[:-dy]]) if dy > 0 else np.concatenate([a[-dy:], np.repeat(a[-1:], -dy, 0)])
    return Image.fromarray(a)


def main():
    src = {k: Image.open(SRC / 'bg' / f'{k}.png').convert('RGB') for k in PANELS}
    small = {}
    for k in PANELS: small[k] = shift(src[k].resize((PANEL_W, H), Image.BOX), SHIFT.get(k, 0))
    for k, ref in PANELS.items():
        if ref: small[k] = band_match(match(small[k], small[ref[0]]), small[ref[0]], ref[1])
    # 並ぶ順（左から）: 住宅街 1→2、公園 1→2。つなぎ目の色の段差をなだらかにする
    for l, r in [('residential-1', 'residential-2'), ('park-1', 'park-2')]:
        small[l], small[r] = seam_blend(small[l], small[r])
    # 住宅街は空の絵（左は月と明るい雲、右は暗い夜空）が違い、色を寄せても境目が残る。
    # 住宅街1枚目の電柱（126〜135 列、0〜129 行）を写して、つなぎ目に立てて区切る。
    l, r = np.asarray(small['residential-1']).copy(), np.asarray(small['residential-2']).copy()
    pole = l[:130, 126:136].copy()
    l[:130, -5:], r[:130, :5] = pole[:, :5], pole[:, 5:]
    small['residential-1'], small['residential-2'] = Image.fromarray(l), Image.fromarray(r)
    # 電柱は空の青に近い色なので、空のまだらをまとめる処理から外す（細くなったり欠けたりしないように）
    keep = {k: np.zeros((H, PANEL_W), bool) for k in PANELS}
    keep['residential-1'][:130, 126:136] = keep['residential-1'][:130, -5:] = keep['residential-2'][:130, :5] = True
    # 公園も、1枚目（生成AI）の右端は建物の影と金網、2枚目の左端は木と門柱で、形が合わずに縦の線が見える（12/14）。
    # 同じ電柱を、公園の歩道の高さ（121 行）まで立てて区切る。
    l, r = np.asarray(small['park-1']).copy(), np.asarray(small['park-2']).copy()
    ground = round(MAPS_GROUND['park'] * H / 340)
    p = pole[130 - ground:]
    l[:ground, -5:], r[:ground, :5] = p[:, :5], p[:, 5:]
    small['park-1'], small['park-2'] = Image.fromarray(l), Image.fromarray(r)
    keep['park-1'][:ground, -5:] = keep['park-2'][:ground, :5] = True
    night = median_resize(Image.open(SRC / 'bench-night.jpg').convert('RGB'), BENCH_W, H)
    dawn = median_resize(Image.open(SRC / 'bench-dawn.jpg').convert('RGB'), BENCH_W, H)

    # 夜の色の組: 背景5枚をまとめて BG_COLORS 色に減らす。
    # 生成AIの絵を縮めると、似た色の点がまだらに散って、空や木がざらざらに見える。
    # 色を減らし、1点だけ浮いた点を周りの色にし、空の青どうしは近くで一番多い色にまとめる（12/14）。
    sheet = Image.new('RGB', (PANEL_W, H * 5))
    for i, im in enumerate(small.values()): sheet.paste(im, (0, i * H))
    pal = sheet.quantize(BG_COLORS, method=Image.Quantize.MEDIANCUT, kmeans=8, dither=Image.Dither.NONE)
    P = np.array(pal.getpalette()[:BG_COLORS * 3]).reshape(-1, 3)
    PL = to_lab(P.astype(float))
    sky = (PL[:, 2] < -38) & (PL[:, 0] > 14) & (PL[:, 0] < 50) & (np.hypot(PL[:, 1], PL[:, 2]) > 45)

    (OUT / 'bg').mkdir(parents=True, exist_ok=True)
    for k, im in small.items():
        raw = np.asarray(im.quantize(palette=pal, dither=Image.Dither.NONE)).astype(int)
        idx = despeckle(raw)
        idx[:SKY_ROWS] = mode_filter(idx[:SKY_ROWS], sky, 2, 2)
        idx = despeckle(idx, 1)
        idx[keep[k]] = raw[keep[k]]
        if k in ('school-1', 'residential-1', 'residential-2', 'park-2'):
            rgb = P[idx].astype(np.uint8)
            if k == 'school-1':
                clean_school_windows(rgb)
                draw_school_signs(rgb)
                draw_school_shoebox(rgb)
            elif k == 'residential-1':
                draw_residential_board(rgb)
            elif k == 'residential-2':
                draw_residential_cat(rgb)
            else:
                draw_park_board(rgb)
            Image.fromarray(rgb).save(OUT / 'bg' / f'{k}.png', optimize=True)
        else:
            save_index(idx, pal, OUT / 'bg' / f'{k}.png')
    # ベンチ（夜）は女の子の顔があるので、まだらをまとめる処理はしない。色は自分の組で減らす
    night.quantize(COLORS, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE).save(OUT / 'bench-night.png', optimize=True)
    # 夜明けは色が違うので、自分の色で減らす（点の大きさは同じ）
    dawn.quantize(COLORS, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE).save(OUT / 'bench-dawn.png', optimize=True)

    # エンディングの絵6枚とコラージュの背景（12/14）。生成AIの「ドット絵風」の絵で、点の大きさがばらばらで色も多い。
    # ベンチと同じく 1点 4.5px（285×160 点）に打ち直し、1枚ずつ自分の色の組で減らす。
    (OUT / 'end').mkdir(exist_ok=True)
    for i in range(1, 7):
        im = median_resize(Image.open(SRC / 'end' / f'e0{i}.jpg').convert('RGB'), BENCH_W, H)
        q = im.quantize(END_COLORS, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE)
        save_index(despeckle(np.asarray(q).astype(int), 1), q, OUT / 'end' / f'e0{i}.png')
    im = Image.open(SRC / 'collage-bg.jpg').convert('RGB').resize((BENCH_W, H), Image.BOX)
    q = im.quantize(16, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE)
    save_index(despeckle(np.asarray(q).astype(int)), q, OUT / 'collage-bg.png')

    # 空き缶: 元は住宅街の元絵から 24×16 で切り出したもの（画面で 51×34px）。1点 4.5px の 11×7 点にする
    can = Image.open(SRC / 'can.png').convert('RGBA')
    a = np.asarray(can.resize((11, 7), Image.BOX))
    rgb = Image.fromarray(a[..., :3]).quantize(palette=pal, dither=Image.Dither.NONE).convert('RGB')
    out = np.dstack([np.asarray(rgb), np.where(a[..., 3] > 110, 255, 0).astype(np.uint8)])
    Image.fromarray(out, 'RGBA').save(OUT / 'can.png', optimize=True)
    print('ok')


if __name__ == '__main__':
    main()
