"""把 data/情境應答 的六腔題庫轉成原型網頁用的 data.js。
題庫有改（重跑 make_pairs.py）之後，再跑一次這支。"""
import csv, json, re
from pathlib import Path
import sys
from context_lines import CONTEXT, dialogue_lines

HERE = Path(__file__).parent
SRC = HERE / "data" / "情境應答"
DIALECTS = ["四縣腔", "南四縣腔", "海陸腔", "大埔腔", "饒平腔", "詔安腔"]
sys.path.insert(0, str(SRC))
from make_pairs import EXTRA_DECOYS, topic_of  # noqa: E402


def audio(dialect, n):
    # 音檔由 fetch_audio.py 下載到本機；瀏覽器無法直接播 Google Drive 連結
    p = HERE / "audio" / dialect / f"{n}.mp3"
    return f"audio/{dialect}/{n}.mp3" if p.exists() else ""


def lipsync(dialect, n):
    # 對嘴資料由 make_lipsync.py 產生；只留時間與嘴型，縮小檔案
    p = HERE / "lipsync" / dialect / f"{n}.json"
    if not p.exists():
        return []
    return [[k["t"], k["mouth"]] for k in json.loads(p.read_text(encoding="utf-8"))["keys"]]


def line(r, prefix):
    n = r[f"{prefix}序號"]
    return {"h": r[f"{prefix}客語"], "m": r[f"{prefix}華語"], "p": r[f"{prefix}拼音"],
            "s": audio(CUR, n), "k": lipsync(CUR, n)}


def ctx_line(n, r):
    return {"h": r["客語"], "m": r["華語"], "p": r["拼音"], "s": audio(CUR, n), "k": lipsync(CUR, n)}


data, extra = {}, {}
for d in DIALECTS:
    CUR = d
    dlg = dialogue_lines(d)
    with open(SRC / f"情境應答題庫_{d}.csv", encoding="utf-8-sig") as f:
        data[d] = [{
            "id": int(r["題號"]), "topic": r["主題"],
            "ctx": [ctx_line(n, dlg[n]) for n in CONTEXT.get(int(r["問句序號"]), [])],
            "q": line(r, "問句"), "a": line(r, "答句"),
            "decoy": r["可當誘答"] == "是",
            "near": [line(r, "近誘答1"), line(r, "近誘答2")],
            "xfar": [dlg[int(n)]["客語"] for n in (r.get("排除遠誘答序號") or "").split("、") if n],
            "alt": [ctx_line(int(n), dlg[int(n)]) for n in (r.get("也可當答案序號") or "").split("、") if n],
        } for r in csv.DictReader(f)]
    # 額外遠誘答：不是任何題目的答句，只拿來當別主題題目的遠誘答（或列在某題的 alt）
    extra[d] = [{"topic": topic_of(n), "decoy": True, "a": ctx_line(n, dlg[n])} for n in sorted(EXTRA_DECOYS)]

(HERE / "data.js").write_text(
    "// 由 build_data.py 產生，請勿手動修改\nwindow.QUIZ = " +
    json.dumps(data, ensure_ascii=False, indent=0) + ";\nwindow.QUIZ_EXTRA = " +
    json.dumps(extra, ensure_ascii=False, indent=0) + ";\n", encoding="utf-8")
# 遊戲用：每個腔一個檔，按「進入夢境」時才載入選定的腔（data.js 留給題目檢查頁）
QDIR = HERE / "quiz"
QDIR.mkdir(exist_ok=True)
for d, items in data.items():
    (QDIR / f"{d}.js").write_text(
        f"// 由 build_data.py 產生，請勿手動修改\n(window.QUIZ = window.QUIZ || {{}})[{json.dumps(d, ensure_ascii=False)}] = " +
        json.dumps(items, ensure_ascii=False, separators=(",", ":")) + ";\n" +
        f"(window.QUIZ_EXTRA = window.QUIZ_EXTRA || {{}})[{json.dumps(d, ensure_ascii=False)}] = " +
        json.dumps(extra[d], ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print({d: len(v) for d, v in data.items()})
