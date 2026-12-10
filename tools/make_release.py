"""配布用フォルダと zip を作る。 python tools/make_release.py [--version 1.0.0]
先に tools/build_exe.py で installer/WitNJPFix.exe を作っておく。
installer/edits.tsv は tools/make_public_edits.py が work/build/edits.tsv から作る（元の訳はハッシュのみ）。"""
import os, shutil, zipfile, argparse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(); ap.add_argument("--version", default="1.0.0"); VER = ap.parse_args().version
NAME = f"WarInTheNorth_JPFix_v{VER}"
DIST = os.path.join(ROOT, "dist"); D = os.path.join(DIST, NAME)
if os.path.exists(D): shutil.rmtree(D)
os.makedirs(D)
def crlf(s): return s.replace("\r\n", "\n").replace("\n", "\r\n")
readme = open(os.path.join(ROOT, "docs", "README_dist.txt"), encoding="utf-8-sig").read()
open(os.path.join(D, "README.txt"), "w", encoding="utf-8-sig", newline="").write(crlf(readme))
open(os.path.join(D, "LICENSE.txt"), "w", encoding="utf-8", newline="").write(crlf(open(os.path.join(ROOT, "LICENSE"), encoding="utf-8").read()))
for fn in ["WitNJPFix.exe", "edits.tsv", "日本語修正補完パッチを適用.bat", "アンインストール.bat"]:
    shutil.copyfile(os.path.join(ROOT, "installer", fn), os.path.join(D, fn))
for fn in ["日本語修正補完パッチを適用.bat", "アンインストール.bat"]:
    b = open(os.path.join(D, fn), "rb").read()
    assert b.count(b"\r\n") == b.count(b"\n"), fn + " は CRLF で保存すること"
z = os.path.join(DIST, NAME + ".zip")
if os.path.exists(z): os.remove(z)
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
    for fn in sorted(os.listdir(D)):
        zf.write(os.path.join(D, fn), NAME + "/" + fn)   # 日本語のファイル名は UTF-8 フラグ付きで入る
print(z, os.path.getsize(z))
