import time
import sys
import pygame
from pymavlink import mavutil

# ==============================================================================
# 設定パラメータ
# ==============================================================================
# 接続文字列 (test_connection.py で成功した 'tcp:192.168.2.2:5777' を使用)
CONNECTION_STRING = 'tcp:192.168.2.2:5777'

# コントローラーの設定
AXIS_FORWARD = 1      # 左ジョイスティックの上下 (通常 1)
DEADZONE = 0.05       # ジョイスティックの不感帯
SEND_INTERVAL = 0.01   # コマンド送信間隔 (秒) - 100Hz

# 操縦信号のPWM値
PWM_MIN = 1100
PWM_MAX = 1900
PWM_NEUTRAL = 1500

def main():
    # pygameの初期化
    pygame.init()
    pygame.joystick.init()

    # コントローラーの接続確認
    if pygame.joystick.get_count() == 0:
        print("【エラー】PS5コントローラーが接続されていません。接続を確認してください。")
        sys.exit(1)

    # 最初のジョイスティックを初期化
    joystick = pygame.joystick.Joystick(0)
    joystick.init()
    print(f"コントローラーを検出しました: {joystick.get_name()}")
    print("※ 左ジョイスティックの上下入力を使用して前進・後進(CH5)を制御します。")

    # MAVLinkドローン(シミュレータ/BlueOS)への接続
    print(f"[{CONNECTION_STRING}] で通信を待機中...")
    master = mavutil.mavlink_connection(CONNECTION_STRING)
    master.wait_heartbeat()
    print("接続成功！BlueOS(ArduPilot)を検出しました。\n")

    # 機体をARM（安全ロック解除）
    print("機体をARM（安全ロック解除）します...")
    master.mav.command_long_send(
        master.target_system, master.target_component,
        mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
    
    # ARM処理の完了を少し待つ
    time.sleep(1.5)

    print("=== 操作方法 ===")
    print("・左ジョイスティックを上に倒す -> 前進操縦信号を送信 (CH5 PWM 1500 〜 1900)")
    print("・左ジョイスティックを下に倒す -> 後進操縦信号を送信 (CH5 PWM 1500 〜 1100)")
    print("・終了するには [Ctrl + C] を押してください。")
    print("================\n")

    last_send_time = 0

    try:
        while True:
            # pygameのイベントを更新
            pygame.event.pump()

            current_time = time.time()

            # 送信間隔ごとにコマンドを送信
            if current_time - last_send_time >= SEND_INTERVAL:
                # ジョイスティックの現在値を取得 (-1.0 〜 1.0)
                axis_val = joystick.get_axis(AXIS_FORWARD)

                # デッドゾーン(不感帯)の適用
                if abs(axis_val) < DEADZONE:
                    axis_val = 0.0

                # スティックの入力値をPWM値に変換
                # ※ Axis 1は上が負、下が正となるため、引き算で「上に倒したときに前進(1900)」にします
                pwm = int(PWM_NEUTRAL - (axis_val * (PWM_MAX - PWM_NEUTRAL)))
                
                # PWM値を安全な範囲にクランプ
                pwm = max(PWM_MIN, min(PWM_MAX, pwm))

                print(f"操縦信号送信中: CH5 (Forward) = {pwm}")

                # RC OverrideでCH5(前進方向スラスター)に信号を送信
                # 65535は「操作しない（無視）」を意味します
                master.mav.rc_channels_override_send(
                    master.target_system, master.target_component,
                    65535, # CH1 (Pitch)
                    65535, # CH2 (Roll)
                    65535, # CH3 (Throttle - 上下)
                    65535, # CH4 (Yaw)
                    pwm,   # CH5 (Forward - 前進)
                    65535, # CH6 (Lateral - 左右)
                    65535, 65535) # CH7, CH8
                
                last_send_time = current_time

            # CPU負荷低減のためのウェイト
            time.sleep(0.01)

    except KeyboardInterrupt:
        print("\nユーザーによる中断を検出しました。")
    finally:
        # 終了時に操縦信号を中立に戻し、DISARMする
        print("安全のため、操縦信号を中立(1500)に戻し、DISARM（ロック）します...")
        master.mav.rc_channels_override_send(
            master.target_system, master.target_component,
            65535, 65535, 65535, 65535, PWM_NEUTRAL, 65535, 65535, 65535)
        
        time.sleep(0.5)
        
        # DISARMコマンド送信
        master.mav.command_long_send(
            master.target_system, master.target_component,
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 0, 0, 0, 0, 0, 0, 0)
        print("終了処理が完了しました。")

if __name__ == '__main__':
    main()
