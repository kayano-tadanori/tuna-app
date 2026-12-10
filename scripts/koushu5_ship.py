# -*- coding: utf-8 -*-
"""小5 春期講習・夏期講習（算数・理科）を原簿・アプリ（通常問題）・フレディに流しこむ（2026-12-10）

  出し先（本人決定 2026-12-10「オトン学園は通常問題で出していいけど、フレディには講習って内容で出したい」）
    アプリ … 通常問題 data/sansu_<category>.json・data/rika_<category>.json（1小問＝1問・単元タグ）
    フレディ … freddy_data/manual_app/app_g5_koushu.json（全小問の作問。出せないものも in_oton:false で）

  材料（gitの外）: docs/_genbo/koushu5/g1/<担当>.md（原簿レコード）・sakumon/<担当>.json（全小問の作問）
                  docs/_genbo/koushu5/app_override.json（通常問題に出すための書きかえ。id|sub ごとに question/meaning/unit/category/difficulty）
  python scripts/koushu5_ship.py check            … 材料の点検（大問数・HG・choices・テンキー・番号で前の小問を指す文）
  python scripts/koushu5_ship.py build            … 通常問題の形を docs/_genbo/koushu5/app/ に書き出す（監査はこれを読む）
  python scripts/koushu5_ship.py app [--write]    … data/ に入れる（同じ id は置きかえ）
  python scripts/koushu5_ship.py genbo [--write]  … memory の原簿に g1 レコードを入れる（節ごと置きかえ）
  python scripts/koushu5_ship.py freddy [--write] … フレディ用の作問ファイルを書く
  ★担当を絞るとき: --only hs1C,hs2C
"""
import io, json, os, re, sys, shutil, datetime
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(BASE, "docs", "_genbo", "koushu5")
OUT = os.path.join(W, "app")
GENBO = os.path.expanduser(r"~\.claude\projects\c--Users-User-Desktop-Claude\memory\hamagakuen_ryomon_genbo.md")
FREDDY_DIR = os.path.join(os.path.dirname(BASE), "freddy_data", "manual_app")
# genbo_kit/config.json の texts の sakumon_glob と同じ名前にする
FREDDY_FILE = {("春期講習", "算数"): "app_g5_koushu_haru_sansu.json", ("夏期講習", "算数"): "app_g5_koushu_natsu_sansu.json",
               ("春期講習", "理科"): "app_g5_koushu_haru_rika.json", ("夏期講習", "理科"): "app_g5_koushu_natsu_rika.json"}
SECTION = "# ☀️ 小5 春期講習・夏期講習（算数・理科） ★2026-12-10 原簿化（HG-12701〜）"
NOTE = ("本人が2026-12-10に Drive に置いた4本を結合した本（`_結合/小5/小5_春期講習_…`・`小5_夏期講習_…`）から G1 が起こした。"
        "答えは各担当が自分で解いて解答の印刷と突き合わせた（各レコードの「検算」）。作問は `docs/_genbo/koushu5/sakumon/`、"
        "アプリは通常問題（本人決定「オトン学園は通常問題で」）、フレディは「講習」テキスト。")
NUMPAD = re.compile(r"^(\d+(\.\d+)?|\d+/\d+|\d+と\d+/\d+|\d+(\.\d+)?([:：]\d+(\.\d+)?)+|\d+(\.\d+)?余り\d+(\.\d+)?|(?=\d)(\d+割)?(\d+分)?(\d+厘)?)$")  # 余り・歩合＝js/sansu.js の余り入力・割分厘キー
TSUJO = {
    "sansu": {"keisan": ("sansu_keisan", "sk"), "kazu": ("sansu_kazu", "sn"), "kisoku": ("sansu_kisoku", "sr"),
              "bun": ("sansu_bun", "sb"), "tokusan": ("sansu_tokusan", "st"), "wariai": ("sansu_wariai", "sw"),
              "zu": ("sansu_zu", "sz"), "hayasa": ("sansu_hayasa", "sh"), "baai": ("sansu_baai", "sc"),
              "rittai": ("sansu_rittai", "sr")},
    "rika": {"shokubutsu": ("rika_shokubutsu", "rp"), "hikari_oto": ("rika_hikarioto", "ho"), "sora": ("rika_sora", "rk"),
             "mono": ("rika_mono", "rm"), "suiyoueki": ("rika_suiyoueki", "rs"), "tenki": ("rika_tenki", "tk"),
             "doubutsu": ("rika_doubutsu", "rd"), "kitai": ("rika_kitai", "kt"), "chikara": ("rika_chikara", "rc")},
}
LABEL = re.compile(r"^\s*(?:問\s*\d+|\(\d+\)|（\d+）|[①-⑳])\s*")
REF = re.compile(r"(問\s*\d+\s*(?:の|で|と|より|から)|\(\d+\)\s*(?:の|で|と|より|から)|[①-⑳]\s*(?:の答|で(?:正しく|求め|答え)|より|から))")
HEAD = re.compile(r"^### 【(HG-\d+)】", re.M)


def wdir(t):
    return os.path.join(W, "w_" + t["id"])


def tantou():
    u"""標準方式（G1→G23→親の g1_join）で out/daimon.json まで出来た担当だけ。
    ★旧方式の g1/*.md・sakumon/*.json（2026-12-10 午前・ルール外で作った分）は使わない＝照合用。"""
    T = json.load(io.open(os.path.join(W, "_tantou.json"), encoding="utf-8"))
    only = next((a.split(",") for i, a in enumerate(sys.argv) if i and sys.argv[i - 1] == "--only"), None)
    have = [t for t in T if os.path.exists(os.path.join(wdir(t), "out", "daimon.json"))]
    return [t for t in have if not only or t["id"] in only]


def trial_order(t):
    u"""担当の仮ID（TRIAL-K5-<ID>-<大問番号>）を大問番号の順に。★理科は大問番号が担当をまたいで続く（5,6,7…）ので、
    HG は印刷の番号でなく**担当の中での順番**で帯にふる。"""
    hs = set()
    for f in os.listdir(os.path.join(wdir(t), "g1")):
        if f.endswith(".json"):
            for it in json.load(io.open(os.path.join(wdir(t), "g1", f), encoding="utf-8"))["items"]:
                hs.add(it["hg"])
    def key(h):  # 4A〜4D（大問の中で[A][B]…と番号が振り直される理科の大問）も並べられるように
        m = re.match(r"(\d+)(.*)$", h.rsplit("-", 1)[1])
        return (int(m.group(1)), m.group(2))
    return sorted(hs, key=key)


def real_hg(t, trial):
    hg = t["hg"] + trial_order(t).index(trial)
    if hg > t["hgmax"]:
        sys.exit("!! %s %s がHG帯（〜%d）をこえる" % (t["id"], trial, t["hgmax"]))
    return "HG-%d" % hg


def load(t):
    u"""g1_join の出力を、作問の形（sk）と原簿レコード（md）にする。HGは帯から本番の番号に置きかえる。
    アプリに出さない回答箇所（G23 の exclusions）も、フレディ用に publish:false で残す（答えは G1 の枠から）。"""
    w = wdir(t)
    daimon = json.load(io.open(os.path.join(w, "out", "daimon.json"), encoding="utf-8"))
    md = io.open(os.path.join(w, "out", "genbo_records.md"), encoding="utf-8").read()
    g3 = json.load(io.open(os.path.join(w, "patch", "g3.json"), encoding="utf-8"))
    slots, kaihou, qtext = {}, {}, {}
    for f in sorted(os.listdir(os.path.join(w, "g1"))):
        if f.endswith(".json"):
            for it in json.load(io.open(os.path.join(w, "g1", f), encoding="utf-8"))["items"]:
                slots[it["hg"]] = {s["aid"]: s for s in it["kotae"]["slots"]}
                kaihou[it["hg"]] = it["kaihou_insatsu"].get("text") or ""
                qtext[it["hg"]] = {q["qid"]: q["text"] for q in it["setsumon"].get("questions") or []}
    trials = re.findall(r"^### 【(TRIAL-K5-[^】]+)】", md, re.M)
    for tr in sorted(trials, key=len, reverse=True):          # ★-1 が -10 の頭を食わないよう長い順
        md = md.replace("【%s】" % tr, "【%s】" % real_hg(t, tr))
    sk = []
    for x in daimon:
        tr = x["hg"]; n = tr.rsplit("-", 1)[1]          # 「4」または「4A」（理科で[A][B]…と振り直す大問）
        nl = re.sub(r"^(\d+)([A-Z])$", r"\1[\2]", n)
        steps = []
        g3s = (g3.get(tr) or {}).get("steps", [])
        for i, s in enumerate(x["steps"]):
            # ★前置きの一文のあとに「(3)」が来る小問がある（ns4B 4(3)）。行の頭ならどこでも番号として拾う
            m = LABEL.match(s["question"]) or next((LABEL.match(ln) for ln in s["question"].split("\n") if LABEL.match(ln)), None)
            s = dict(s, sub=(m.group(0).strip() if m else ""), publish=True)
            # ★理科：答えが全角の数字や「２（枚）」（単位がかっこ書き）だと take_unit で取り出せない（夏期講習理科 No.1 大問1(3)）。
            #   選択肢の無い小問だけ、半角にしてかっこ書きの単位を外す（原簿は印刷どおり）
            if not s.get("choices"):
                a = str(s["answer"]).translate(str.maketrans("０１２３４５６７８９．／：", "0123456789./:")).strip()
                a = re.sub(r"^([\d./:]+)\s*[（(][^）)]*[）)]$", r"\1", a)
                if a != s["answer"] and NUMPAD.match(a): s["answer"] = a
            # ★理科の記号選び：G1 の答えは記号（ア）、choices は選択肢の文。g3 の answer（正解の文）にそろえる
            if s.get("choices") and s["answer"] not in s["choices"] and i < len(g3s) and g3s[i].get("answer") in s["choices"]:
                s["answer"] = g3s[i]["answer"]
            if i < len(g3s) and g3s[i].get("ref_aid") in slots.get(tr, {}):
                sl = slots[tr][g3s[i]["ref_aid"]]
                lab = re.sub(r"^\s*[（(]\d+[）)]\s*", "", sl.get("label") or "")
                if g3s[i].get("ref_vid"):
                    lab = next((v.get("label") or "" for v in sl.get("values") or [] if v.get("vid") == g3s[i]["ref_vid"]), "") or lab
                s["_lab"] = lab
            steps.append(s)
        # ★監査 koushu5_r1：G1 は「◎〔図2〕は…」のような途中の前置きを、そのかたまりの最初の小問の文の頭に入れる。
        #   (3)以降が別々に出ると前置きが消えて解けない（夏期理科 No.2・No.3）。次の◎までの小問の頭に同じ前置きを付ける
        qorder = list(qtext.get(tr, {}).keys()); lead = {}; cur = ""
        for q in qorder:
            t0 = qtext[tr][q]
            if t0.lstrip().startswith("◎"):
                ls = t0.split("\n"); cut = next((k for k, ln in enumerate(ls) if LABEL.match(ln)), len(ls))
                cur = "\n".join(ls[:cut]).strip()
            lead[q] = cur
        for i, s in enumerate(steps):
            q = g3s[i].get("ref_qid") if i < len(g3s) else None
            if q is None and i < len(g3s) and g3s[i].get("ref_aid") in slots.get(tr, {}):
                q = slots[tr][g3s[i]["ref_aid"]].get("qid")
            ld = lead.get(q or "", "")
            if ld and ld not in s["question"]:
                s["question"] = ld + "\n" + s["question"]
        # ★監査 koushu5_r1：①〜④・X/Y を1問ずつに分けると、どれも同じ設問文になり「どこを聞いているか」が消える
        #   （春期理科 No.2 発展 大問1(1) ほか）。同じ文が2つ以上あるときだけ、①…の行をその番の1行にしぼるか、
        #   しぼれなければ末尾に「（ここで答えるのは［①］）」を足す。印刷の答えの枠のラベルを使う
        cnt = {}
        for s in steps: cnt[s["question"]] = cnt.get(s["question"], 0) + 1
        for s in steps:
            lab = s.pop("_lab", "")
            if not lab: continue
            lines = s["question"].split("\n")
            mark = re.compile(r"^\s*[①-⑳]")
            # ★①②…の行が2つ以上あれば、ほかの番が外した小問でも、その番のかたまりだけにしぼる（夏期理科 No.1 大問7(5)）
            if re.match(r"^[①-⑳]$", lab) and any(ln.strip().startswith(lab) for ln in lines) and sum(1 for ln in lines if mark.match(ln)) > 1:
                keep, cur = [], None          # ①の行から次の②の行の前までが①のかたまり（選択肢の行もふくむ）
                for ln in lines:
                    if mark.match(ln): cur = ln.strip()[0]
                    if cur is None or cur == lab: keep.append(ln)
                s["question"] = "\n".join(keep)
            elif cnt[s["question"]] > 1:
                s["question"] = s["question"].rstrip() + "\n（ここで答えるのは［%s］）" % lab
        nth = {}
        for s in steps:
            nth[s["sub"]] = nth.get(s["sub"], 0) + 1; s["nth"] = nth[s["sub"]]
        for e in (g3.get(tr) or {}).get("exclusions", []):
            sl = slots[tr][e["aid"]]
            ans = sl["text"]
            if e.get("vid"):
                ans = next(v["text"] for v in sl["values"] if v["vid"] == e["vid"])
            # ★監査 koushu5_c1：外した小問の設問が「(1)」だけだった → G1 の設問文を入れる（フレディが読む）
            q = qtext.get(tr, {}).get(sl.get("qid")) or e.get("label") or ""
            steps.append({"sub": e.get("label") or "", "question": q, "answer": ans,
                          "choices": None, "meaning": "", "publish": False, "reason": e["reason"]})
        sk.append(dict(x, id="%s_%s" % (t["id"].lower(), n.lower()), hg=real_hg(t, tr), label="大問%s" % nl, steps=steps,
                       kaihou=kaihou.get(tr, "")))
    return sk, md


def overrides():
    p = os.path.join(W, "app_override.json")
    return json.load(io.open(p, encoding="utf-8")) if os.path.exists(p) else {}


def okey(ov, x, s):
    u"""override を引く。"<id>|<sub>" に、同じ sub の n 番目の step だけにかかる "<id>|<sub>#n" を重ねる
    （同じ(2)に①②③の step があり、1つずつ問題文を直したいとき。監査 koushu5_r1）。"""
    o = dict(ov.get(key(x, s), {}))
    o.update(ov.get("%s#%d" % (key(x, s), s.get("nth") or 0), {}))
    return o


def key(x, s):
    return "%s|%s" % (x["id"], s.get("sub", ""))


def subj(t):
    return "sansu" if t["subj"] == "算数" else "rika"


def clean_intro(t):
    t = (t or "").strip()
    if re.fullmatch(r"[^。]{0,30}について、?(次|あと|以下)の問いに答えなさい。", t): return ""
    t = re.sub(r"(これについて[、，]?|このとき[、，]?)?(以下|あと|次)の問いに答えなさい。", "", t)
    return t.strip()


def check():
    bad = 0; ov = overrides(); tot = [0, 0, 0]
    for t in tantou():
        sk, md = load(t)
        hs = HEAD.findall(md)
        if hs != [x["hg"] for x in sk]: print("!! %s 原簿%d本と作問%d本（HGの並び）がちがう" % (t["id"], len(hs), len(sk))); bad += 1
        for h in hs:
            n = int(h[3:])
            if not t["hg"] <= n <= t["hgmax"]: print("!! %s %s が帯の外" % (t["id"], h)); bad += 1
        if re.findall(r"\\u00[01][0-9a-fA-F]", json.dumps(sk, ensure_ascii=False)): print("!! %s 制御文字" % t["id"]); bad += 1
        for x in sk:
            tot[0] += 1
            if not x["id"].startswith(t["id"].lower() + "_"): print("!! id", x["id"]); bad += 1
            if x.get("category") not in TSUJO[subj(t)]: print("!! category", x["id"], x.get("category")); bad += 1
            # ★2026-12-10 hr1K1 大問2 の図に同じ属性が2つ（fill= が2回）→ フレディ公開の段で止まった。ここで先に止める
            for sv in [x.get("svg")] + [s.get("svg") for s in x["steps"]]:
                if not sv: continue
                try: ET.fromstring(sv)
                except ET.ParseError as e: print("!! 図がXMLでない", x["id"], e); bad += 1
            for s in x["steps"]:
                tot[1] += 1
                if not s.get("publish"): continue
                tot[2] += 1
                if not (s.get("meaning") or "").strip(): print("!! meaningなし", key(x, s)); bad += 1
                if s.get("category") and s["category"] not in TSUJO[subj(t)]: print("!! category", key(x, s)); bad += 1
                ch = s.get("choices")
                if ch and not NUMPAD.match(str(s["answer"]).strip()):
                    if s["answer"] not in ch or len(set(ch)) != len(ch): print("!! choices", key(x, s)); bad += 1
                elif not NUMPAD.match(re.sub(r"[%％]$", "", str(s["answer"]).strip())): print("!! テンキー不可", key(x, s), s["answer"]); bad += 1
                o = okey(ov, x, s)
                for fld in ("question", "meaning"):
                    q = o.get(fld) or s[fld]
                    if fld == "question" and not o.get(fld): q = LABEL.sub("", q, count=1)
                    for m in REF.finditer(q):
                        print("?? 番号で指す %s %s: …%s…" % (key(x, s), fld, q[max(0, m.start() - 15):m.end() + 15].replace("\n", " ")))
    print("大問%d・小問%d（アプリへ%d）・問題 %d件" % (tot[0], tot[1], tot[2], bad))
    return bad == 0


def tsujo_items():
    ov = overrides(); out = []
    for t in tantou():
        sk, _ = load(t)
        src = "2026年度 小5 %s %s %s %s" % (t["kousyu"], t["subj"], t["lec"], t["grp"])
        for x in sk:
            intro = clean_intro(ov.get(x["id"] + "|intro", {}).get("intro") or x.get("intro"))
            for i, s in enumerate(x["steps"]):
                if not s.get("publish"): continue
                o = okey(ov, x, s)
                cat = o.get("category") or s.get("category") or x["category"]; fn, pf = TSUJO[subj(t)][cat]
                unit = o.get("unit") or s.get("unit") or x["unit"]
                q = o.get("question")
                if not q:
                    q = "\n".join(LABEL.sub("", ln, count=1) for ln in s["question"].split("\n")).strip()
                    if intro: q = intro + "\n" + q
                svg = (x["svg"] + s["svg"]) if (s.get("svg") and s.get("withMainSvg") and x.get("svg")) else (s.get("svg") or x.get("svg") or "")
                if o.get("no_svg"): svg = ""
                ans = s["answer"]
                # ★「百分率で答えなさい」の答え「34%」：テンキーに%が無い → 数だけにして、問いに一言そえる
                mp = re.fullmatch(r"(\d+(?:\.\d+)?)[%％]", str(ans).strip())
                if mp:
                    ans = mp.group(1); q += "\n（答えは「%」をつけずに数だけ）"
                y = {"id": "%s_k5%s_%d" % (pf, x["id"], i + 1), "question": q, "answer": ans}
                ch = s.get("choices")
                if ch and not NUMPAD.match(str(s["answer"]).strip()): y["choices"] = ch
                y["meaning"] = o.get("meaning") or s["meaning"]
                y.update({"grade": 5, "difficulty": int(o.get("difficulty") or x["star"]), "unit": unit,
                          "src": "%s %s %s%s" % (x["hg"], src, x.get("label", ""), s.get("sub") or "")})
                if svg: y["svg"] = svg
                out.append((fn, y))
    return out


def build():
    u"""監査の材料を docs/_genbo/koushu5/app/ に書く（担当ごと）。
    <担当>_genbo.md＝原簿レコード（本番のHG）／<担当>_app.json＝通常問題に入る形／<担当>_sakumon.json＝全小問（出さないものは publish:false と理由）"""
    os.makedirs(OUT, exist_ok=True)
    items = tsujo_items(); c = {}
    for fn, _ in items: c[fn] = c.get(fn, 0) + 1
    json.dump([dict(y, _file=fn) for fn, y in items], io.open(os.path.join(OUT, "tsujo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for t in tantou():
        sk, md = load(t)
        pre = t["id"].lower() + "_"
        mine = [dict(y, _file=fn) for fn, y in items if "_k5" + pre in y["id"]]
        NL = chr(10)
        io.open(os.path.join(OUT, t["id"] + "_genbo.md"), "w", encoding="utf-8", newline=NL).write(md)
        io.open(os.path.join(OUT, t["id"] + "_app.json"), "w", encoding="utf-8", newline=NL).write(json.dumps(mine, ensure_ascii=False, indent=1))
        io.open(os.path.join(OUT, t["id"] + "_sakumon.json"), "w", encoding="utf-8", newline=NL).write(json.dumps(sk, ensure_ascii=False, indent=1))
    print("通常問題 %d問 %s" % (len(items), c))


def write_json(p, d):
    raw = io.open(p, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    if "\n" not in raw.strip():
        txt = json.dumps(d, ensure_ascii=False)
    else:
        ind = re.match(r"\[\s*\n(\s*)\{", raw)
        txt = json.dumps(d, ensure_ascii=False, indent=len(ind.group(1)) if ind else 2)
    if nl == "\r\n": txt = txt.replace("\n", "\r\n")
    if raw.endswith(nl) and not txt.endswith(nl): txt += nl
    shutil.copy(p, p + ".bak-koushu5-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S"))
    io.open(p, "w", encoding="utf-8", newline="").write(txt)


def app(write):
    files = {}
    for fn, y in tsujo_items(): files.setdefault(fn, []).append(y)
    for fn, items in sorted(files.items()):
        p = os.path.join(BASE, "data", fn + ".json")
        d = json.load(io.open(p, encoding="utf-8"))
        ids = {y["id"] for y in items}; n0 = len(d)
        d = [z for z in d if z.get("id") not in ids] + items
        print("%s: %d → %d（%d件を入れる）" % (fn, n0, len(d), len(items)))
        if write: write_json(p, d)


def genbo(write):
    t = io.open(GENBO, encoding="utf-8").read(); recs = []
    for tt in tantou():
        _, md = load(tt)
        for m in re.finditer(r"^### 【HG-\d+】.*?(?=^### |^## |^# |\Z)", md, re.M | re.S):
            recs.append(m.group(0).rstrip("\n") + "\n")
    recs.sort(key=lambda r: int(re.match(r"### 【HG-(\d+)】", r).group(1)))
    hgs = [re.match(r"### 【(HG-\d+)】", r).group(1) for r in recs]
    if SECTION in t:
        i = t.index(SECTION); j = t.find("\n# ", i + 1); j = len(t) if j < 0 else j + 1
        t = t[:i] + t[j:]
    dup = [h for h in hgs if ("### 【%s】" % h) in t]
    print("レコード%d本（%s〜%s）・節の外に同じHGがある %d本 %s" % (len(recs), hgs[0], hgs[-1], len(dup), dup[:5]))
    if dup: sys.exit("!! HGが重なる。帯を見直す")
    t = t.rstrip("\n") + "\n\n" + SECTION + "\n\n> " + NOTE + "\n\n" + "\n".join(recs) + "\n"
    if write:
        shutil.copy(GENBO, GENBO + ".bak-koushu5")
        io.open(GENBO, "w", encoding="utf-8").write(t)
        print("書きこみ:", GENBO)


def sub_no(s):
    m = re.search(r"\d+", s.get("sub") or "")
    return int(m.group(0)) if m else 0


def freddy(write):
    # ★フレディは texts ごとに作問ファイルを数える（publish_freddy：大問数＝原簿のそのテキストの本数）→ 講習×教科で1本ずつ
    files = {}
    ov = overrides()
    # ★監査 koushu5_ab1 2周目：問題文の直し（app_override）が通常問題にしか入らず、フレディで「8箱」と答える子が出る。
    #   フレディにも入れたい直しは、同じキーに freddy_question（設問）／freddy_intro（"<id>|intro"）／
    #   freddy_note（"<id>|kaihou"：印刷の解法メモへの注記）で書く。原簿は印刷どおりのまま
    def fq(x, s):
        return okey(ov, x, s).get("freddy_question") or s["question"]
    for t in tantou():
        sk, _ = load(t)
        fn = FREDDY_FILE[(t["kousyu"], t["subj"])]
        for x in sk:
            files.setdefault(fn, []).append({
                "hg": x["hg"], "no": int(re.match(r"No\.(\d+)", t["lec"]).group(1)),
                "book": t["kousyu"] + "・" + t["subj"], "lecture": t["lec"], "group": t["grp"],
                "label": x.get("label"), "title": x["title"], "category": x["category"], "unit": x["unit"],
                "star": x["star"], "intro": ov.get(x["id"] + "|intro", {}).get("freddy_intro") or x.get("intro", ""),
                "kaihou_insatsu": x.get("kaihou", "") + (("\n（注）" + ov[x["id"] + "|kaihou"]["freddy_note"]) if ov.get(x["id"] + "|kaihou", {}).get("freddy_note") else ""),
                # ★監査 koushu5_c1：G23 は答えを先に見せないよう step を並べかえる（通常問題用）。フレディは印刷の番号順に出す
                "steps": [{"sub": s.get("sub"), "question": fq(x, s), "answer": s["answer"],
                           "choices": s.get("choices"), "meaning": s.get("meaning") or "",
                           "in_oton": bool(s.get("publish")), "why_not_oton": s.get("reason")} for s in sorted(x["steps"], key=sub_no)]})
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
    if cmd == "build": build()
    else: {"app": app, "genbo": genbo, "freddy": freddy}[cmd](wr)
