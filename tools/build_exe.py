"""適用ツール（installer/WitNJPFix.cs）を .NET Framework 4 の csc でビルドして installer/WitNJPFix.exe を作る（Windows 専用）。"""
import os, sys, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def main():
    csc = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
    src = os.path.join(ROOT, "installer", "WitNJPFix.cs"); out = os.path.join(ROOT, "installer", "WitNJPFix.exe")
    r = subprocess.run([csc, "/nologo", "/optimize+", "/target:exe", "/codepage:65001", "/out:" + out, src], capture_output=True)
    msg = r.stdout.decode("cp932", "replace") + r.stderr.decode("cp932", "replace")
    print(msg.strip() or "installer/WitNJPFix.exe をビルドしました")
    if r.returncode: sys.exit(1)
if __name__ == "__main__": main()
