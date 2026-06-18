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
AXIS_MOTOR_1 = 1      # 左ジョイスティックの上下 (通常 1)
DEADZONE = 0.05       # ジョイスティックの不感帯 (微小なブレを無視するための閾値)
SEND_INTERVAL = 0.1   # コマンド送信間隔 (秒) - 10Hz

# モーター出力 (PWM値)
PWM_MIN = 1100        # 最大逆転
PWM_MAX = 1900        # 最大正転
PWM_NEUTRAL = 1500    # 停止 (中立)

def main():
    # pygameの初期化
    pygame.init()
    pygame.joystick.init()

    # コントローラーの接続確認
    if pygame.joystick.get_count() == 0:
        print("【エラー】PS5コントローラーが接続されていません。PCにUSBまたはBluetoothで接続してください。")
        sys.exit(1)

    # 最初のジョイスティックを初期化
    joystick = pygame.joystick.Joystick(0)
    joystick.init()
    print(f"コントローラーを検出しました: {joystick.get_name()}")
    print("※ 左ジョイスティックの上下入力を使用してモーター1を回します。")

    # MAVLinkドローン(シミュレータ/BlueOS)への接続
    print(f"[{CONNECTION_STRING}] で通信を待機中...")
    master = mavutil.mavlink_connection(CONNECTION_STRING)
    master.wait_heartbeat()
    print("接続成功！BlueOS(ArduPilot)を検出しました。\n")

    print("=== 操作方法 ===")
    print("・左ジョイスティックを上に倒す -> モーター1が正転 (PWM 1500 〜 1900)")
    print("・左ジョイスティックを下に倒す -> モーター1が逆転 (PWM 1500 〜 1100)")
    print("・スティックから手を離す       -> モーター1が停止 (PWM 1500)")
    print("・終了するには [Ctrl + C] を押してください。")
    print("================\n")

    last_send_time = 0
    last_pwm = PWM_NEUTRAL

    try:
        while True:
            # pygameのイベントを吸い出す (入力を更新するため必須)
            pygame.event.pump()

            current_time = time.time()

            # 設定した送信間隔(SEND_INTERVAL)ごとにコマンドを送る
            if current_time - last_send_time >= SEND_INTERVAL:
                # ジョイスティックの現在値を取得 (-1.0 〜 1.0)
                axis_val = joystick.get_axis(AXIS_MOTOR_1)

                # デッドゾーン(不感帯)の適用
                if abs(axis_val) < DEADZONE:
                    axis_val = 0.0

                # ジョイスティックの入力値をPWM値に変換
                # ※ Axis 1は上が負、下が正となるため、引き算で「上に倒したときに正転(1900)」にします
                pwm = int(PWM_NEUTRAL - (axis_val * (PWM_MAX - PWM_NEUTRAL)))
                
                # PWM値を安全な範囲(1100〜1900)にクランプ
                pwm = max(PWM_MIN, min(PWM_MAX, pwm))

                # スティックの入力があるか、または前回入力から中立(停止)に戻った瞬間にコマンドを送信
                if pwm != PWM_NEUTRAL or last_pwm != PWM_NEUTRAL:
                    # スティック入力をパーセンテージで表示するために正負を反転
                    pct = -axis_val * 100
                    print(f"モーター1に送信中: PWM={pwm} ({pct:+.1f}%)")
                    
                    # MAVLinkで MAV_CMD_DO_MOTOR_TEST を送信
                    # ※ このコマンドはDISARM状態で動作します
                    master.mav.command_long_send(
                        master.target_system,
                        master.target_component,
                        mavutil.mavlink.MAV_CMD_DO_MOTOR_TEST,
                        0,             # confirmation
                        1,             # Param 1: モーター番号 (Motor 1)
                        1,             # Param 2: スロットルタイプ (1 = PWM指定)
                        pwm,           # Param 3: PWM値 (1100〜1900)
                        1,             # Param 4: タイムアウト (1秒。次の指令が来るまで回り続ける)
                        0,             # Param 5: テストするモーター数 (ArduSubでは0を指定)
                        0, 0           # Param 6, 7
                    )
                    last_pwm = pwm
                
                last_send_time = current_time

            # CPU使用率を下げるための微小なスリープ
            time.sleep(0.01)

    except KeyboardInterrupt:
        print("\nユーザーによる中断を検出しました。安全のためモーターを停止します。")
    finally:
        # 終了時にモーターを確実に停止する
        master.mav.command_long_send(
            master.target_system,
            master.target_component,
            mavutil.mavlink.MAV_CMD_DO_MOTOR_TEST,
            0,
            1,             # モーター番号
            1,             # PWM指定
            PWM_NEUTRAL,   # 1500 (停止)
            1,             # タイムアウト 1秒
            0,
            0, 0
        )
        print("モーター停止指令を送信しました。終了します。")

if __name__ == '__main__':
    main()
