# -*- coding: utf-8 -*-
"""2026-11-30 算数の宿題（小3マスター・小3最レ刷新版・小4マスター）の「アプリに無い小問」43大問を流しこむ

  材料（gitの外）: docs/_genbo/sansu_gap_2611/sakumon/*.json（アプリに無い小問の作問。publish true/false）・g1/*.md（直した原簿レコード）
  python scripts/gap2611_ship.py check            … 材料の点検だけ
  python scripts/gap2611_ship.py app [--write]    … publish=true の小問を data/hama_daimon.json へ
                                                     （app_id があればその大問の小問の並びに差しこむ／無ければ同じ回に新しい大問）
  python scripts/gap2611_ship.py genbo [--write]  … g1/*.md のレコードで memory の原簿の同じ HG を置きかえる（前の原簿は scratchpad に写す）
  python scripts/gap2611_ship.py freddy [--write] … publish=false の小問を ../freddy_data/manual_app/gap_<text_id>.json へ
                                                     （genbo_kit/kit/build_sakumon_sansu.py がアプリの小問とつなぐ）
"""
import io, json, os, re, sys, glob, shutil, datetime
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(BASE, "docs", "_genbo", "sansu_gap_2611")
MAN = os.path.join(os.path.dirname(BASE), "freddy_data", "manual_app")
GENBO = os.path.expanduser(r"~\.claude\projects\c--Users-User-Desktop-Claude\memory\hamagakuen_ryomon_genbo.md")
SP = r"C:\Users\User\AppData\Local\Temp\claude\6a4d0f2636dba533\49e9b181-5b67-4611-bfbe-741e979645ab\scratchpad"
NUMPAD = re.compile(r"^(\d+(\.\d+)?|\d+/\d+|\d+と\d+/\d+|\d+(\.\d+)?([:：]\d+(\.\d+)?)+|\d+(\.\d+)?余り\d+(\.\d+)?)$")
STEP_KEYS = ["question", "answer", "choices", "meaning", "svg", "withMainSvg"]
KANA = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン"
sys.path.insert(0, os.path.join(BASE, "scripts"))


def ordkey(s):
    if not s: return None
    s = s.replace("（", "(").replace("）", ")")
    if s[0] in "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳": return ("maru", ord(s[0]) - ord("①"))
    m = re.match(r"\((\d+)\)", s)
    if m: return ("kakko", int(m.group(1)))
    if s[0] in KANA: return ("kana", KANA.index(s[0]))
    return None


HEAD = re.compile(r"^\s*(\(\d+\)|（\d+）|[①-⑳]|[ア-ン](?=[\s　．.、）):：]))")


def zai_hgs():
    out = {}
    for p in sorted(glob.glob(os.path.join(W, "zai", "*.md"))):
        out[os.path.basename(p)[:-3]] = re.findall(r"^# ===== \S+（(HG-\d+)・", io.open(p, encoding="utf-8").read(), re.M)
    return out


def load():
    out = []
    for p in sorted(glob.glob(os.path.join(W, "sakumon", "*.json"))):
        out.append((os.path.basename(p)[:-5], json.load(io.open(p, encoding="utf-8"))))
    return out


def svg_ok(s):
    s = (s or "").strip()
    try:
        return s.startswith("<svg") and s.endswith("</svg>") and ET.fromstring(s) is not None
    except ET.ParseError:
        return False


def check():
    bad = 0; tot = [0, 0, 0]; z = zai_hgs(); have = {}
    for k, sk in load():
        hs = [x["hg"] for x in sk]; have[k] = hs
        if sorted(hs) != sorted(z.get(k, [])): print(f"!! {k} 材料の大問 {z.get(k)} と作問 {hs} がちがう"); bad += 1
        if re.search(r"\\u00[01][0-9a-fA-F]", json.dumps(sk, ensure_ascii=False).replace("\\n", "")): print(f"!! {k} 制御文字"); bad += 1
        for x in sk:
            tot[0] += 1
            if x.get("svg") and not svg_ok(x["svg"]): print("!! 大問の svg が XML でない", x["hg"]); bad += 1
            if not x.get("app_id") and any(s.get("publish") for s in x["steps"]):
                for f in ("title", "category", "unit", "star"):
                    if not x.get(f): print("!! 新しい大問に", f, "が無い", x["hg"]); bad += 1
            for s in x["steps"]:
                tot[1] += 1
                if not (s.get("meaning") or "").strip(): print("!! meaningなし", x["hg"], s.get("sub")); bad += 1
                if not str(s.get("answer") or "").strip(): print("!! answerなし", x["hg"], s.get("sub")); bad += 1
                if s.get("svg") and not svg_ok(s["svg"]): print("!! 小問の svg が XML でない", x["hg"], s.get("sub")); bad += 1
                if s.get("publish"):
                    tot[2] += 1
                    ch = s.get("choices")
                    if ch:
                        if s["answer"] not in ch or len(set(ch)) != len(ch): print("!! choices", x["hg"], s["answer"], ch); bad += 1
                    elif not NUMPAD.match(str(s["answer"]).strip()): print("!! テンキー不可", x["hg"], s["answer"]); bad += 1
                    if re.search(r"(右|左|上)の(図|表)", s["question"] + (x.get("intro") or "")): print("!! 図の向きの語", x["hg"], s.get("sub")); bad += 1
                elif not s.get("reason"): print("!! false なのに reason なし", x["hg"], s.get("sub")); bad += 1
    miss = [k for k in z if k not in have]
    if miss: print("…まだ来ていない担当:", miss)
    print(f"大問{tot[0]}・小問{tot[1]}（アプリへ{tot[2]}）・問題 {bad}件")
    return bad == 0


def index(d):
    idx = {}
    for g, gv in d["grades"].items():
        for c, cv in gv.items():
            for b, bv in cv.items():
                if isinstance(bv, dict):
                    for k, v in bv.items():
                        for x in v: idx[x["id"]] = (g, c, b, k, v, x)
    return idx


def hg_bucket(idx, hg):
    """同じ回（No.）の兄弟の大問から入れ先と id の頭を決める"""
    fp = json.load(io.open(os.path.join(os.path.dirname(BASE), "genbo_kit", "out", "freddy_problems.json"), encoding="utf-8"))
    p = next(p for p in fp["problems"] if p["hg"] == hg)
    sib = [q for q in fp["problems"] if q["text_id"] == p["text_id"] and q["no"] == p["no"] and q["oton_ids"]]
    g, c, b, k, v, x = idx[sib[0]["oton_ids"][0]]
    pre = re.match(r"(.*_)\d+$", x["id"]).group(1)
    n = max(int(re.match(r".*_(\d+)$", y["id"]).group(1)) for y in v if y["id"].startswith(pre)) + 1
    return (g, c, b, k, v), pre + str(n), p


def app(write):
    if not check(): sys.exit("点検で止めた")
    p = os.path.join(BASE, "data", "hama_daimon.json"); raw = io.open(p, encoding="utf-8", newline="").read(); d = json.loads(raw)
    idx = index(d); log = []
    for k, sk in load():
        for x in sk:
            pub = [s for s in x["steps"] if s.get("publish")]
            if not pub: continue
            ys = [{kk: s[kk] for kk in STEP_KEYS if kk in s and s[kk] not in (None, "")} for s in pub]
            if x.get("app_id"):
                item = idx[x["app_id"]][5]
                if item.get("hg") not in (None, x["hg"]) and not (item.get("src") or "").startswith(x["hg"]): sys.exit("hg がちがう " + x["app_id"])
                for s, y in zip(pub, ys):
                    nk = ordkey(s.get("sub")); pos = len(item["steps"])
                    for i, e in enumerate(item["steps"]):
                        m = HEAD.match(e["question"]); ek = ordkey(m.group(1)) if m else None
                        if nk and ek and ek[0] == nk[0] and ek[1] > nk[1]: pos = i; break
                    else:
                        if nk and nk[1] == 0: pos = 0   # 番号の無い大問に (1)・① を足すときは先頭（2026-11-30 最レ No.13 で末尾に入った）
                    item["steps"].insert(pos, y)
                log.append(f"{x['hg']} {x['app_id']} に小問{len(ys)}を足した")
            else:
                (g, c, b, kk, v), nid, fp = hg_bucket(idx, x["hg"])
                item = {"id": nid, "src": f"{x['hg']} 原簿・{fp['text']} {fp['bunsatsu']} No.{fp['no']} {fp['label']}", "hg": x["hg"],
                        "title": x["title"], "category": x["category"], "unit": x["unit"], "grade": int(g), "star": x["star"],
                        "intro": x.get("intro", ""), "svg": x.get("svg") or None, "steps": ys}
                v.append(item); idx[nid] = (g, c, b, kk, v, item)
                log.append(f"{x['hg']} 新しい大問 {nid}（{g}/{c}/{b}/{kk}）小問{len(ys)}")
    print(*log, sep="\n")
    if write:
        nl = "\r\n" if "\r\n" in raw else "\n"; m = re.search(r"\n( +)\S", raw); ind = len(m.group(1)) if m else 1
        txt = json.dumps(d, ensure_ascii=False, indent=ind)
        if nl == "\r\n": txt = txt.replace("\n", "\r\n")
        if raw.endswith(nl) and not txt.endswith(nl): txt += nl
        io.open(p, "w", encoding="utf-8", newline="").write(txt); print("書きこみ:", p)


def genbo(write):
    import genbo_common as gc
    new = {}
    for p in glob.glob(os.path.join(W, "g1", "*.md")):
        md = io.open(p, encoding="utf-8").read().replace("\r\n", "\n")
        for hg, s, e in gc.split_records(md):
            body = md[s:e]; m = re.search(r"^#{1,2} ", body, re.M)
            new[hg] = (body[:m.start()] if m else body).rstrip() + "\n"
    t = io.open(GENBO, encoding="utf-8").read().replace("\r\n", "\n")
    parts = []; last = 0; ch = []; seen = set()
    for hg, s, e in gc.split_records(t):
        if hg not in new: continue
        seen.add(hg)
        old = t[s:e]; m = re.search(r"^#{1,2} ", old, re.M); be = s + (m.start() if m else len(old))
        if t[s:be].split("\n", 1)[0] != new[hg].split("\n", 1)[0]: sys.exit("見出し行がちがう " + hg)
        if t[s:be].rstrip() + "\n" != new[hg]:
            ch.append(hg); parts.append(t[last:s]); parts.append(new[hg] + "\n"); last = be
    parts.append(t[last:])
    print("g1 のレコード", len(new), "／原簿に見つかった", len(seen), "／差のある", len(ch), ch)
    if set(new) - seen: sys.exit("原簿に無い HG " + str(sorted(set(new) - seen)))
    if ch and write:
        shutil.copy(GENBO, os.path.join(SP, "genbo_before_gap2611_%s.md" % datetime.datetime.now().strftime("%H%M%S")))
        io.open(GENBO, "w", encoding="utf-8").write("".join(parts)); print("書いた")


def freddy(write):
    fp = json.load(io.open(os.path.join(os.path.dirname(BASE), "genbo_kit", "out", "freddy_problems.json"), encoding="utf-8"))
    tid = {p["hg"]: p["text_id"] for p in fp["problems"]}
    out = {}
    for k, sk in load():
        for x in sk:
            st = [{"sub": s.get("sub"), "question": s["question"], "answer": s["answer"], "choices": s.get("choices"),
                   "meaning": s["meaning"], "why_not_oton": s.get("reason"), "in_app": bool(s.get("publish"))} for s in x["steps"]]
            # in_app true の小問はアプリから取る（build_sakumon_sansu は印刷の番号 sub を写すのにだけ使う）
            out.setdefault(tid[x["hg"]], []).append({"hg": x["hg"], "title": x.get("title"), "category": x.get("category"),
                                                    "star": x.get("star"), "intro": x.get("intro", ""), "steps": st})
    for t, rows in out.items():
        print(t, "大問", len(rows), "小問（アプリに出さない）", sum(len(r["steps"]) for r in rows))
        if write:
            io.open(os.path.join(MAN, "gap_%s.json" % t), "w", encoding="utf-8").write(json.dumps(rows, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    w = "--write" in sys.argv
    {"check": lambda w: check(), "app": app, "genbo": genbo, "freddy": freddy}[cmd](w)
