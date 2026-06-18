import asyncio
import json
import math
import os
import http.server
import socketserver
import threading
from pymavlink import mavutil
import websockets

# ==============================================================================
# 設定パラメータ
# ==============================================================================
# 接続文字列 (test_connection.py で成功した 'tcp:192.168.2.2:5777' を使用)
CONNECTION_STRING = 'tcp:192.168.2.2:5777'

HTTP_PORT = 8080    # Web UIアクセス用ポート (http://localhost:8080)
WS_PORT = 8765      # リアルタイムデータ配信用WebSocketポート

# 最新テレメトリデータ（スレッド・コルーチン間で共有）
telemetry_data = {
    'accel_x': 0.0, 'accel_y': 0.0, 'accel_z': 0.0,
    'gyro_x': 0.0, 'gyro_y': 0.0, 'gyro_z': 0.0,
    'roll': 0.0, 'pitch': 0.0, 'yaw': 0.0,
    'connected': False
}

# 接続されているすべてのWebSocketクライアント
connected_clients = set()

# ==============================================================================
# HTTP サーバー (Webダッシュボード配信用)
# ==============================================================================
def run_http_server():
    # webディレクトリの絶対パスを取得
    web_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
    
    class CustomHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=web_dir, **kwargs)

    # ポートがバインドできるまで試行
    socketserver.TCPServer.allow_reuse_address = True
    try:
        with socketserver.TCPServer(("", HTTP_PORT), CustomHTTPRequestHandler) as httpd:
            print(f"\n[HTTP] Web UIサーバー起動中: http://localhost:{HTTP_PORT}")
            httpd.serve_forever()
    except Exception as e:
        print(f"[HTTP] 起動エラー: {e}")

# ==============================================================================
# MAVLink 受信ループ (非同期コルーチン)
# ==============================================================================
async def mavlink_loop():
    global telemetry_data
    
    while True:
        print(f"[MAVLink] 通信確立を待機中: {CONNECTION_STRING}")
        try:
            # MAVLinkソケット接続
            master = mavutil.mavlink_connection(CONNECTION_STRING)
            master.wait_heartbeat()
            print("[MAVLink] ドローンと接続しました。")
            telemetry_data['connected'] = True

            # データストリーム送信要求 (20Hz)
            master.mav.request_data_stream_send(
                master.target_system, master.target_component,
                mavutil.mavlink.MAV_DATA_STREAM_RAW_SENSORS, 20, 1
            )
            master.mav.request_data_stream_send(
                master.target_system, master.target_component,
                mavutil.mavlink.MAV_DATA_STREAM_EXTRA1, 20, 1
            )

            # ノンブロッキングで継続して受信
            while True:
                # バッファに溜まっているすべてのメッセージをパース
                while True:
                    msg = master.recv_match(type=['RAW_IMU', 'ATTITUDE'], blocking=False)
                    if msg is None:
                        break

                    msg_type = msg.get_type()
                    
                    if msg_type == 'RAW_IMU':
                        telemetry_data['accel_x'] = msg.xacc / 1000.0
                        telemetry_data['accel_y'] = msg.yacc / 1000.0
                        telemetry_data['accel_z'] = msg.zacc / 1000.0
                        telemetry_data['gyro_x'] = math.degrees(msg.xgyro / 1000.0)
                        telemetry_data['gyro_y'] = math.degrees(msg.ygyro / 1000.0)
                        telemetry_data['gyro_z'] = math.degrees(msg.zgyro / 1000.0)
                        
                    elif msg_type == 'ATTITUDE':
                        telemetry_data['roll'] = math.degrees(msg.roll)
                        telemetry_data['pitch'] = math.degrees(msg.pitch)
                        telemetry_data['yaw'] = math.degrees(msg.yaw)

                # 少し待機して次の受信サイクルへ (50Hz程度でバッファチェック)
                await asyncio.sleep(0.02)

        except Exception as e:
            print(f"[MAVLink] 接続が切れました。再接続します: {e}")
            telemetry_data['connected'] = False
            await asyncio.sleep(2)

# ==============================================================================
# WebSocket サーバーループ
# ==============================================================================
async def broadcast_loop():
    while True:
        if connected_clients:
            # 最新のテレメトリ状態を全クライアントに配信
            payload = json.dumps(telemetry_data)
            # 送信失敗エラーは無視して次へ進む
            await asyncio.gather(
                *[client.send(payload) for client in connected_clients],
                return_exceptions=True
            )
        # 20Hz (50ms) でブラウザへ送信
        await asyncio.sleep(0.05)

async def ws_handler(websocket):
    # クライアント接続時の登録
    connected_clients.add(websocket)
    try:
        # クライアントからの切断イベントを検知するためのダミーループ
        async for _ in websocket:
            pass
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        connected_clients.remove(websocket)

# ==============================================================================
# メインエントリーポイント
# ==============================================================================
async def main():
    # 1. HTTPサーバーを別スレッドで非同期起動
    http_thread = threading.Thread(target=run_http_server, daemon=True)
    http_thread.start()

    # 2. WebSocketサーバーの開始
    print(f"[WS] WebSocketサーバー起動中: ws://localhost:{WS_PORT}")
    async with websockets.serve(ws_handler, "0.0.0.0", WS_PORT):
        # MAVLinkデータ収集とWebSocketブロードキャストを並行稼働
        await asyncio.gather(
            mavlink_loop(),
            broadcast_loop()
        )

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[サーバー停止] 終了処理を完了しました。")
