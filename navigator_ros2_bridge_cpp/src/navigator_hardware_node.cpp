#include <chrono>
#include <memory>
#include <algorithm>
#include <exception>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/int16_multi_array.hpp"
#include "std_msgs/msg/int64.hpp"
#include "sensor_msgs/msg/imu.hpp"

// navigator-lib の C バインディングヘッダー
extern "C" {
#include "bindings.h"
}

// PWM 安全パラメータ (Blue Robotics Basic ESC 仕様: 1100 - 1900)
constexpr float PWM_MIN = 1100.0f;
constexpr float PWM_MAX = 1900.0f;
constexpr float PWM_NEUTRAL = 1500.0f;
constexpr size_t PWM_CHANNEL_COUNT = 16;

// マイクロ秒(us)からPCA9685の12ビットデューティ値(0-4095)への変換 (50Hz用)
// 50Hzの周期は 20,000μs。 4096 / 20000 = 0.2048
inline float us_to_duty(float us) {
  return us * 0.2048f;
}

class NavigatorHardwareNode : public rclcpp::Node
{
public:
  NavigatorHardwareNode()
  : Node("navigator_hardware_node")
  {
    // Navigator ハードウェアの初期化
    init();
    set_pwm_enable(true);
    set_pwm_freq_hz(50.0f); // 明示的に PWM 周波数を 50Hz (標準サーボ周期) に設定
    RCLCPP_INFO(this->get_logger(), "Navigator ハードウェア (C++) を初期化し、PWM 周波数を 50Hz に設定しました。");

    // ESCアーム（初期化）のため、全チャンネルに即座に 1500 (ニュートラル) を出力
    for (size_t channel = 0; channel < PWM_CHANNEL_COUNT; ++channel) {
      set_pwm_channel_value(channel, us_to_duty(PWM_NEUTRAL));
    }
    RCLCPP_INFO(this->get_logger(), "全 PWM チャンネルに初期値 (1500相当) を設定しました（ESC アーム用）。");

    // Subscriber の設定 (PWM制御用)
    pwm_sub_ = this->create_subscription<std_msgs::msg::Int16MultiArray>(
      "/navigator/pwm_commands", 10,
      std::bind(&NavigatorHardwareNode::pwm_callback, this, std::placeholders::_1));

    // レイテンシ測定用の ping/pong
    pong_pub_ = this->create_publisher<std_msgs::msg::Int64>("/navigator/pong", 10);
    ping_sub_ = this->create_subscription<std_msgs::msg::Int64>(
      "/navigator/ping", 10,
      std::bind(&NavigatorHardwareNode::ping_callback, this, std::placeholders::_1));

    // Publisher の設定 (IMUセンサー用)
    imu_pub_ = this->create_publisher<sensor_msgs::msg::Imu>("/navigator/imu", 10);

    // 200Hz (0.005秒周期 = 5ms) のタイマーコールバックに変更
    imu_timer_ = this->create_wall_timer(
      std::chrono::milliseconds(5),
      std::bind(&NavigatorHardwareNode::imu_timer_callback, this));

    RCLCPP_INFO(this->get_logger(), "NavigatorHardwareNode (C++) が起動しました（IMU 配信周期: 200Hz）。");
  }

  ~NavigatorHardwareNode()
  {
    // 安全終了処理
    stop_all_pwm();
  }

private:
  void pwm_callback(const std_msgs::msg::Int16MultiArray::SharedPtr msg)
  {
    for (size_t channel = 0; channel < msg->data.size(); ++channel) {
      if (channel >= PWM_CHANNEL_COUNT) {
        RCLCPP_WARN(this->get_logger(), "チャンネル %zu は範囲外です。無視します。", channel);
        break;
      }

      // 1100〜1900の範囲にクリップ
      float raw_val = static_cast<float>(msg->data[channel]);
      float value = std::max(PWM_MIN, std::min(PWM_MAX, raw_val));

      set_pwm_channel_value(channel, us_to_duty(value));
    }
  }

  void imu_timer_callback()
  {
    try {
      AxisData accel = read_accel();
      AxisData gyro = read_gyro();

      auto imu_msg = sensor_msgs::msg::Imu();
      imu_msg.header.stamp = this->get_clock()->now();
      imu_msg.header.frame_id = "imu_link";

      // 線形加速度
      imu_msg.linear_acceleration.x = accel.x;
      imu_msg.linear_acceleration.y = accel.y;
      imu_msg.linear_acceleration.z = accel.z;

      // 角速度
      imu_msg.angular_velocity.x = gyro.x;
      imu_msg.angular_velocity.y = gyro.y;
      imu_msg.angular_velocity.z = gyro.z;

      // 姿勢（未計算のため単位クォータニオン）
      imu_msg.orientation.w = 1.0;
      imu_msg.orientation.x = 0.0;
      imu_msg.orientation.y = 0.0;
      imu_msg.orientation.z = 0.0;

      // 共分散は無効値 (-1.0) を設定
      imu_msg.orientation_covariance[0] = -1.0;
      imu_msg.linear_acceleration_covariance[0] = -1.0;
      imu_msg.angular_velocity_covariance[0] = -1.0;

      imu_pub_->publish(imu_msg);
    }
    catch (const std::exception & e) {
      RCLCPP_ERROR(this->get_logger(), "IMU の読み取り中にエラーが発生しました: %s", e.what());
    }
    catch (...) {
      RCLCPP_ERROR(this->get_logger(), "IMU の読み取り中に不明なエラーが発生しました。");
    }
  }

  void ping_callback(const std_msgs::msg::Int64::SharedPtr msg)
  {
    // 受信したタイムスタンプ値をそのまま返す
    auto pong_msg = std_msgs::msg::Int64();
    pong_msg.data = msg->data;
    pong_pub_->publish(pong_msg);
  }

  void stop_all_pwm()
  {
    RCLCPP_INFO(this->get_logger(), "安全のためすべての PWM チャンネルをニュートラル (1500相当) にリセットします。");
    for (size_t channel = 0; channel < PWM_CHANNEL_COUNT; ++channel) {
      try {
        set_pwm_channel_value(channel, us_to_duty(PWM_NEUTRAL));
      }
      catch (...) {
        // デストラクタ内での例外送出を防ぐためにキャッチ
      }
    }
  }

  rclcpp::Subscription<std_msgs::msg::Int16MultiArray>::SharedPtr pwm_sub_;
  rclcpp::Publisher<sensor_msgs::msg::Imu>::SharedPtr imu_pub_;
  rclcpp::Subscription<std_msgs::msg::Int64>::SharedPtr ping_sub_;
  rclcpp::Publisher<std_msgs::msg::Int64>::SharedPtr pong_pub_;
  rclcpp::TimerBase::SharedPtr imu_timer_;
};

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<NavigatorHardwareNode>();
  
  try {
    rclcpp::spin(node);
  }
  catch (const std::exception & e) {
    RCLCPP_ERROR(node->get_logger(), "ノード実行中に例外が発生しました: %s", e.what());
  }

  rclcpp::shutdown();
  return 0;
}
