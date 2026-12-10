# -*- coding: utf-8 -*-
r"""小5 春期講習・夏期講習（算数・理科）の「担当ごとの下ごしらえ」（2026-12-10・標準方式 G1→G23→親）。

  python scripts/koushu5_prep.py <担当id> [<担当id> ...] [--force]

やること（外部送信なし・OCRは使わない＝2026-12-10 本人決定）：
  1. 作業フォルダ `docs/_genbo/koushu5/w_<担当id>/` を作る（pages g1 svg patch out）
  2. 問題ページと解答ページ（見こみの範囲の前後1ページまで）を、原本の解像度（約192dpi）で書き出す
     ★埋めこみ画像をそのまま出さないのは、ページの回転を反映させるため
  3. 解答ページの一覧画像 `pages/kaitou_index.png`（赤い札＝本のページ番号）
  4. `_G1_SHIJI.md`（`docs/_genbo/_G1_SHIJI_koushu5.md` の差しこみ）を書く
担当表は `docs/_genbo/koushu5/_tantou.json`（q＝問題ページ、a＝解答ページの見こみ、hg〜hgmax＝本番のHG帯）。
"""
import glob, io, json, os, sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import fitz
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(BASE, 'docs/_genbo/koushu5')
KETSU = r'C:\Users\User\Desktop\浜問題\_結合\小5'
BOOKS = {
    'hs': u'小5_春期講習_算数_No.1-3_問題＋解答.pdf',
    'ns': u'小5_夏期講習_算数_No.1-4_問題＋解答.pdf',
    'hr': u'小5_春期講習_理科_No.1-3_問題＋解答.pdf',
    'nr': u'小5_夏期講習_理科_No.1-4_問題＋解答.pdf',
}
DPI = 192


def tantou(tid):
    for t in json.load(io.open(os.path.join(ROOT, '_tantou.json'), encoding='utf-8')):
        if t['id'] == tid:
            return t
    sys.exit('✗ 担当表に無い: %s' % tid)


def work_dir(tid):
    return os.path.join(ROOT, 'w_%s' % tid)


def trial_prefix(tid):
    return u'TRIAL-K5-%s-' % tid.upper()


def dump(doc, tag, pages, outdir):
    got = {}
    for pg in pages:
        fn = os.path.join(outdir, '%s_p%03d.png' % (tag, pg))
        doc[pg - 1].get_pixmap(dpi=DPI).save(fn)
        got[pg] = fn
    return got


def contact(files, out, cols=4, w=420):
    ims = []
    for pg, fn in sorted(files.items()):
        im = Image.open(fn).convert('RGB')
        im = im.resize((w, int(im.height * w / im.width)))
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 110, 34], fill='red')
        dr.text((6, 6), 'p%d' % pg, fill='white')
        ims.append(im)
    h = max(i.height for i in ims)
    rows = (len(ims) + cols - 1) // cols
    c = Image.new('RGB', (cols * w, rows * h), 'white')
    for i, im in enumerate(ims):
        c.paste(im, ((i % cols) * w, (i // cols) * h))
    c.save(out)


def prep(tid, force):
    t = tantou(tid)
    pdf = os.path.join(KETSU, BOOKS[t['book']])
    doc = fitz.open(pdf)
    n = doc.page_count
    work = work_dir(tid)
    shiji_only = '--shiji-only' in sys.argv   # 指示書だけ作り直す（G1がまだ始まっていない担当だけ）
    if glob.glob(os.path.join(work, 'g1', '*.json')) and not force:
        sys.exit('✗ %s はすでにG1の出力がある。作り直すなら --force' % tid)
    for sub in ('pages', 'g1', 'svg', 'patch', 'out'):
        os.makedirs(os.path.join(work, sub), exist_ok=True)
    pg_dir = os.path.join(work, 'pages')
    mp = list(range(t['q'][0], t['q'][1] + 1))
    m = 1 if t['subj'] == u'算数' else 0     # 理科は a が講義の解答まるごと＝前後は足さない
    kp = list(range(max(1, t['a'][0] - m), min(n, t['a'][1] + m) + 1))
    if not shiji_only:
        dump(doc, 'mondai', mp, pg_dir)
        kf = dump(doc, 'kaitou', kp, pg_dir)
        contact(kf, os.path.join(pg_dir, 'kaitou_index.png'))

    rel = os.path.relpath(work, BASE).replace('\\', '/')
    subj = t['subj']
    tmpl = io.open(os.path.join(BASE, 'docs/_genbo/_G1_SHIJI_koushu5.md'), encoding='utf-8').read()
    no = int(t['lec'].split()[0].replace('No.', ''))
    rep = {
        '{TID}': tid, '{KOUSYU}': t['kousyu'], '{SUBJ}': subj, '{LEC}': t['lec'], '{GRP}': t['grp'],
        '{NO}': str(no), '{BLOCK}': '%s %s' % (' '.join(t['lec'].split()[1:]), t['grp']),
        '{MATERIAL}': u'2026 5年 %s %s' % (t['kousyu'], subj),
        '{WORK}': rel, '{PREFIX}': trial_prefix(tid), '{PDF}': os.path.join(KETSU, BOOKS[t['book']]),
        '{MONDAI}': '・'.join('mondai_p%03d' % p for p in mp),
        '{KAITOU}': '・'.join('kaitou_p%03d' % p for p in kp),
        '{KAITOU_MIKOMI}': 'p%d〜p%d' % (t['a'][0], t['a'][1]),
    }
    for a, b in rep.items():
        tmpl = tmpl.replace(a, b)
    io.open(os.path.join(work, '_G1_SHIJI.md'), 'w', encoding='utf-8', newline='\n').write(tmpl)
    print('できた: %s … 問題 %s／解答 %s' % (rel, rep['{MONDAI}'], rep['{KAITOU}']))


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not ids:
        sys.exit(__doc__)
    for tid in ids:
        prep(tid, '--force' in sys.argv)


if __name__ == '__main__':
    main()
