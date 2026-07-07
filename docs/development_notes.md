# 開発備忘録と個別環境コマンド集

このファイルは、本プロジェクトの開発環境における個別の接続コマンド、トラブルシューティング、および確認済みの各種パラメータをまとめた開発用メモです。

## 個別環境向けコマンド集

### Windows から Raspberry Pi への接続とファイル転送
ホスト名解決（altair.local）が利用できない、あるいは IP アドレスで直接接続したい場合に使用します。

* SSH 接続
```powershell
ssh altair@10.144.192.208
```
パスワード: altair

* C++ パッケージの転送（PowerShell から直接実行）
```powershell
scp -r C:\Users\106no\Documents\GitHub\underwater_drone\navigator_ros2_bridge_cpp altair@10.144.192.208:~/ros2_ws/src/
```

* Web UI 用ソースコードのローカル格納先
`C:\Users\106no\Documents\GitHub\underwater_drone\web_ui`

---

## トラブルシューティングコマンド集

### ROS 2 起動時に共有ライブラリ（.so）が見つからないエラー

* エラーメッセージの例
"error while loading shared libraries: libbluerobotics_navigator.so: cannot open shared object file: No such file or directory"

* 对処方法 1（恒久対応）
共有ライブラリをシステムの共通ディレクトリにコピーして認識させます。
```bash
sudo cp /home/altair/navigator-lib/target/debug/libbluerobotics_navigator.so /usr/local/lib/
sudo ldconfig
```

* 对処方法 2（一時対応）
環境変数に対象ディレクトリを指定して起動します。
```bash
export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:/home/altair/navigator-lib/target/debug
ros2 launch navigator_ros2_bridge_cpp bridge.launch.py
```

### ROS 2 のトピックが PC/WSL 間で通信できない（見えない）場合

* 对処方法 1（WSL 側のネットワークルーティングの修正）
WSL 側のデフォルトゲートウェイが誤ったネットワークカードに向いていると、インターネットや外部機器に繋がりません。不要なデフォルトルートを削除します。
```bash
# ルーティングテーブルの確認
ip route

# eth1 等の不要なデフォルトルートの削除 (例: 192.168.2.1 を向いている場合)
sudo ip route del default via 192.168.2.1 dev eth1
```

* 对処方法 2（Windows ファイアウォールの通信許可）
Windows のセキュリティ機能が DDS 通信（UDP ポート）をブロックしている場合、Windows の PowerShell を管理者権限で実行して許可ルールを追加します。
```powershell
# 特定ポートのみ許可
New-NetFirewallRule -DisplayName "WSL2 DDS" -Direction Inbound -Action Allow -Protocol UDP -LocalPort 7400-7500

# WSL からの全 UDP 通信を許可 (上記で繋がらない場合)
New-NetFirewallRule -DisplayName "WSL2 All UDP" -Direction Inbound -Action Allow -Protocol UDP
```

* 对処方法 3（DDS 詳細ログの確認）
通信状況のデバッグログをコンソールに出力して、他ノードを検知できているか確認します。
```bash
export CYCLONEDDS_INFO=config,discovery
ros2 topic list
```

### Python ブリッジ側で navigator モジュールが見つからない場合

* 对処方法 1（システム全体へインストール）
```bash
sudo pip3 install bluerobotics-navigator
```

* 对処方法 2（PYTHONPATH にパスを追加）
ユーザーローカル領域にインストールされているパスを明示的に指定します。
```bash
export PYTHONPATH=$PYTHONPATH:~/.local/lib/python3.10/site-packages
```

---

## 備忘録

### ハードウェア構成とパス情報
* RPi 上の navigator-lib のビルド生成物パス
  * ヘッダー: `/home/altair/navigator-lib/target/debug/bindings.h`
  * 共有ライブラリ: `/home/altair/navigator-lib/target/debug/libbluerobotics_navigator.so`

### Basic ESC 制御用パラメータ仕様
* 信号周期（周波数）: 50Hz から 500Hz（ノード側で 50Hz に設定中）
* 停止（ニュートラル）値: 1500 µs
* 前進最大値: 1900 µs
* 後退最大値: 1100 µs
