# hyprnerd

[![CI](https://github.com/hama6767/hyprnerd/actions/workflows/ci.yml/badge.svg)](https://github.com/hama6767/hyprnerd/actions/workflows/ci.yml)

JaKooLit v2.3.17 の見た目を Hyprland 0.57.x の Lua 設定へ移植した dotfiles です（Ubuntu 24.04 / 26.04・Arch Linux x86_64 向け）。壁紙・テーマ・フォントを同梱し、外部ツールのバージョンとハッシュを `dependencies.lock.json` で固定しています。

> ArchにはHyprland本体から導入するスクリプトを用意しています。Ubuntuは既存の **Hyprland 0.57.x / Quickshell 0.3.2** 環境に適用してください。

![Desktop preview — previous Waybar layout](docs/preview.png)
![Desktop demo](docs/demo.gif)

## ArchにHyprlandから導入する

既に起動できるArch Linux x86_64と、sudoを使える通常ユーザーが対象です（ディスク分割やArch自体の導入は行いません）。通常ユーザーで実行します。

```bash
git clone https://github.com/hama6767/hyprnerd.git
cd hyprnerd
python3 setup-desktop.py --check
python3 setup-desktop.py --apply --enable-login
```

公式パッケージからHyprland、Quickshell、PipeWire、通知、Dock、フォント、日本語入力などを導入し、固定SHA-256を検証したWallust・wlogoutのソースをユーザー権限でビルドします。続いて基本道具・LazyVimとデスクトップ設定をバックアップ付きで適用し、SDDMの背景を黒にします。`pacman -Syu` によるOS全体の更新を含みます。GPU固有のドライバーはホスト側で用意してください。

`--enable-login` は次回起動用のSDDM有効化です。実行中のログイン画面は再起動せず、他のディスプレイマネージャーが有効な場合は変更前に停止します。既存のログイン管理を維持する場合はこのオプションを省略してください。ネットワーク接続は既存サービスを維持します。

Ubuntuの新規Hyprland導入はこのスクリプトの対象外です。Ubuntu 26.04の[公式Hyprlandパッケージ](https://packages.ubuntu.com/resolute/hyprland)は0.53系で、このLua設定が必要とする0.57系とは互換性がありません。既存のHyprland 0.57.x / Quickshell 0.3.2環境には下記の `install.py` を使えます。

## Quickshellバー

黒・水色の配色、透過、アニメーション、全モニター連動のワークスペースを維持したQuickshellです。バー・Dock・一覧・設定・OSDを一つのプロセスへ統合しました。

- **アプリ検索**: `Super+D`。入力してEnter、上下キーで選択。X11版Rofiに依存しません。
- **Dock**: 各画面の下端で表示、離れると収納。左クリックで起動／切替、中クリックで新規起動、右クリックでピン留めを切り替えます。
- **ワークスペース**: `Super+A` または `Super+Alt+B`。ウィンドウのプレビューを別の画面・ワークスペース欄へドラッグして移動できます。
- **接続**: パネル内でWi-Fiの接続・パスワード入力とBluetoothの登録・PIN確認・接続を操作できます。有線・VPN・802.1Xは既存の接続エディタを開きます。
- **天気**: 現在の天気と5日予報。初期地点はTallinn、都市は天気パネルから変更できます。Open-Meteoを20分ごとに取得し、オフラインでは最終取得値を表示します。
- **バッテリー**: `CMB1`を含む機種を自動検出。残量・健全度・充電上限を表示し、電源接続時はbalanced、バッテリー時はpower-saverへ自動切替します。設定画面から無効化・変更できます。
- **発表モード**: クイック操作の「発表」で、黒い壁紙・通知停止・タイトル／プレビュー非表示をまとめて切り替えます。解除時は元の壁紙と通知状態へ戻します。
- **音量・明るさ**: キー操作とパネル操作で共通のOSDを表示します。
- **設定**: バーの高さ・密度・表示項目、Dockのサイズ、画面別の表示を変更できます。設定は `~/.config/hyprnerd/settings.json` に保存します。
- **ワークスペース・レイアウト**: 設定画面で「全モニター連動／モニターごと」と「タイル／スクロール」を切り替えます。スクロール型はHyprland 0.57標準のレイアウトを使い、追加プラグインは不要です。`Super+H/L` または左右キーで隣の列へ移動します。選択は再ログイン後も保持されます。モニターごとのモードでは、各バーにその画面のワークスペースとアプリだけを表示し、空のワークスペースも区別します。

`Super+Ctrl+B` はクイック操作、`Super+Ctrl+Alt+B` はバーの表示切替です。装飾的な説明文は置かず、必要なボタン名・状態を表示します。短いツールチップは入力を遮りません。

`ShellStartup.sh` が起動を管理します。新しいバーの起動確認後にWaybarを停止します。Waybarの配色ファイルと起動失敗時の予備設定は保持し、旧Dock管理プログラムと重複した概要画面は統合しました。

### 作業セット

アプリ一覧の「作業セット」、または `hyprnerd profiles` を開き、「現在の配置を保存」で登録します。「起動・配置」で既存ウィンドウを再利用し、不足するアプリを起動して、保存したモニターとワークスペースへ移動します。自由配置の位置・サイズも復元します。

モニターは機種・シリアル・接続名で照合し、未接続なら選択中の画面を使います。編集画面でアプリ、モニター、ワークスペース、タイル／自由配置を変更できます。起動元を特定できないアプリは編集画面で指定してください。

保存先は `~/.local/state/hyprnerd/worksets/`。ウィンドウ名・URL・実行中プロセスの引数は保存しません。ブラウザーのタブや端末内の作業内容は各アプリに任せます。削除したセットは同ディレクトリの `trash/` に残します。

### 更新・バックアップ

```bash
hyprnerd doctor        # 導入状況・Qt互換性を確認
hyprnerd backup        # 現在の設定と作業セットを保存
hyprnerd update        # mainのCIを通過したリビジョンだけを適用
hyprnerd backups       # バックアップ一覧
hyprnerd rollback      # 直前のバックアップへ復元（ID指定も可）
hyprnerd repair-shell  # ArchでQt更新後のQuickshellを再ビルド
```

更新時は壁紙・生成済みの配色・端末固有の設定を保護し、変更対象に手元の編集があれば書込み前に停止します。適用前のバックアップは `~/.local/state/hyprnerd/updates/` に保存し、設定検証またはバー起動に失敗した場合は自動復元します。復元時も更新後の手動編集を上書きしません。公開CIの参照にGitHubトークンは不要です。

ArchのQuickshellはQtのパッチ版が変わった場合も再ビルドが必要です。`setup-desktop.py` と `repair-shell` は固定ハッシュのソースを使い、起動確認後に切り替えます。Ubuntuでは既存のQt／Quickshellバンドルを組として維持します。

### GitHub SSH

```bash
hyprnerd ssh
# インストール前なら: python3 scripts/setup-github-ssh.py
```

各端末でパスフレーズ付きEd25519鍵を作り、公開鍵だけをGitHub CLIで登録します。初回のパスフレーズ入力とGitHub認証後は自動で進みます。既存の鍵・SSH設定を保持し、GitHubの公開ホスト鍵を固定して照合します。秘密鍵やトークンをリポジトリやGitHub Secretsへ保存しません。

秘密鍵は `~/.ssh/id_ed25519_hyprnerd`。SSH agentはユーザーサービスとして起動し、鍵を8時間保持します。再ログインなどで鍵が未読込なら `hyprnerd ssh --activate` で読み込めます。

### 充電上限

対応機種では、次を一度実行すると設定画面から60／80／100%を選べます。変更時はpolkit認証を使用し、専用ヘルパーはバッテリーの上限値だけを変更します。設定値は再起動後も復元されます。非対応機種には操作を表示しません。

```bash
sudo python3 scripts/configure-power.py --apply
```

ログイン画面だけを黒にするには次を実行します。SDDMのテーマ、ログイン方式、セッション選択を維持し、変更ファイルを `/var/lib/hyprnerd/login-backups/` に退避します。背景は次回ログイン画面から有効です。

```bash
python3 scripts/configure-login.py --check
sudo python3 scripts/configure-login.py --apply
```

## 既存Hyprlandへのセットアップ

```bash
git clone https://github.com/hama6767/hyprnerd.git && cd hyprnerd
```

### 1. 基本ツール・日本語入力の導入（任意）

```bash
python3 bootstrap.py --check
python3 bootstrap.py --apply
python3 scripts/check-foundation.py
```

- **導入対象**: Neovim 0.12.6（LazyVim）, lazygit 0.66.3, LazyDon 0.1.4, Atuin 18.25.1, superfile (`spf`) 1.6.1, tree-sitter, ripgrep, fd, Fcitx5 + Mozc, 日本語フォント、GitHub CLI、OpenSSH
- バイナリは `~/.local/opt/hyprnerd-tools/` に配置し、`~/.local/bin/` へリンクします（`EDITOR`/`VISUAL` は `nvim`、`spf` 終了時は移動先へ `cd`）。
- パッケージ導入に `sudo` を使用します（Arch は `pacman -Syu`）。不要な場合は `--skip-packages` を付けてください。
- その他のオプション: `--skip-plugins`（Neovim プラグイン取得を延期）、`--no-session`（Fcitx5 を自動起動しない）。
- 既存の設定・Atuin DB は `~/.local/state/hyprnerd/bootstrap-backups/<日時>/` に退避し、既存の LazyVim 独自設定や Atuin 履歴は維持します。反映にはシェル再起動か `source ~/.config/shell/hyprnerd-tools.sh` が必要です。
- LazyVim の管理対象プラグインは再導入時も検証済みの固定版へ揃えます。独自の Lua 設定と追加プラグインの固定版は保持し、更新前の `lazy-lock.json` はバックアップします。
- Tree-sitter の解析器はプラグイン更新後に同期完了まで待機します。同じ版は再ビルドせず、古い版や更新情報が欠けた解析器だけを修復します。

### 2. デスクトップ設定の適用

Hyprland セッション上から実行します（`sudo` 不要）。

```bash
# 任意: 公式 Kitty（x86_64） / Ubuntu 24.04 向け Qt5/Qt6 プラグインをユーザー領域へ導入
python3 scripts/install-kitty.py
python3 scripts/install-qt-plugins.py

# 汎用 PC（既存の入力・モニター設定を引き継ぐ）
python3 install.py --profile generic --check
python3 install.py --profile generic --apply

# 専用機（NVIDIA / ee,us / HDMI-A-1）※別 PC では使用しない
python3 install.py --profile ubuntu-desktop --check
python3 install.py --profile ubuntu-desktop --apply
```

- `--check` は差分表示のみ。`--apply` は `~/.local/state/kool-dotfiles/backups/<日時>/` へ退避後、構文検証して即時反映します。
- `generic` で既存設定の形式が合わない場合は、先に `home/.config/hypr/UserConfigs/user_settings.lua` と `monitors.lua` を編集してください。

### 復元

適用時に表示される `BACKUP:` パスを指定して元に戻せます。

```bash
python3 install.py --restore ~/.local/state/kool-dotfiles/backups/<日時> --check
python3 install.py --restore ~/.local/state/kool-dotfiles/backups/<日時>
```

### 旧 Hyprland からの移行（Arch）

稼働中の旧セッションへ Lua 設定を読み込ませず、次回ログインから切り替えます。

```bash
python3 scripts/prepare-legacy-session.py --apply
python3 install.py --profile arch-laptop --apply --no-reload --keep-legacy-session
```

`arch-laptop` は参照機（Intel / eDP-1 / Estonian キーボード）用です。別 PC では `generic` を指定してください。旧設定は `~/.local/state/hyprnerd/legacy-sessions/` に退避されます（カーネル更新後は再起動が必要）。

## 主な操作

| 操作 | キー／マウス |
|---|---|
| ターミナルを開く | `Super+Enter` |
| ウィンドウ／空モニターのフォーカス移動 | `Super+←/→/↑/↓` / `Super+H/J/K/L` |
| ウィンドウ移動（画面端で隣モニターへ） | `Super+Shift+←/→/↑/↓` |
| ウィンドウのリサイズ | `Super+Alt+←/→/↑/↓` |
| タイル／自由配置の全体切替 | `Super+Alt+Space` / バーの `Tile`・`Window` |
| 現在のウィンドウのみ浮動切替 | `Super+Space` |
| マウスで移動／リサイズ | `Super+左ドラッグ` / `Super+右ドラッグ` |
| 前／次のワークスペース（全モニター連動） | `Super+Ctrl+←/→`, `Super+Shift+Tab` / `Super+Tab`, バー中央スクロール |
| 番号でワークスペース切替（1〜10） | `Super+1…0` |
| ワークスペースへ移動（追従／移動のみ） | `Super+Shift+1…0` / `Super+Ctrl+1…0` |
| 前／次のワークスペースへ移動（追従） | `Super+Shift+[` / `Super+Shift+]` |
| ワークスペースを追加 | `Super+Ctrl+N` / バー中央の `+` |
| ワークスペース一覧から選択／移動 | バー中央の番号を左／右クリック |
| モニター配置の編集 | `Super+Alt+D` / `nwg-displays` |
| 日本語入力切替 | `Ctrl+Space` |
| Dock の有効／無効切替 | `Ctrl+Alt+D`（画面下端中央で自動表示） |
| 現在の壁紙と黒背景を切替（画面別に保持、選び直した壁紙も反映） | `Super+Shift+M` |
| ウィンドウを閉じる | `Super+Q` |
| クイック操作 / 全ワークスペース・アプリ一覧 | `Super+Ctrl+B` / `Super+Alt+B` |
| バーの表示切替 | `Super+Ctrl+Alt+B` |
| ヘルプ／全キーバインド検索 | `Super+Shift+H` / `Super+Shift+K` |

- **ブラウザー終了確認**: Firefox / Chromium 系は 1 回目の `Super+Q` で確認を表示し、4 秒以内にもう一度押すと閉じます。
- **フォーカス挙動**: マウス移動だけではフォーカスが移りません（クリックで切替）。キーボード移動時はカーソルも追従します。
- **上部バー**: 中央にモニターラベル（`A / B / C`）とワークスペース別のアプリアイコンを表示します。
- **モニター設定**: `nwg-displays` で Apply すると構成ごとに保存され、既存の `monitors.lua` は `.before-nwg-<日時>` へ退避されます。

## 依存関係

- **必須**: Hyprland `0.57.x`, Python 3（標準ライブラリ、Bluetooth認証のみPyGObject）, Kitty（`0.51.1` 検証済）, Quickshell `0.3.2`, Rofi, SwayNotificationCenter, `jq`, `gsettings`, `fontconfig`, `awww`, Kvantum（Qt5/Qt6）
  - Ubuntu で `install-qt-plugins.py` を使う場合は Qt5.15 / Qt6.4, QtSvg, KF5WindowSystem, Qt5X11Extras が必要です。
- **任意**: `wallust`, `fastfetch`, `hyprlock`, `grim`, `slurp`, `cliphist` など（全パッケージ一覧: `docs/installed-packages.tsv`）。

## 構成

```text
home/               dotfiles 本体・壁紙・フォント・テーマ・アイコン
foundation/         LazyVim 最小構成・日本語入力の初期設定
bootstrap.py        基本ツール・Atuin・Mozc の導入
setup-desktop.py    ArchのHyprland本体・依存・SDDMの導入
hosts/              ホスト固有設定（NVIDIA 環境変数など）
reference-palette/  参照壁紙一致時に使う固定配色
scripts/            導入・検証・CI・パッケージング用スクリプト
```

<details>
<summary>見た目・テーマ設定の詳細</summary>

| 項目 | 値 |
|---|---|
| 壁紙 | `wall_anime_4K.png`（ハッシュ一致時は固定配色、変更時は Wallust 生成） |
| バー・Dock | 上部 Quickshell 38px / 下部Quickshell Dock（サイズ変更可） |
| 基本色 | 背景 `#191919` / 文字 `#FCF6F3` / 枠 `#72C8C8` / 非アクティブ `#18615F` / バーのアクセント `#72C8C8` |
| ウィンドウ | 枠 2px / 角丸 10px / gaps in 6px・out 8px / blur 6×2 / shadow 3・power 1 |
| 透過率 | 共通 `1.0 / 0.9`・Firefox `0.9 / 0.7`・Kitty `0.8 / 0.7`（背景 `0.9`） |
| フォント | Kitty: Noto Sans Mono 12pt / バー・Rofi: JetBrainsMono Nerd Font |
| GTK / Qt | Kali-Dark + Flat-Remix-Blue-Dark / Kvantum `catppuccin-mocha-blue` + Fira Code |

詳細ルールは `home/.config/hypr/UserConfigs/user_window_rules.lua` および `user_desktop.lua` を参照してください。

</details>

## 検証・リリース

Ubuntu 24.04 / 26.04とArchで基本道具・LazyVim・Mozcを導入して検証します。ArchのデスクトップCIは通常ユーザーで完全セットアップし、Quickshellのパネル・複数画面・画面増減をヘッドレスWaylandで検証します。

GitHub ActionsのSummaryに、日本語のテスト項目と実際の成功・失敗・未実行を表示します。Ubuntu 24.04／26.04、Archをそれぞれ検証します。

Push / PRごとに短時間の構文・ハッシュ・適用／復元テストを実行します。基本道具の導入は関連ファイルの変更時だけ、デスクトップの画面テストは設定の変更時に実行します。手動実行とタグは全項目を検証します。Quickshell・Wallust・wlogoutのビルド結果は、システムパッケージ版・固定ソース・ビルド手順が一致する場合だけ再利用し、画面テストに失敗しても成功済みのビルドは保持します。設定のみの変更では基本道具の再導入を省きます。`v*` タグの push で GitHub Release を自動作成します。

```bash
python3 scripts/validate.py               # 実環境チェック（docs/validation.json）
python3 scripts/ci.py                     # 構文・資産・Lua統合テスト
python3 scripts/test-ja.py                # Pythonテストと日本語一覧
python3 scripts/check-shell.py            # Quickshell / Sway / PipeWireのUIテスト（通常ユーザー）
python3 -m unittest discover -s tests -v  # ユニットテスト
python3 scripts/package.py --version 0.2.0
```

## ライセンス・出典

- **コード・設定**: GPL-3.0-or-later（`LICENSE`）。ベース: [LinuxBeginnings/Hyprland-Dots](https://github.com/LinuxBeginnings/Hyprland-Dots/tree/170b69b846b1cd92ebc6d81c17393e17bed8d416)（v2.3.28.3） / [JaKooLit/Hyprland-Dots](https://github.com/JaKooLit/Hyprland-Dots)
- **サードパーティ資材**: 各フォント・テーマ・壁紙は元のライセンスに従います（`THIRD_PARTY.md`, `licenses/`）。
