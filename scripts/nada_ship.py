# -*- coding: utf-8 -*-
"""灘中入試 R6・R8（算数・理科・国語）を原簿とフレディに流しこむ（2026-12-10）

  本人決定：長男専用・オトン学園には出さない・フレディだけ。国語も本文を全文とる（私的利用）
  → 中身は gitignore の docs/_genbo/nada_nyushi/ と memory の原簿と freddy_data/（リポ外）にだけ置く。このファイルに中身を書かない

  python scripts/nada_ship.py check [--only s6a,k6b]   … 材料の点検
  python scripts/nada_ship.py genbo [--write]          … memory の原簿に節ごと入れる（全担当）
  python scripts/nada_ship.py freddy [--write]         … フレディ用の作問ファイル（教科ごとに1本）
"""
import io, json, os, re, sys, shutil
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(BASE, "docs", "_genbo", "nada_nyushi")
GENBO = os.path.expanduser(r"~\.claude\projects\c--Users-User-Desktop-Claude\memory\hamagakuen_ryomon_genbo.md")
FREDDY_DIR = os.path.join(os.path.dirname(BASE), "freddy_data", "manual_app")
FREDDY_FILE = {"算数": "app_nada_nyushi_sansu.json", "理科": "app_nada_nyushi_rika.json", "国語": "app_nada_nyushi_kokugo.json"}
SECTION = "# 灘中入試 令和6年度・令和8年度（算数・理科・国語）"
NOTE = ("本人決定 2026-12-10：長男専用の特別教材。オトン学園には出さずフレディだけ。国語は本文まで全文（私的利用・公開リポに入れない）。"
        "作業 docs/_genbo/nada_nyushi/（gitignore）・流しこみ scripts/nada_ship.py")
HEAD = re.compile(r"^### 【(HG-\d+)】(.*)$", re.M)


def tantou():
    ts = json.load(io.open(os.path.join(W, "_tantou.json"), encoding="utf-8"))
    only = next((a.split(",") for i, a in enumerate(sys.argv) if i and sys.argv[i - 1] == "--only"), None)
    return [t for t in ts if not only or t["id"] in only]


def load(t):
    g = os.path.join(W, "g1", t["id"] + ".md"); s = os.path.join(W, "sakumon", t["id"] + ".json")
    md = io.open(g, encoding="utf-8").read() if os.path.exists(g) else None
    sk = json.load(io.open(s, encoding="utf-8")) if os.path.exists(s) else None
    return md, sk


def check():
    bad = 0; tot = [0, 0, 0]
    def ng(*a):
        nonlocal bad; bad += 1; print("!!", *a)
    for t in tantou():
        md, sk = load(t)
        if md is None or sk is None: print("…", t["id"], "まだ（原簿 %s・作問 %s）" % (md is not None, sk is not None)); continue
        tot[0] += 1
        hs = HEAD.findall(md)
        if [h for h, _ in hs] != [x.get("hg") for x in sk]: ng(t["id"], "原簿と作問のHGの並びがちがう", [h for h, _ in hs], [x.get("hg") for x in sk])
        for h, ttl in hs:
            n = int(h[3:])
            if not t["hg"] <= n <= t["hgmax"]: ng(t["id"], h, "帯の外")
            if not ttl.startswith("灘中入試 %s %s %s" % (t["year"], t["subj"], t["day"])): ng(t["id"], h, "見出しの頭がちがう:", ttl[:40])
        for m in re.finditer(r"^- 図SVG[^:]*: (.*)$", md, re.M):
            try: ET.fromstring(m.group(1))
            except ET.ParseError as e: ng(t["id"], "原簿の図がXMLでない", e)
        for x in sk:
            tot[1] += 1
            for k in ("hg", "year", "subject", "day", "label", "title", "unit", "star", "steps"):
                if x.get(k) in (None, "", []): ng(t["id"], x.get("hg"), "欄が空:", k)
            if t["subj"] == "国語" and len(x.get("honbun") or "") < 200 and "本文なし" not in (x.get("note") or ""):
                print("?? %s %s 本文が短い（%d字）。本文の無い大問なら note に「本文なし」" % (t["id"], x.get("hg"), len(x.get("honbun") or "")))
            for sv in [x.get("svg")] + [s.get("svg") for s in x.get("steps") or []]:
                if not sv: continue
                try: ET.fromstring(sv)
                except ET.ParseError as e: ng(t["id"], x.get("hg"), "図がXMLでない", e)
            for s in x.get("steps") or []:
                tot[2] += 1
                if not (s.get("question") or "").strip(): ng(t["id"], x.get("hg"), s.get("sub"), "question が空")
                if not str(s.get("answer") or "").strip(): ng(t["id"], x.get("hg"), s.get("sub"), "answer が空（未確定なら「未確定」）")
                if not (s.get("meaning") or "").strip(): ng(t["id"], x.get("hg"), s.get("sub"), "meaning（解説）が空")
                ch = s.get("choices")
                if ch and s.get("answer_sym") and s["answer"] not in ch: ng(t["id"], x.get("hg"), s.get("sub"), "answer が choices に無い")
    print("担当%d・大問%d・小問%d・問題 %d件" % (tot[0], tot[1], tot[2], bad))
    return bad == 0


def genbo(write):
    txt = io.open(GENBO, encoding="utf-8").read(); recs = []
    for t in tantou():
        md, _ = load(t)
        if md is None: sys.exit("!! %s の原簿がまだ" % t["id"])
        for m in re.finditer(r"^### 【HG-\d+】.*?(?=^### |^## |^# |\Z)", md, re.M | re.S):
            recs.append(m.group(0).rstrip("\n") + "\n")
    recs.sort(key=lambda r: int(re.match(r"### 【HG-(\d+)】", r).group(1)))
    hgs = [re.match(r"### 【(HG-\d+)】", r).group(1) for r in recs]
    if SECTION in txt:
        i = txt.index(SECTION); j = txt.find("\n# ", i + 1); j = len(txt) if j < 0 else j + 1
        txt = txt[:i] + txt[j:]
    dup = [h for h in hgs if ("### 【%s】" % h) in txt]
    print("レコード%d本（%s〜%s）・節の外に同じHG %d本 %s" % (len(recs), hgs[0], hgs[-1], len(dup), dup[:5]))
    if dup: sys.exit("!! HGが重なる")
    txt = txt.rstrip("\n") + "\n\n" + SECTION + "\n\n> " + NOTE + "\n\n" + "\n".join(recs) + "\n"
    if write:
        shutil.copy(GENBO, GENBO + ".bak-nada")
        io.open(GENBO, "w", encoding="utf-8").write(txt)
        print("書きこみ:", GENBO)


def freddy(write):
    files = {}
    for t in tantou():
        _, sk = load(t)
        if sk is None: sys.exit("!! %s の作問がまだ" % t["id"])
        for x in sk:
            files.setdefault(FREDDY_FILE[t["subj"]], []).append(x)
    for fn, rows in sorted(files.items()):
        rows.sort(key=lambda r: int(r["hg"][3:]))
        print("フレディ用 %s：%d大問・%d小問" % (fn, len(rows), sum(len(o["steps"]) for o in rows)))
        if write:
            os.makedirs(FREDDY_DIR, exist_ok=True)
            io.open(os.path.join(FREDDY_DIR, fn), "w", encoding="utf-8").write(json.dumps(rows, ensure_ascii=False, indent=1))
            print("書きこみ:", os.path.join(FREDDY_DIR, fn))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    wr = "--write" in sys.argv
    if cmd == "check": sys.exit(0 if check() else 1)
    {"genbo": genbo, "freddy": freddy}[cmd](wr)
