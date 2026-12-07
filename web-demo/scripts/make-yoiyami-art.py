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
COLORS = 128                   # 色の数（夜の組・夜明けの組）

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
    night = median_resize(Image.open(SRC / 'bench-night.jpg').convert('RGB'), BENCH_W, H)
    dawn = median_resize(Image.open(SRC / 'bench-dawn.jpg').convert('RGB'), BENCH_W, H)

    # 夜の色の組: 背景5枚とベンチ（夜）をまとめて減らす
    sheet = Image.new('RGB', (PANEL_W, H * 6 + H))
    for i, im in enumerate(small.values()): sheet.paste(im, (0, i * H))
    sheet.paste(night, (0, 5 * H))
    pal = sheet.quantize(COLORS, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE)

    (OUT / 'bg').mkdir(parents=True, exist_ok=True)
    for k, im in small.items():
        im.quantize(palette=pal, dither=Image.Dither.NONE).save(OUT / 'bg' / f'{k}.png', optimize=True)
    night.quantize(palette=pal, dither=Image.Dither.NONE).save(OUT / 'bench-night.png', optimize=True)
    # 夜明けは色が違うので、自分の色で減らす（点の大きさは同じ）
    dawn.quantize(COLORS, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE).save(OUT / 'bench-dawn.png', optimize=True)

    # 空き缶: 元は住宅街の元絵から 24×16 で切り出したもの（画面で 51×34px）。1点 4.5px の 11×7 点にする
    can = Image.open(SRC / 'can.png').convert('RGBA')
    a = np.asarray(can.resize((11, 7), Image.BOX))
    rgb = Image.fromarray(a[..., :3]).quantize(palette=pal, dither=Image.Dither.NONE).convert('RGB')
    out = np.dstack([np.asarray(rgb), np.where(a[..., 3] > 110, 255, 0).astype(np.uint8)])
    Image.fromarray(out, 'RGBA').save(OUT / 'can.png', optimize=True)
    print('ok')


if __name__ == '__main__':
    main()
