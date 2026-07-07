import time
from pymavlink import mavutil

connection_string = 'udpin:0.0.0.0:14550'
print(f"[{connection_string}] で通信を待機中...")
master = mavutil.mavlink_connection(connection_string)

master.wait_heartbeat()
print("接続成功！BlueOS(ArduPilot)を検出しました。\n")

# --- プランA：引数を厳密に修正したモーターテスト ---
print("--- [プランA] MAV_CMD_DO_MOTOR_TEST 送信 ---")
master.mav.command_long_send(
    master.target_system,
    master.target_component,
    mavutil.mavlink.MAV_CMD_DO_MOTOR_TEST,
    0, # confirmation
    1,    # Param 1: モーター番号 (Motor 1)
    1,    # Param 2: スロットルタイプ (1 = PWM指定に戻します)
    1600, # Param 3: PWM値 (1600us)
    3,    # Param 4: タイムアウト (3秒)
    0,    # Param 5: テストするモーター数 (★ここを0にしないと弾かれます)
    0, 0) # Param 6, 7

msg = master.recv_match(type='COMMAND_ACK', blocking=True, timeout=3)

if msg and msg.result == 0:
    print(" -> 承認 (ACCEPTED)！ モーターが回ります。")
    time.sleep(4)
else:
    err_code = msg.result if msg else 'Timeout'
    print(f" -> 拒否 (FAILED) エラーコード: {err_code}")
    
    # --- プランB：本番用のジョイスティック操縦（RC Override）---
    # テストコマンドが弾かれた場合、システムを「操縦モード」にして直接モーターを回します
    print("\n--- [プランB] 仮想ジョイスティックでのパイロット制御に切り替えます ---")
    
    print("機体をARM（安全ロック解除）します...")
    master.mav.command_long_send(
        master.target_system, master.target_component,
        mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
    
    time.sleep(1) # ARM完了を少し待つ

    print("Ubuntuから『前進(CH5)』の操縦信号を送ります...")
    # チャンネル構成: 1=Pitch, 2=Roll, 3=Throttle(上下), 4=Yaw, 5=Forward(前後), 6=Lateral(左右)
    # 65535 は「操作しない（無視）」というMAVLinkの標準仕様です
    master.mav.rc_channels_override_send(
        master.target_system, master.target_component,
        65535, # CH1
        65535, # CH2
        65535, # CH3
        65535, # CH4
        1600,  # CH5 (Forward: 前進方向のスラスターを回す)
        65535, # CH6
        65535, 65535) # CH7, CH8
        
    time.sleep(3) # 3秒間前進
    
    print("信号を停止し、DISARMします...")
    master.mav.rc_channels_override_send(
        master.target_system, master.target_component,
        65535, 65535, 65535, 65535, 1500, 65535, 65535, 65535)
    
    master.mav.command_long_send(
        master.target_system, master.target_component,
        mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 0, 0, 0, 0, 0, 0, 0)

print("\nテスト終了。")
