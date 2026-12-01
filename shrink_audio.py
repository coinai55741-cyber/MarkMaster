"""把語音 MP3 轉成 64 kbps 單聲道（原本 192 kbps 立體聲，人聲用不到），檔案約剩 1/3，手機載入比較快。
已經是單聲道、64 kbps 以下的檔案會跳過，所以重跑 fetch_audio.py 下載新音檔之後，再跑一次這支就好。
用法：python shrink_audio.py            （audio/ 和 audio_fw/ 全部）
需要 ffmpeg。原檔不會另外備份，要留原檔請先自己複製。
"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIRS = [HERE / "audio", HERE / "audio_fw"]
RATE = 64   # kbps


def info(p):
    # 用音訊串流本身的位元率判斷：很短的檔案用整個檔案算（format）會因為檔頭偏高，已經轉過的又被重轉
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels,bit_rate",
                        "-of", "json", str(p)], capture_output=True, text=True)
    j = json.loads(r.stdout or "{}")
    st = (j.get("streams") or [{}])[0]
    ch = st.get("channels", 2)
    br = int(st.get("bit_rate", 0) or 0)
    return ch, br


def shrink(p):
    ch, br = info(p)
    if ch == 1 and br <= RATE * 1000 + 2000:
        return "skip", 0, 0
    tmp = p.with_suffix(".tmp.mp3")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-ac", "1", "-b:a", f"{RATE}k",
                        "-map_metadata", "-1", str(tmp)], capture_output=True, text=True)
    if r.returncode or not tmp.exists() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        return "fail:" + r.stderr.strip()[:120], 0, 0
    before = p.stat().st_size
    os.replace(tmp, p)
    return "ok", before, p.stat().st_size


def main():
    files = sorted(f for d in DIRS if d.exists() for f in d.rglob("*.mp3") if not f.name.endswith(".tmp.mp3"))
    with ThreadPoolExecutor(max_workers=min(16, os.cpu_count() or 4)) as ex:
        res = list(ex.map(shrink, files))
    done = [r for r in res if r[0] == "ok"]
    fails = [(f, r[0]) for f, r in zip(files, res) if r[0].startswith("fail")]
    b, a = sum(r[1] for r in done), sum(r[2] for r in done)
    print(f"轉檔 {len(done)}、跳過 {sum(r[0] == 'skip' for r in res)}、失敗 {len(fails)}；{b / 1e6:.1f} MB → {a / 1e6:.1f} MB")
    for f, e in fails:
        print("  失敗", f.relative_to(HERE), e)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
