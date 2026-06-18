import sys
import time
from pymavlink import mavutil

connection_strings = [
    'udpout:192.168.2.2:14550',
    'udpout:192.168.2.2:14560',
    'tcp:192.168.2.2:5760',
    'tcp:192.168.2.2:5777'
]

print("MAVLink接続テストを開始します...")
print("PCのIP: 192.168.2.176")
print("ドローン(BlueOS)のIP: 192.168.2.2\n")

success_conn = None

for conn_str in connection_strings:
    print(f"【テスト中】 {conn_str} ... ", end="", flush=True)
    try:
        # mavutil.mavlink_connection を作成
        master = mavutil.mavlink_connection(conn_str)
        
        # 3秒間Heartbeatを待つ
        hb = master.wait_heartbeat(timeout=3)
        if hb is not None:
            print("成功！")
            print(f"  -> Heartbeatを受信しました！ (System ID: {master.target_system}, Component ID: {master.target_component})")
            success_conn = conn_str
            master.close()
            break
        else:
            print("タイムアウト (応答なし)")
            master.close()
    except Exception as e:
        print(f"エラー: {e}")

if success_conn:
    print(f"\n接続可能な設定が見つかりました: {success_conn}")
    print("motor_test.py の connection_string をこの値に書き換えてください。")
else:
    print("\nすべての接続テストが失敗しました。")
    print("以下の点を確認してください：")
    print("1. BlueOSのWebUI (http://blueos.local) が開けること")
    print("2. BlueOSの「MAVLink Endpoints」設定で、PCのIP (192.168.2.176) へのルートがあること")
    print("3. PC의 ファイアウォール(ufw等)でUDP/TCPポートがブロックされていないこと")
