# Blue Robotics Navigator ROS 2 Bridge (C++) / Web UI

Blue Robotics 社の "Navigator Flight Controller" のハードウェアを、MAVLink を介さずに ROS 2 Humble から直接制御するための C++ ブリッジパッケージと、地上 PC から Web ブラウザで操作できるデバッグ用の Web UI です。

## システム構成

* Navigator 側 (Raspberry Pi 4)
  * C++ ROS 2 パッケージ (navigator_ros2_bridge_cpp)
  * rosbridge_suite (WebSocket サーバー)
* 地上 PC 側 (Windows / WSL)
  * Web ブラウザ用ダッシュボード (web_ui)

## 主な機能

* PWM 出力制御 (1100μs から 1900μs)
* IMU センサーデータ配信 (200Hz 高速配信)
* ネットワーク往復レイテンシ測定 (ping/pong 処理)
* モーターごとの個別アーム / キャリブレーション機能

## 導入手順 (地上 PC に WSL は不要です)

地上 PC（Windows）側では、WSL を使用せずに標準の **PowerShell** だけでファイルの転送や Raspberry Pi への SSH 接続が可能です。

### 1. GitHub からのクローンとファイル転送

地上 PC の PowerShell を開き、リポジトリをクローンしてファイルを転送します。

```powershell
# 任意の作業フォルダにクローン
git clone https://github.com/Altairu/underwater_drone.git
cd underwater_drone

# パッケージを Raspberry Pi に転送 (PowerShell から直接実行可能)
scp -r navigator_ros2_bridge_cpp altair@altair.local:~/ros2_ws/src/
```

### 2. Raspberry Pi 側のセットアップとビルド

RPi に SSH で接続し、必要なセットアップを行います（PowerShell から `ssh` コマンドで接続できます）。

```powershell
ssh altair@altair.local
```

* 依存ライブラリのインストール
```bash
# Rust のインストール
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source $HOME/.cargo/env

# rosbridge_suite のインストール
sudo apt update
sudo apt install -y ros-humble-rosbridge-suite
```

* navigator-lib のビルドとシステム配置
```bash
git clone https://github.com/bluerobotics/navigator-lib.git
cd ~/navigator-lib
rustup override set nightly
rustup update nightly
cd ~/navigator-lib/examples/cpp
cmake -B build -DCMAKE_BUILD_TYPE=Debug
cmake --build build --config Debug --parallel

# 共有ライブラリをシステムパスにコピー
sudo cp /home/altair/navigator-lib/target/debug/libbluerobotics_navigator.so /usr/local/lib/
sudo ldconfig
```
> [!NOTE]
> もし RPi のユーザー名が `altair` ではない場合、`navigator_ros2_bridge_cpp/CMakeLists.txt` 内の `NAVIGATOR_LIB_DIR` のパスをお使いのユーザー名のパスに書き換えてください。

* パッケージのビルドと起動
```bash
cd ~/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select navigator_ros2_bridge_cpp

# 起動 (C++ノードと WebSocket サーバーが同時に立ち上がります)
source ~/ros2_ws/install/setup.bash
ros2 launch navigator_ros2_bridge_cpp bridge.launch.py
```

---

## Web UI の起動方法

地上 PC 側で ROS 2 を動かさないため、ブラウザだけで動きます。

* クローンした `underwater_drone` フォルダ内の `web_ui` ディレクトリを開きます。
* `index.html` をダブルクリックして Google Chrome などのブラウザで直接起動します。
* 接続設定に RPi の IP アドレスを指定して "接続" を押します。

## 操作方法

* アーム (通常起動)
  * 安全ロックを解除するため、停止信号 (1500μs) が必要です。
  * 先に RPi 側で ROS 2 ノードを起動し、その後に ESC (バッテリー) の電源を入れます。
  * ビープ音が順番に鳴り終わると、アーム完了となって操作可能になります。

* キャリブレーション (スロットル学習)
  * 各スライダーの横にある CAL ボタンを押して自動で実行できます。
  * 電源を切った状態でボタンを押し、画面の指示に従って ESC に給電します。
  * > [!WARNING]
    > 現状、一部の ESC（Basic ESC等）において、この自動キャリブレーション機能が正常に完了しない既知の問題があります。動かない場合は、電源を入れる手順を調整するか、ノード起動後に手動でスロットル範囲をアームさせてください。

## ライセンス

このソフトウェアは MIT ライセンスのもとで公開されています。詳細は LICENSE を参照してください。
