cmake_minimum_required(VERSION 3.8)
project(navigator_ros2_bridge_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# 依存パッケージの検索
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)

# Raspberry Pi 上の navigator-lib ビルドディレクトリ
set(NAVIGATOR_LIB_DIR "/home/altair/navigator-lib/target/debug")

# インクルードディレクトリの追加
include_directories(${NAVIGATOR_LIB_DIR})

# 実行ファイルの追加
add_executable(navigator_hardware_node src/navigator_hardware_node.cpp)

target_compile_features(navigator_hardware_node PUBLIC cxx_std_17)

# ROS 2 の依存関係をターゲットに追加
ament_target_dependencies(navigator_hardware_node
  rclcpp
  std_msgs
  sensor_msgs
)

# 共有ライブラリを直接リンク
target_link_libraries(navigator_hardware_node
  "${NAVIGATOR_LIB_DIR}/libbluerobotics_navigator.so"
)

# インストール設定
install(TARGETS
  navigator_hardware_node
  DESTINATION lib/${PROJECT_NAME}
)

install(DIRECTORY launch
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
