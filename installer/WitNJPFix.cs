// War in the North 日本語修正補完パッチ 適用ツール
// 使い方: WitNJPFix.exe install [ゲームフォルダ]   … 適用
//         WitNJPFix.exe uninstall [ゲームフォルダ] … 元に戻す
//         WitNJPFix.exe status [ゲームフォルダ]    … 状態表示
// edits.tsv（同じフォルダ）の内容に従って、.sdf / .stf 内の日本語テキストを差し替える。
// edits.tsv には元の訳の文そのものは入れず、元の訳のハッシュ（UTF-16LE の SHA-256 先頭 32 桁）で照合する。
// 新しい訳が "<<ENGLISH>>" の項目は、同じレコードの英語の文を使う（英語の文は同梱しない）。
// 既存の文字列は消さず、新しい文字列をデータ末尾に追加して参照だけを付け替える。
// 元に戻すときのために、差し替えた元の訳を控えフォルダの old_text.tsv に記録する。
// ファイルはその場で上書きする（Vortex のハードリンクを保つため）。
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Win32;

static class Program
{
    const string BackupDirName = "WitNJPFix_backup";
    const string ManifestName = "manifest.tsv";
    const string OldTextName = "old_text.tsv";
    const string EnglishMark = "<<ENGLISH>>";

    static int Main(string[] args)
    {
        try { Console.OutputEncoding = new UTF8Encoding(false); } catch { }
        string cmd = args.Length > 0 ? args[0].ToLowerInvariant() : "install";
        string game = args.Length > 1 ? args[1] : FindGame();
        if (game == null || !File.Exists(Path.Combine(game, "witn.exe")))
        {
            Console.WriteLine("ゲームフォルダ（witn.exe のあるフォルダ）が見つかりません。");
            Console.WriteLine("使い方: WitNJPFix.exe install \"C:\\...\\steamapps\\common\\LORWIN\"");
            return 2;
        }
        string here = AppDomain.CurrentDomain.BaseDirectory;
        string editsPath = Path.Combine(here, "edits.tsv");
        Console.WriteLine("ゲームフォルダ: " + game);
        try
        {
            if (cmd == "install") return Install(game, editsPath);
            if (cmd == "uninstall") return Uninstall(game, editsPath);
            if (cmd == "status") return Status(game, editsPath);
            Console.WriteLine("不明なコマンド: " + cmd);
            return 2;
        }
        catch (UnauthorizedAccessException e)
        {
            Console.WriteLine("ゲームフォルダのファイルに書き込めませんでした。ゲームを終了しているか確認し、");
            Console.WriteLine("それでも失敗する場合は bat を右クリックして「管理者として実行」してください。");
            Console.WriteLine("詳細: " + e.Message);
            return 1;
        }
        catch (IOException e)
        {
            Console.WriteLine("ファイルを読み書きできませんでした（ゲームが起動中の可能性があります）: " + e.Message);
            return 1;
        }
        catch (Exception e)
        {
            Console.WriteLine("エラー: " + e);
            return 1;
        }
    }

    static string FindGame()
    {
        string here = AppDomain.CurrentDomain.BaseDirectory;
        foreach (var c in new[] { here, Path.GetDirectoryName(here.TrimEnd('\\')), Directory.GetCurrentDirectory() })
            if (c != null && File.Exists(Path.Combine(c, "witn.exe"))) return c;
        var libs = new List<string>();
        foreach (var key in new[] { @"HKEY_CURRENT_USER\Software\Valve\Steam", @"HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\Valve\Steam" })
        {
            object v = Registry.GetValue(key, key.StartsWith("HKEY_CURRENT") ? "SteamPath" : "InstallPath", null);
            var s = v as string;
            if (s != null && s.Length > 0) libs.Add(s.Replace('/', '\\'));
        }
        foreach (var steam in libs.ToArray())
        {
            string vdf = Path.Combine(steam, @"steamapps\libraryfolders.vdf");
            if (!File.Exists(vdf)) continue;
            foreach (var line in File.ReadAllLines(vdf))
            {
                var t = line.Trim();
                if (!t.StartsWith("\"path\"")) continue;
                var parts = t.Split('"');
                if (parts.Length >= 4) libs.Add(parts[3].Replace(@"\\", @"\"));
            }
        }
        foreach (var l in libs)
        {
            string p = Path.Combine(l, @"steamapps\common\LORWIN");
            if (File.Exists(Path.Combine(p, "witn.exe"))) return p;
        }
        return null;
    }

    // ---------------- 編集データ ----------------
    class Edit { public char Kind; public string Rel, Key, OldHash, New; }

    static string TextHash(string s) { return Sha(Encoding.Unicode.GetBytes(s)).Substring(0, 32); }

    static string Esc(string s) { return s.Replace("\\", "\\\\").Replace("\t", "\\t").Replace("\n", "\\n").Replace("\r", "\\r"); }

    // 差し替えた元の訳の記録（ファイル \t レコード \t ハッシュ → 元の訳）
    static Dictionary<string, string> oldText = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
    static string OldKey(string rel, string key, string hash) { return rel + "\u0001" + key + "\u0001" + hash; }

    static void LoadOldText(string dir)
    {
        oldText.Clear();
        string p = Path.Combine(dir, OldTextName);
        if (!File.Exists(p)) return;
        foreach (var line in File.ReadAllLines(p, Encoding.UTF8))
        {
            var f = line.Split('\t');
            if (f.Length == 4) oldText[OldKey(f[0], Unesc(f[1]), f[2])] = Unesc(f[3]);
        }
    }

    static void SaveOldText(string dir)
    {
        var lines = oldText.OrderBy(kv => kv.Key, StringComparer.Ordinal).Select(kv =>
        {
            var k = kv.Key.Split('\u0001');
            return k[0] + "\t" + Esc(k[1]) + "\t" + k[2] + "\t" + Esc(kv.Value);
        });
        File.WriteAllLines(Path.Combine(dir, OldTextName), lines, new UTF8Encoding(false));
    }

    // 新しい訳（"<<ENGLISH>>" なら同じレコードの英語の文。フォントにない ’‘ は ' にする）
    static string Target(Edit e, string english)
    {
        if (e.New != EnglishMark) return e.New;
        if (english == null) return null;
        return english.Replace('\u2019', '\'').Replace('\u2018', '\'');
    }

    static string Unesc(string s)
    {
        var sb = new StringBuilder();
        for (int i = 0; i < s.Length; i++)
        {
            char c = s[i];
            if (c == '\\' && i + 1 < s.Length)
            {
                char n = s[++i];
                if (n == 'n') sb.Append('\n'); else if (n == 't') sb.Append('\t'); else if (n == 'r') sb.Append('\r'); else sb.Append(n);
            }
            else sb.Append(c);
        }
        return sb.ToString();
    }

    static Dictionary<string, List<Edit>> LoadEdits(string path)
    {
        var d = new Dictionary<string, List<Edit>>(StringComparer.OrdinalIgnoreCase);
        foreach (var line in File.ReadAllLines(path, Encoding.UTF8))
        {
            if (line.Length == 0 || line[0] == '#') continue;
            var f = line.Split('\t');
            if (f.Length != 5) throw new Exception("edits.tsv の形式が不正です: " + line);
            if (f[3].Length != 32) throw new Exception("edits.tsv の形式が不正です（元の訳のハッシュ）: " + f[2]);
            var e = new Edit { Kind = f[0][0], Rel = f[1], Key = Unesc(f[2]), OldHash = f[3].ToUpperInvariant(), New = Unesc(f[4]) };
            List<Edit> l;
            if (!d.TryGetValue(e.Rel, out l)) d[e.Rel] = l = new List<Edit>();
            l.Add(e);
        }
        return d;
    }

    // ---------------- 共通 ----------------
    static uint U32(byte[] d, int o) { return BitConverter.ToUInt32(d, o); }
    static void W32(byte[] d, int o, uint v) { var b = BitConverter.GetBytes(v); Buffer.BlockCopy(b, 0, d, o, 4); }

    static string ReadWide(byte[] d, int p, int limit)
    {
        int e = p;
        while (e + 1 < limit && !(d[e] == 0 && d[e + 1] == 0)) e += 2;
        return Encoding.Unicode.GetString(d, p, e - p);
    }

    static byte[] WideZ(string s)
    {
        var b = Encoding.Unicode.GetBytes(s);
        int n = b.Length + 2;
        int pad = (4 - n % 4) % 4;
        var r = new byte[n + pad];
        Buffer.BlockCopy(b, 0, r, 0, b.Length);
        return r;
    }

    static string Sha(byte[] d) { using (var h = SHA256.Create()) return BitConverter.ToString(h.ComputeHash(d)).Replace("-", ""); }

    static void WriteInPlace(string path, byte[] data)
    {
        // ハードリンクを保つため、ファイルを作り直さずに中身だけ書き換える
        var attr = File.GetAttributes(path);
        if ((attr & FileAttributes.ReadOnly) != 0) File.SetAttributes(path, attr & ~FileAttributes.ReadOnly);
        using (var fs = new FileStream(path, FileMode.Open, FileAccess.Write, FileShare.Read))
        {
            fs.SetLength(data.Length);
            fs.Position = 0;
            fs.Write(data, 0, data.Length);
        }
    }

    // ---------------- .sdf（ノード木形式） ----------------
    class Sdf
    {
        public byte[] D; public int Doff, Toff, N; public uint[] Vals;
        public Sdf(byte[] d)
        {
            D = d;
            if (d[0] != 'p' || d[1] != 'c') throw new Exception("sdf ヘッダー不正");
            Doff = (int)U32(d, 0x10);
            Toff = (int)U32(d, Doff + 8);
            int T = Doff + Toff;
            N = (d.Length - T) / 4;
            Vals = new uint[N];
            for (int i = 0; i < N; i++) Vals[i] = U32(d, T + 4 * i);
        }
        public string KeyStr(uint idx)
        {
            if (idx >= N) return null;
            long p = Doff + (long)Vals[idx];
            if (Vals[idx] < 0x40 || p + 9 > Doff + Toff) return null;
            for (int i = 0; i < 8; i++) if (D[p + i] != 0) return null;
            int s = (int)p + 8, e = s;
            while (e < Doff + Toff && D[e] != 0) { if (D[e] < 32 || D[e] > 126) return null; e++; }
            if (e == s) return null;
            return Encoding.ASCII.GetString(D, s, e - s);
        }
        public string Wide(uint idx)
        {
            if (Vals[idx] == 0) return "";   // 空欄（データ先頭の 0 を指す）
            long p = Doff + (long)Vals[idx];
            if (Vals[idx] < 0x40 || p >= Doff + Toff || (p & 1) != 0) return null;
            return ReadWide(D, (int)p, Doff + Toff);
        }
    }

    static readonly HashSet<string> Langs = new HashSet<string> { "English", "French", "German", "Italian", "Spanish", "Portuguese", "Russian", "Polish", "Korean", "Japanese", "Chinese" };

    // 日本語の葉ノード: レコードのパス、日本語の表の位置、同じレコードの英語の表の位置
    class Leaf { public string Path; public uint Ja; public long En = -1; }

    static List<Leaf> SdfJapaneseLeaves(Sdf s)
    {
        var res = new List<Leaf>();
        int lo = s.Doff + 0x14, hi = s.Doff + s.Toff;
        var stack = new Stack<KeyValuePair<int, string>>();
        stack.Push(new KeyValuePair<int, string>(lo, ""));
        var visited = new HashSet<int>();
        // 再帰順をそろえる必要はないが、パスの作り方は Python 側と同一にする
        while (stack.Count > 0)
        {
            var it = stack.Pop();
            int a = it.Key;
            if (!visited.Add(a)) continue;
            uint h = U32(s.D, a), t = U32(s.D, a + 4), v = U32(s.D, a + 8), c = U32(s.D, a + 12);
            if ((t & 0xff) != 1) continue;
            string key = (t & 0x1000) != 0 ? s.KeyStr(h) : null;
            string path = (it.Value.Length == 0 ? "" : it.Value + "/") + (key ?? ("#" + h.ToString("x8")));
            var ja = new List<uint>(); long en = -1;
            for (uint i = 0; i < c; i++)
            {
                int ca = a + (int)v + 16 * (int)i;
                if (ca < lo || ca >= hi) throw new Exception("ノードの範囲外参照");
                uint hh = U32(s.D, ca), tt = U32(s.D, ca + 4), vv = U32(s.D, ca + 8), cc = U32(s.D, ca + 12);
                if ((tt & 0x1000) != 0 && (tt & 0xff) == 0 && cc == 1)
                {
                    string k = s.KeyStr(hh);
                    if (k == "Japanese") ja.Add(vv);
                    else if (k == "English" && en < 0) en = vv;
                }
                stack.Push(new KeyValuePair<int, string>(ca, path));
            }
            foreach (var j in ja) res.Add(new Leaf { Path = path, Ja = j, En = en });
        }
        return res;
    }

    static Dictionary<string, List<Edit>> ByKey(List<Edit> edits)
    {
        var d = new Dictionary<string, List<Edit>>();
        foreach (var e in edits)
        {
            List<Edit> l;
            if (!d.TryGetValue(e.Key, out l)) d[e.Key] = l = new List<Edit>();
            l.Add(e);
        }
        return d;
    }

    // 1 つの文について、差し替え先の文を決める。null なら差し替えない。
    // forward: 現在の文のハッシュが元の訳と一致 → 新しい訳。reverse: 現在の文が新しい訳と一致 → 記録した元の訳。
    static string Decide(string rel, string key, string cur, string english, List<Edit> cands, bool reverse, ref int already, ref int missing)
    {
        if (cands == null) return null;
        string h = null;
        foreach (var e in cands)
        {
            string nt = Target(e, english);
            if (!reverse)
            {
                if (h == null) h = TextHash(cur);
                if (h == e.OldHash && nt != null)
                {
                    oldText[OldKey(rel, key, e.OldHash)] = cur;
                    return nt;
                }
            }
            else if (nt != null && cur == nt)
            {
                string o;
                if (oldText.TryGetValue(OldKey(rel, key, e.OldHash), out o)) return o;
                missing++;
                return null;
            }
        }
        foreach (var e in cands)
        {
            string nt = Target(e, english);
            if (!reverse ? (nt != null && cur == nt) : (TextHash(cur) == e.OldHash)) { already++; break; }
        }
        return null;
    }

    static byte[] PatchSdf(string rel, byte[] data, List<Edit> edits, bool reverse, out int applied, out int already, out int missing)
    {
        var s = new Sdf(data);
        var byKey = ByKey(edits);
        var leaves = SdfJapaneseLeaves(s);
        var block = new MemoryStream();
        var pos = new Dictionary<string, uint>();
        var changes = new List<KeyValuePair<uint, uint>>();
        applied = 0; already = 0; missing = 0;
        foreach (var lf in leaves)
        {
            List<Edit> cands;
            if (!byKey.TryGetValue(lf.Path, out cands)) continue;
            string cur = s.Wide(lf.Ja);
            if (cur == null) continue;
            string english = lf.En >= 0 ? s.Wide((uint)lf.En) : null;
            string nt = Decide(rel, lf.Path, cur, english, cands, reverse, ref already, ref missing);
            if (nt == null) continue;
            uint off;
            if (nt.Length == 0)
                off = 0;                      // 空欄（データ先頭の 0 を指す。元の形と同じ）
            else if (english != null && nt == english && s.Vals[lf.En] >= 0x40)
                off = s.Vals[lf.En];          // 英語の文をそのまま指す（文字列は追加しない）
            else if (!pos.TryGetValue(nt, out off))
            {
                off = (uint)(s.Toff + block.Length);
                var b = WideZ(nt);
                block.Write(b, 0, b.Length);
                pos[nt] = off;
            }
            changes.Add(new KeyValuePair<uint, uint>(lf.Ja, off));
            applied++;
        }
        if (changes.Count == 0) return null;
        int add = (int)block.Length;
        int T = s.Doff + s.Toff;
        var outp = new byte[data.Length + add];
        Buffer.BlockCopy(data, 0, outp, 0, T);
        block.Position = 0; block.Read(outp, T, add);
        Buffer.BlockCopy(data, T, outp, T + add, data.Length - T);
        int nT = T + add;
        foreach (var ch in changes)
        {
            uint idx = ch.Key; uint old = s.Vals[idx];
            W32(outp, nT + 4 * (int)idx, ch.Value);
            // 隣の未参照の重複スロットも同じ値にそろえる（元の並びに合わせる）
            if (idx + 1 < s.N && s.Vals[idx + 1] == old && !IsReferenced(s, idx + 1)) W32(outp, nT + 4 * (int)(idx + 1), ch.Value);
        }
        W32(outp, 0x08, U32(data, 0x08) + (uint)add);           // データ部サイズ
        W32(outp, s.Doff + 8, (uint)(s.Toff + add));             // 表の位置
        return outp;
    }

    static Dictionary<Sdf, HashSet<uint>> refCache = new Dictionary<Sdf, HashSet<uint>>();
    static bool IsReferenced(Sdf s, uint idx)
    {
        HashSet<uint> set;
        if (!refCache.TryGetValue(s, out set))
        {
            set = new HashSet<uint>();
            int lo = s.Doff + 0x14;
            var st = new Stack<int>(); st.Push(lo); var vis = new HashSet<int>();
            while (st.Count > 0)
            {
                int a = st.Pop(); if (!vis.Add(a)) continue;
                uint h = U32(s.D, a), t = U32(s.D, a + 4), v = U32(s.D, a + 8), c = U32(s.D, a + 12);
                if ((t & 0x1000) != 0) set.Add(h);
                if ((t & 0xff) == 1) { for (uint i = 0; i < c; i++) st.Push(a + (int)v + 16 * (int)i); }
                else for (uint i = 0; i < c; i++) set.Add(v + i);
            }
            refCache[s] = set;
        }
        return set.Contains(idx);
    }

    // ---------------- .stf（表形式） ----------------
    static byte[] PatchStf(string rel, byte[] data, List<Edit> edits, bool reverse, out int applied, out int already, out int missing)
    {
        const int B = 0x80;
        var byKey = ByKey(edits);
        uint tp = U32(data, B);
        int h = B + (int)tp;
        uint ep = U32(data, h + 0x20), ec = U32(data, h + 0x28);
        var block = new MemoryStream();
        int baseLen = data.Length;
        int padStart = (4 - baseLen % 4) % 4;
        block.Write(new byte[padStart], 0, padStart);
        var pos = new Dictionary<string, uint>();
        var changes = new List<Tuple<int, uint, uint>>();
        applied = 0; already = 0; missing = 0;
        for (int i = 0; i < ec; i++)
        {
            int eo = B + (int)ep + 16 * i;
            uint rp = U32(data, eo), rc = U32(data, eo + 8);
            if (rc < 2) continue;
            int f0 = B + (int)rp, f1 = f0 + 16;
            uint kp = U32(data, f0), kl = U32(data, f0 + 8);
            uint tp2 = U32(data, f1), tl = U32(data, f1 + 8);
            string key = Encoding.ASCII.GetString(data, B + (int)kp, (int)kl).TrimEnd('\0');
            List<Edit> cands;
            if (!byKey.TryGetValue(key, out cands)) continue;
            string cur = tl >= 2 ? Encoding.Unicode.GetString(data, B + (int)tp2, (int)tl - 2) : "";
            string nt = Decide(rel, key, cur, null, cands, reverse, ref already, ref missing);
            if (nt != null)
            {
                uint off;
                if (!pos.TryGetValue(nt, out off))
                {
                    off = (uint)(baseLen - B + block.Length);
                    var raw = Encoding.Unicode.GetBytes(nt);
                    var b = WideZ(nt);
                    block.Write(b, 0, b.Length);
                    pos[nt] = off;
                }
                changes.Add(Tuple.Create(f1, off, (uint)(Encoding.Unicode.GetByteCount(nt) + 2)));
                applied++;
            }
        }
        if (changes.Count == 0) return null;
        var outp = new byte[baseLen + block.Length];
        Buffer.BlockCopy(data, 0, outp, 0, baseLen);
        block.Position = 0; block.Read(outp, baseLen, (int)block.Length);
        foreach (var c in changes) { W32(outp, c.Item1, c.Item2); W32(outp, c.Item1 + 8, c.Item3); }
        W32(outp, 0x08, (uint)(outp.Length - B));
        return outp;
    }

    // ---------------- 適用・復元 ----------------
    class Rec { public string Rel, OrigSha, PatchedSha; }

    static Dictionary<string, Rec> LoadManifest(string dir)
    {
        var m = new Dictionary<string, Rec>(StringComparer.OrdinalIgnoreCase);
        string p = Path.Combine(dir, ManifestName);
        if (!File.Exists(p)) return m;
        foreach (var line in File.ReadAllLines(p, Encoding.UTF8))
        {
            var f = line.Split('\t');
            if (f.Length == 3) m[f[0]] = new Rec { Rel = f[0], OrigSha = f[1], PatchedSha = f[2] };
        }
        return m;
    }

    static void SaveManifest(string dir, Dictionary<string, Rec> m)
    {
        File.WriteAllLines(Path.Combine(dir, ManifestName), m.Values.OrderBy(r => r.Rel).Select(r => r.Rel + "\t" + r.OrigSha + "\t" + r.PatchedSha), new UTF8Encoding(false));
    }

    static byte[] Patch(string rel, byte[] data, List<Edit> edits, bool reverse, out int applied, out int already, out int missing)
    {
        if (rel.EndsWith(".stf", StringComparison.OrdinalIgnoreCase)) return PatchStf(rel, data, edits, reverse, out applied, out already, out missing);
        return PatchSdf(rel, data, edits, reverse, out applied, out already, out missing);
    }

    static int Install(string game, string editsPath)
    {
        var edits = LoadEdits(editsPath);
        string bdir = Path.Combine(game, BackupDirName);
        Directory.CreateDirectory(bdir);
        var man = LoadManifest(bdir);
        LoadOldText(bdir);
        int files = 0, total = 0, skipped = 0, missing = 0;
        foreach (var kv in edits.OrderBy(k => k.Key))
        {
            string path = Path.Combine(game, kv.Key);
            if (!File.Exists(path)) { missing++; continue; }
            var data = File.ReadAllBytes(path);
            int applied, already, miss;
            var outp = Patch(kv.Key, data, kv.Value, false, out applied, out already, out miss);
            if (outp == null) { if (already > 0) skipped++; continue; }
            string bpath = Path.Combine(bdir, kv.Key);
            Rec r;
            bool haveBackup = man.TryGetValue(kv.Key, out r) && File.Exists(bpath);
            if (!haveBackup || Sha(data) != r.PatchedSha)
            {
                // 初回、またはゲーム側のファイルが更新された（MOD の再配置など）→ 現在の状態を元として控える
                if (!haveBackup || already == 0)
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(bpath));
                    File.WriteAllBytes(bpath, data);
                    r = new Rec { Rel = kv.Key, OrigSha = Sha(data) };
                }
            }
            WriteInPlace(path, outp);
            r.PatchedSha = Sha(outp);
            man[kv.Key] = r;
            SaveManifest(bdir, man);   // 途中で失敗しても控えの記録が残るよう、1 ファイルごとに保存
            SaveOldText(bdir);
            files++; total += applied;
        }
        SaveManifest(bdir, man);
        SaveOldText(bdir);
        Console.WriteLine(string.Format("適用しました: {0} ファイル、{1} 箇所（適用済みでスキップ {2} ファイル、見つからないファイル {3}）", files, total, skipped, missing));
        Console.WriteLine("元のファイルは " + bdir + " に控えています。");
        return 0;
    }

    static int Uninstall(string game, string editsPath)
    {
        var edits = LoadEdits(editsPath);
        string bdir = Path.Combine(game, BackupDirName);
        var man = LoadManifest(bdir);
        LoadOldText(bdir);
        int restored = 0, reversed = 0, unknown = 0;
        foreach (var kv in edits.OrderBy(k => k.Key))
        {
            string path = Path.Combine(game, kv.Key);
            if (!File.Exists(path)) continue;
            var data = File.ReadAllBytes(path);
            Rec r; string bpath = Path.Combine(bdir, kv.Key);
            if (man.TryGetValue(kv.Key, out r) && File.Exists(bpath) && Sha(data) == r.PatchedSha)
            {
                var orig = File.ReadAllBytes(bpath);
                if (Sha(orig) == r.OrigSha) { WriteInPlace(path, orig); restored++; continue; }
            }
            // 控えと一致しない（MOD の更新などでファイルが変わった）場合は、訳文だけを元に戻す
            int applied, already, miss;
            var outp = Patch(kv.Key, data, kv.Value, true, out applied, out already, out miss);
            unknown += miss;
            if (outp != null) { WriteInPlace(path, outp); reversed++; }
        }
        if (Directory.Exists(bdir)) Directory.Delete(bdir, true);
        Console.WriteLine(string.Format("元に戻しました: 控えから復元 {0} ファイル、訳文のみ戻した {1} ファイル", restored, reversed));
        if (unknown > 0)
        {
            Console.WriteLine(string.Format("控え（{0}）がないため、{1} 箇所は元の訳に戻せませんでした。", BackupDirName, unknown));
            Console.WriteLine("Steam の「ゲームファイルの整合性を確認」で元に戻してください。");
        }
        return 0;
    }

    static int Status(string game, string editsPath)
    {
        var edits = LoadEdits(editsPath);
        int pend = 0, done = 0;
        foreach (var kv in edits)
        {
            string path = Path.Combine(game, kv.Key);
            if (!File.Exists(path)) continue;
            int applied, already, miss;
            Patch(kv.Key, File.ReadAllBytes(path), kv.Value, false, out applied, out already, out miss);
            pend += applied; done += already;
        }
        Console.WriteLine(string.Format("適用済み {0} 箇所、未適用 {1} 箇所", done, pend));
        return 0;
    }
}
