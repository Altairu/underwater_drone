"""
navigator_hardware_node.py

Blue Robotics Navigator Flight Controller を ROS 2 から直接制御するノード。
MAVLink を介さず、bluerobotics-navigator ライブラリを使って
PWM 出力と IMU 読み取りを行う。
"""

import rclpy
from rclpy.node import Node

from std_msgs.msg import Int16MultiArray
from sensor_msgs.msg import Imu

# パッケージ名は bluerobotics_navigator だが、関数の使い方を変えずに済むよう
# navigator という名前でインポートする
import bluerobotics_navigator as navigator


# PWM の安全な出力範囲
PWM_MIN = 1000
PWM_MAX = 2000
# ニュートラル値（停止相当）
PWM_NEUTRAL = 1500
# PWM チャンネル総数（0〜15）
PWM_CHANNEL_COUNT = 16


def us_to_duty(us):
    # 50Hzの周期は 20,000μs。 4096 / 20000 = 0.2048
    return int(us * 0.2048)


class NavigatorHardwareNode(Node):
    """
    Navigator ハードウェアノード。

    - /navigator/pwm_commands を Subscribe してサーボ/スラスター出力
    - /navigator/imu を 50Hz で Publish して加速度/ジャイロを配信
    """

    def __init__(self):
        super().__init__('navigator_hardware_node')

        # Navigator ハードウェアの初期化
        navigator.init()
        navigator.set_pwm_enable(True)
        navigator.set_pwm_freq_hz(50)
        self.get_logger().info('Navigator を初期化し、PWM周波数を50Hzに設定しました。')

        # ESCアーム（初期化）のため、全チャンネルに即座に 1500 (ニュートラル) 相当を出力
        for channel in range(PWM_CHANNEL_COUNT):
            navigator.set_pwm_channel_value(channel, us_to_duty(PWM_NEUTRAL))
        self.get_logger().info('全 PWM チャンネルに初期値 (1500相当) を設定しました（ESC アーム用）。')

        # --- Subscriber ---
        self._pwm_sub = self.create_subscription(
            Int16MultiArray,
            '/navigator/pwm_commands',
            self._pwm_callback,
            10,  # QoS depth
        )

        # --- Publisher ---
        self._imu_pub = self.create_publisher(Imu, '/navigator/imu', 10)

        # 50Hz タイマー（0.02秒周期）で IMU を読み取り Publish
        self._imu_timer = self.create_timer(0.02, self._imu_timer_callback)

        self.get_logger().info('NavigatorHardwareNode が起動しました。')

    # ------------------------------------------------------------------
    # PWM Subscriber コールバック
    # ------------------------------------------------------------------

    def _pwm_callback(self, msg: Int16MultiArray):
        """
        /navigator/pwm_commands を受信したとき呼ばれる。

        msg.data はチャンネルごとの PWM 値リスト。
        インデックスがチャンネル番号に対応する。
        値は安全のため 1000〜2000 にクリップしてから出力する。
        """
        for channel, raw_value in enumerate(msg.data):
            # チャンネル数の上限チェック
            if channel >= PWM_CHANNEL_COUNT:
                self.get_logger().warn(
                    f'チャンネル {channel} は範囲外です（最大 {PWM_CHANNEL_COUNT - 1}）。スキップします。'
                )
                break

            # 1000〜2000 の範囲にクリップ
            value = int(max(PWM_MIN, min(PWM_MAX, raw_value)))

            navigator.set_pwm_channel_value(channel, us_to_duty(value))

        self.get_logger().debug(
            f'PWM 書き込み完了: {len(msg.data)} チャンネル'
        )

    # ------------------------------------------------------------------
    # IMU Timer コールバック（50Hz）
    # ------------------------------------------------------------------

    def _imu_timer_callback(self):
        """
        50Hz で呼ばれ、加速度とジャイロを読み取って Imu メッセージとして Publish する。
        """
        try:
            accel = navigator.read_accel()  # AxisData(x, y, z) 単位: m/s^2
            gyro = navigator.read_gyro()    # AxisData(x, y, z) 単位: rad/s
        except Exception as e:
            self.get_logger().error(f'IMU 読み取り失敗: {e}')
            return

        imu_msg = Imu()

        # ヘッダー（タイムスタンプはノードの時計から取得）
        imu_msg.header.stamp = self.get_clock().now().to_msg()
        imu_msg.header.frame_id = 'imu_link'

        # 線形加速度（AxisData オブジェクトの属性でアクセス）
        imu_msg.linear_acceleration.x = float(accel.x)
        imu_msg.linear_acceleration.y = float(accel.y)
        imu_msg.linear_acceleration.z = float(accel.z)

        # 角速度（AxisData オブジェクトの属性でアクセス）
        imu_msg.angular_velocity.x = float(gyro.x)
        imu_msg.angular_velocity.y = float(gyro.y)
        imu_msg.angular_velocity.z = float(gyro.z)

        # 姿勢（未計算のため単位クォータニオンを設定）
        imu_msg.orientation.w = 1.0
        imu_msg.orientation.x = 0.0
        imu_msg.orientation.y = 0.0
        imu_msg.orientation.z = 0.0

        # 共分散行列（未知のため -1 で無効を示す）
        imu_msg.orientation_covariance[0] = -1.0
        imu_msg.linear_acceleration_covariance[0] = -1.0
        imu_msg.angular_velocity_covariance[0] = -1.0

        self._imu_pub.publish(imu_msg)

    # ------------------------------------------------------------------
    # ノード終了処理
    # ------------------------------------------------------------------

    def destroy_node(self):
        """
        ノード破棄前に全 PWM チャンネルをニュートラル（1500）に戻す。
        スラスターが暴走しないようにするための安全処置。
        """
        self.get_logger().info(
            f'終了処理: 全 PWM チャンネルを {PWM_NEUTRAL} にリセットします...'
        )
        for channel in range(PWM_CHANNEL_COUNT):
            try:
                navigator.set_pwm_channel_value(channel, us_to_duty(PWM_NEUTRAL))
            except Exception as e:
                self.get_logger().error(f'チャンネル {channel} のリセット失敗: {e}')

        self.get_logger().info('全チャンネルをリセットしました。ノードを終了します。')
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = NavigatorHardwareNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        # Ctrl+C で終了しても安全に後処理が走る
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
