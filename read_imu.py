import time
import sys
import math
from pymavlink import mavutil

# ==============================================================================
# 設定パラメータ
# ==============================================================================
# 接続文字列 (test_connection.py で成功した 'tcp:192.168.2.2:5777' を使用)
CONNECTION_STRING = 'tcp:192.168.2.2:5777'

def main():
    # 画面クリア用のANSIエスケープシーケンスを実行
    sys.stdout.write("\033[H\033[J")
    sys.stdout.flush()

    print(f"[{CONNECTION_STRING}] で通信を待機中...")
    master = mavutil.mavlink_connection(CONNECTION_STRING)
    master.wait_heartbeat()
    print("接続成功！BlueOS(ArduPilot)を検出しました。\n")

    # データストリームの送信を要求
    # 1. RAW_SENSORS (RAW_IMUなど)
    master.mav.request_data_stream_send(
        master.target_system,
        master.target_component,
        mavutil.mavlink.MAV_DATA_STREAM_RAW_SENSORS,
        10,  # 10Hz
        1
    )

    # 2. EXTRA1 (ATTITUDEなど)
    master.mav.request_data_stream_send(
        master.target_system,
        master.target_component,
        mavutil.mavlink.MAV_DATA_STREAM_EXTRA1,
        10,  # 10Hz
        1
    )

    # 最新データを保持する辞書
    telemetry = {
        'accel_x': 0.0, 'accel_y': 0.0, 'accel_z': 0.0,
        'gyro_x': 0.0, 'gyro_y': 0.0, 'gyro_z': 0.0,
        'roll': 0.0, 'pitch': 0.0, 'yaw': 0.0,
    }

    print("受信を開始します...")
    time.sleep(0.5)

    try:
        while True:
            # キューに溜まったメッセージをすべて処理する (ノンブロッキング)
            while True:
                msg = master.recv_match(type=['RAW_IMU', 'ATTITUDE'], blocking=False)
                if msg is None:
                    break

                msg_type = msg.get_type()

                if msg_type == 'RAW_IMU':
                    telemetry['accel_x'] = msg.xacc / 1000.0
                    telemetry['accel_y'] = msg.yacc / 1000.0
                    telemetry['accel_z'] = msg.zacc / 1000.0
                    telemetry['gyro_x'] = math.degrees(msg.xgyro / 1000.0)
                    telemetry['gyro_y'] = math.degrees(msg.ygyro / 1000.0)
                    telemetry['gyro_z'] = math.degrees(msg.zgyro / 1000.0)

                elif msg_type == 'ATTITUDE':
                    telemetry['roll'] = math.degrees(msg.roll)
                    telemetry['pitch'] = math.degrees(msg.pitch)
                    telemetry['yaw'] = math.degrees(msg.yaw)

            # 画面を上書き表示
            # \033[H: カーソルを左上に移動, \033[J: カーソルより下をクリア
            sys.stdout.write("\033[H\033[J")
            sys.stdout.write("==================================================\n")
            sys.stdout.write("        UNDERWATER DRONE TELEMETRY DASHBOARD      \n")
            sys.stdout.write("==================================================\n")
            sys.stdout.write(f" 接続先: {CONNECTION_STRING}\n")
            sys.stdout.write("==================================================\n\n")
            
            # 姿勢角度 (ATTITUDE)
            sys.stdout.write("【 姿勢データ (ATTITUDE) 】\n")
            sys.stdout.write(f"  ロール (Roll)  : {telemetry['roll']:+7.1f}°  (左右の傾き)\n")
            sys.stdout.write(f"  ピッチ (Pitch) : {telemetry['pitch']:+7.1f}°  (前後の傾き)\n")
            sys.stdout.write(f"  ヨー   (Yaw)   : {telemetry['yaw']:+7.1f}°  (方位角)\n\n")
            
            # IMU センサーデータ
            sys.stdout.write("【 IMUセンサーデータ (RAW_IMU) 】\n")
            sys.stdout.write("  加速度 (G):\n")
            sys.stdout.write(f"    X (前後): {telemetry['accel_x']:+6.2f}  Y (左右): {telemetry['accel_y']:+6.2f}  Z (上下): {telemetry['accel_z']:+6.2f}\n")
            sys.stdout.write("  角速度 (deg/s):\n")
            sys.stdout.write(f"    X (ロール): {telemetry['gyro_x']:+6.1f}  Y (ピッチ): {telemetry['gyro_y']:+6.1f}  Z (ヨー): {telemetry['gyro_z']:+6.1f}\n")
            sys.stdout.write("==================================================\n")
            sys.stdout.write("終了するには [Ctrl + C] を押してください。\n")
            sys.stdout.flush()

            # 10Hz程度で画面更新
            time.sleep(0.1)

    except KeyboardInterrupt:
        sys.stdout.write("\nユーザーによる中断を検出しました。終了します。\n")
    finally:
        master.close()

if __name__ == '__main__':
    main()
