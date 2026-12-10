# War in the North 日本語修正補完パッチ（非公式）

PC 版「The Lord of the Rings: War in the North」（Steam 版 Legacy Edition）の日本語訳を直す非公式パッチです。ゲームに収録されている日本語訳の誤訳・誤字・不自然な文・表記揺れ・話し手に合わない口調を直し、訳が入っていなかった箇所を日本語にします。

- ダウンロード: [Releases](https://github.com/I-love-rings/WarInTheNorth-JP/releases) の `WarInTheNorth_JPFix_v*.zip`
- 利用者向けの説明: [docs/README_dist.txt](docs/README_dist.txt)（配布 zip の README.txt）
- 日本語表示を有効にするには、先に有志の日本語化パッチ（[TLOTR WITN Legacy Edition Japanese_Patcher_AUTO.7z](https://uu.getuploader.com/0_0_0_1/download/378)）を当ててください。このパッチはテキストデータだけを書き換え、`witn.exe` には手を加えません。
- MOD「Angmir's Services」の有無どちらでも使えます（MOD ありは 2,311 か所、なしは 2,203 か所を書き換えます）。
- フォントは変更しません。

## 内容（v1.0.0）

ゲームの日本語訳の全文（字幕・掛け声・UI・クエスト・アイテム・スキル説明）を英語原文と 1 行ずつ突き合わせ、明らかな誤りだけを直しました。同じ文が複数の場所で使われている場合を 1 件と数えて、計 1,498 件です。

- 誤訳 604 件（意味の取り違え、主語・否定・数値の誤り、抜け。例: Lord Elrond が「エルロンド王」になっていた、Might of the Dúnedain が「エダインの力」になっていた）
- 誤字・脱字 80 件
- 不自然な文 102 件
- 表記揺れ 150 件（例: アウレの天／アウレの贈り物 → アウレの賜物、意志力 → 意志）
- 口調 138 件（例: アンドリエルの行に男性的な常体が混ざっていた、ファリンの一人称が行ごとに違った、プレイヤーの選択肢で「お前」と呼びかけていた）
- 未翻訳 10 件
- 表示できない記号 414 件（フォントにない全角の `：＋＝（）／－％` などを半角に。全角のままだと表示されずに消える）

訳の好みによる書き換えはしていません。固有名詞はゲーム内の既存訳の表記に合わせています（瀬田貞二／田中明子訳と違う「ストライダー」「レンジャー」「ナズグル」なども、ゲーム内で揃っていればそのまま）。ガンダルフの一人称は、既存訳で「私」と「わし」が割れていたので「わし」に揃えました。方針は [docs/校正ガイド.md](docs/校正ガイド.md) にあります。

## しくみ

- ゲームの文章は、多言語の `.sdf`（ノードの木）と `.stf`（表）に入っています。日本語の値だけを差し替えます。
- 新しい訳の文字列（UTF-16）をデータの末尾に追加し、日本語の参照だけを付け替えます。英語などほかの言語には触れません。
- ファイルは作り直さず、中身をその場で書き換えます。Vortex がハードリンクで配置した MOD のファイルも、リンクを保ったまま書き換わります。
- 編集データ [installer/edits.tsv](installer/edits.tsv) の 1 行には、ファイル・レコード・元の訳のハッシュ・新しい訳が入っています。
  - **元の訳の文や英語原文は入っていません。** 元の訳は、UTF-16LE の SHA-256 の先頭 32 桁だけで照合します。
  - 利用規約（EULA）は日本語版がなく仮の文字列だったので、英語の原文を表示するようにしました。この行の新しい訳は `<<ENGLISH>>` で、適用時にお手元のゲームのファイルにある英語の文を使います。フォントにない ’ ‘ は ' に置き換えます。
- 適用ツールは [installer/WitNJPFix.cs](installer/WitNJPFix.cs) です。.NET Framework 4 の csc でビルドします。
  - Steam のライブラリからゲームを探します。
  - 元のファイルと、差し替えた元の訳（`old_text.tsv`）をゲームフォルダの `WitNJPFix_backup` に控えます。アンインストールでは、控えたファイルに戻します。
  - 控えた後にファイルが変わっていた場合（MOD の再配置など）は、記録した元の訳を使って文だけを戻します。

## フォルダ構成

```
installer/WitNJPFix.cs     適用ツール（WitNJPFix.exe）
installer/edits.tsv        編集データ（元の訳はハッシュのみ）
installer/*.bat            適用・アンインストール用（UTF-8、CRLF）
docs/README_dist.txt       配布 zip の README.txt
docs/release_notes.md      Release の説明
docs/校正ガイド.md          校正の方針と、判断済みの表記・口調
tools/sdflib.py, stflib.py .sdf / .stf の読み取り
tools/merge.py             校正結果と仕上げの置換を統合し、work/build/edits.tsv と変更箇所リストを作る
tools/make_public_edits.py work/build/edits.tsv から公開用の installer/edits.tsv を作る
tools/verify_patch.py      日本語だけが edits どおりに変わったか検証する
tools/test_installer.py    複製で適用と復元を試す（MOD あり／なし、控えなし、旧版から）
tools/build_exe.py         適用ツールをビルドする
tools/make_release.py      配布用フォルダと zip を作る
work/                      作業用（ゲームのデータ・控え・英語原文・元の訳を含むので公開しない）
```

## 手順

`work/` には次のものを置きます。
- 抽出した文の一覧と校正結果
- `work/original_backup`: **パッチを当てていない**ゲームのファイル

```powershell
python tools\merge.py
python tools\make_public_edits.py
python tools\build_exe.py
python tools\test_installer.py
python tools\make_release.py --version 1.0.0
```

Release には `dist\WarInTheNorth_JPFix_v1.0.0.zip` を添付します。

## ライセンス

- 適用ツール・スクリプト: MIT License（[LICENSE](LICENSE)）
- 「The Lord of the Rings: War in the North」の権利は各権利者に帰属します。本パッチは開発元・販売元とは無関係です。
