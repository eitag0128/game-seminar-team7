# よいやみの文字（public/yoiyami/font/）を作り直す。index.html に新しい文字を足したら実行する。
#   python -X utf8 scripts/make-yoiyami-fonts.py
# 元のフォントはこのパソコンに入っているものを使う（リポジトリには切り出した後のものだけを置く）。
#   PixelMplus12（M+ FONT LICENSE）: https://itouhiro.github.io/PixelMplus/ を入れておく
#   Noto Serif JP（SIL Open Font License 1.1）: Windows に入っている NotoSerifJP-VF.ttf、またはGoogle Fonts から入れたもの
# 必要: pip install fonttools
import sys, os
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'public', 'yoiyami')
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
out = os.path.join(ROOT, 'font')
chars = set(html)
for a, b in [(0x20, 0x7e), (0x3000, 0x30ff), (0xff01, 0xff5e), (0x2010, 0x2027), (0x2190, 0x2193), (0x25a0, 0x25ff)]:
    chars.update(chr(c) for c in range(a, b + 1))
text = ''.join(sorted(c for c in chars if ord(c) >= 0x20))
UF = os.path.expandvars(r'%LOCALAPPDATA%\Microsoft\Windows\Fonts')
def sub(font, name):
    opts = subset.Options(); opts.flavor = 'woff'; opts.layout_features = ['*']; opts.name_IDs = ['*']; opts.notdef_outline = True
    s = subset.Subsetter(opts); s.populate(text=text); s.subset(font)
    font.flavor = 'woff'; font.save(os.path.join(out, name)); print(name, os.path.getsize(os.path.join(out, name)))
sub(TTFont(os.path.join(UF, 'PixelMplus12-Regular.ttf')), 'pixel-r.woff')
sub(TTFont(os.path.join(UF, 'PixelMplus12-Bold.ttf')), 'pixel-b.woff')
for w in ():  # 会話の明朝体は 12/13 にやめた（文字はドットの字にそろえる）
    vf = TTFont(r'C:\Windows\Fonts\NotoSerifJP-VF.ttf')
    st = instancer.instantiateVariableFont(vf, {'wght': w})
    sub(st, f'serif-{w}.woff')
