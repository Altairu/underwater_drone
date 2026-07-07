// Navigator Web UI Control Logic (using roslibjs)

document.addEventListener('DOMContentLoaded', () => {
  // DOM要素の取得
  const addressInput = document.getElementById('rosbridge-address');
  const btnConnect = document.getElementById('btn-connect');
  const btnDisconnect = document.getElementById('btn-disconnect');
  const badgeConnection = document.getElementById('connection-badge');
  const txtStatus = document.getElementById('txt-status');
  const txtLatency = document.getElementById('txt-latency');
  const btnPing = document.getElementById('btn-ping');
  const btnResetAll = document.getElementById('btn-reset-all');
  const slidersContainer = document.getElementById('sliders-container');
  
  // IMU表示要素
  const imuAccX = document.getElementById('imu-acc-x');
  const imuAccY = document.getElementById('imu-acc-y');
  const imuAccZ = document.getElementById('imu-acc-z');
  const imuGyroX = document.getElementById('imu-gyro-x');
  const imuGyroY = document.getElementById('imu-gyro-y');
  const imuGyroZ = document.getElementById('imu-gyro-z');

  // グローバル変数
  let ros = null;
  let pwmTopic = null;
  let imuTopic = null;
  let pingTopic = null;
  let pongTopic = null;
  
  let pingIntervalId = null;
  let isPingRunning = false;
  
  // 16チャンネル分のPWM現在値
  const pwmValues = Array(16).fill(1500);

  // 16チャンネル分のスライダーを動的生成
  for (let i = 0; i < 16; i++) {
    const card = document.createElement('div');
    card.className = 'motor-slider-card';
    card.innerHTML = `
      <div class="slider-info">
        <span class="channel-label">CH ${i}</span>
        <span class="channel-value" id="val-ch${i}">1500</span>
      </div>
      <div class="slider-wrapper">
        <input type="range" id="slider-ch${i}" min="1100" max="1900" step="1" value="1500" disabled>
        <button class="btn-center" id="btn-center-ch${i}" title="ニュートラルに戻す" disabled>
          <span class="material-icons font-18">gps_fixed</span>
        </button>
        <button class="btn-cal" id="btn-cal-ch${i}" title="ESC キャリブレーション (1900 -> 1100 -> 1500)" disabled>
          <span class="material-icons font-18">build</span>
        </button>
      </div>
    `;
    slidersContainer.appendChild(card);

    // イベントリスナーの登録
    const slider = card.querySelector(`#slider-ch${i}`);
    const valText = card.querySelector(`#val-ch${i}`);
    const centerBtn = card.querySelector(`#btn-center-ch${i}`);
    const calBtn = card.querySelector(`#btn-cal-ch${i}`);

    // スライダー操作時
    slider.addEventListener('input', (e) => {
      const value = parseInt(e.target.value);
      valText.textContent = value;
      pwmValues[i] = value;
      publishPwmCommands();
    });

    // センターボタン押下時
    centerBtn.addEventListener('click', () => {
      slider.value = 1500;
      valText.textContent = 1500;
      pwmValues[i] = 1500;
      publishPwmCommands();
    });

    // キャリブレーションボタン押下時
    calBtn.addEventListener('click', () => {
      calibrateChannel(i, calBtn, valText, slider, centerBtn);
    });
  }

  // 接続ステータスUIの更新
  function updateConnectionUI(status) {
    if (status === 'connected') {
      badgeConnection.className = 'badge connected';
      badgeConnection.querySelector('.badge-icon').textContent = 'wifi';
      badgeConnection.querySelector('.badge-text').textContent = '接続中';
      
      txtStatus.textContent = '接続完了';
      txtStatus.className = 'status-value text-primary';
      
      btnConnect.disabled = true;
      btnDisconnect.disabled = false;
      btnPing.disabled = false;
      btnResetAll.disabled = false;
      
      // スライダー類を有効化
      for (let i = 0; i < 16; i++) {
        document.getElementById(`slider-ch${i}`).disabled = false;
        document.getElementById(`btn-center-ch${i}`).disabled = false;
        document.getElementById(`btn-cal-ch${i}`).disabled = false;
      }
    } else if (status === 'connecting') {
      badgeConnection.className = 'badge connecting';
      badgeConnection.querySelector('.badge-icon').textContent = 'sync';
      badgeConnection.querySelector('.badge-text').textContent = '接続中...';
      
      txtStatus.textContent = '接続試行中';
      txtStatus.className = 'status-value text-muted';
      
      btnConnect.disabled = true;
      btnDisconnect.disabled = true;
    } else {
      badgeConnection.className = 'badge disconnected';
      badgeConnection.querySelector('.badge-icon').textContent = 'wifi_off';
      badgeConnection.querySelector('.badge-text').textContent = '切断';
      
      txtStatus.textContent = '未接続';
      txtStatus.className = 'status-value text-muted';
      
      btnConnect.disabled = false;
      btnDisconnect.disabled = true;
      btnPing.disabled = true;
      btnResetAll.disabled = true;
      
      // スライダー類を無効化
      for (let i = 0; i < 16; i++) {
        document.getElementById(`slider-ch${i}`).disabled = true;
        document.getElementById(`btn-center-ch${i}`).disabled = true;
        document.getElementById(`btn-cal-ch${i}`).disabled = true;
      }
      
      // レイテンシ表示リセット
      txtLatency.textContent = '-- ms';
      stopPing();
    }
  }

  // ROS接続処理
  function connectROS() {
    const address = addressInput.value;
    updateConnectionUI('connecting');

    ros = new ROSLIB.Ros({
      url: address
    });

    ros.on('connection', () => {
      updateConnectionUI('connected');
      setupTopics();
    });

    ros.on('error', (error) => {
      console.error('ROS Connection Error:', error);
      updateConnectionUI('disconnected');
    });

    ros.on('close', () => {
      updateConnectionUI('disconnected');
    });
  }

  // ROS切断処理
  function disconnectROS() {
    if (ros) {
      ros.close();
    }
  }

  // トピックのセットアップ
  function setupTopics() {
    // PWM制御トピックパブリッシャー
    pwmTopic = new ROSLIB.Topic({
      ros: ros,
      name: '/navigator/pwm_commands',
      messageType: 'std_msgs/msg/Int16MultiArray'
    });

    // IMUトピックサブスクライバー
    imuTopic = new ROSLIB.Topic({
      ros: ros,
      name: '/navigator/imu',
      messageType: 'sensor_msgs/msg/Imu'
    });

    imuTopic.subscribe((message) => {
      // 加速度表示更新
      imuAccX.textContent = message.linear_acceleration.x.toFixed(3);
      imuAccY.textContent = message.linear_acceleration.y.toFixed(3);
      imuAccZ.textContent = message.linear_acceleration.z.toFixed(3);

      // 角速度表示更新
      imuGyroX.textContent = message.angular_velocity.x.toFixed(3);
      imuGyroY.textContent = message.angular_velocity.y.toFixed(3);
      imuGyroZ.textContent = message.angular_velocity.z.toFixed(3);
    });

    // レイテンシ測定用トピック
    pingTopic = new ROSLIB.Topic({
      ros: ros,
      name: '/navigator/ping',
      messageType: 'std_msgs/msg/Int64'
    });

    pongTopic = new ROSLIB.Topic({
      ros: ros,
      name: '/navigator/pong',
      messageType: 'std_msgs/msg/Int64'
    });

    pongTopic.subscribe((message) => {
      // 受信したタイムスタンプ値と現在時刻の差分から往復レイテンシを計算
      const now = Date.now();
      const sendTime = parseInt(message.data);
      const rtt = now - sendTime;
      txtLatency.textContent = `${rtt} ms`;
    });
  }

  // PWMコマンドのパブリッシュ
  function publishPwmCommands() {
    if (!ros || !pwmTopic) return;

    const message = new ROSLIB.Message({
      layout: {
        dim: [],
        data_offset: 0
      },
      data: pwmValues
    });
    pwmTopic.publish(message);
  }

  // 全リセット処理
  function resetAllPwm() {
    for (let i = 0; i < 16; i++) {
      const slider = document.getElementById(`slider-ch${i}`);
      const valText = document.getElementById(`val-ch${i}`);
      slider.value = 1500;
      valText.textContent = 1500;
      pwmValues[i] = 1500;
    }
    publishPwmCommands();
  }

  // レイテンシ測定の開始・停止
  function togglePing() {
    if (isPingRunning) {
      stopPing();
    } else {
      startPing();
    }
  }

  function startPing() {
    if (!ros || !pingTopic) return;
    isPingRunning = true;
    btnPing.innerHTML = '<span class="material-icons btn-icon">pause</span>レイテンシ測定停止';
    
    // 500ms周期でpingをパブリッシュ
    pingIntervalId = setInterval(() => {
      const now = Date.now();
      const message = new ROSLIB.Message({
        data: now
      });
      pingTopic.publish(message);
    }, 500);
  }

  function stopPing() {
    isPingRunning = false;
    btnPing.innerHTML = '<span class="material-icons btn-icon">transform</span>レイテンシ測定開始';
    if (pingIntervalId) {
      clearInterval(pingIntervalId);
      pingIntervalId = null;
    }
  }

  // 個別チャンネルのキャリブレーション処理 (2000 -> 1000 -> 1500)
  function calibrateChannel(i, calBtn, valText, slider, centerBtn) {
    if (!ros || !pwmTopic) return;

    // 操作不能にする
    slider.disabled = true;
    centerBtn.disabled = true;
    calBtn.disabled = true;

    // ステップ1: MIN (1100) を送信
    valText.textContent = "MIN 送信中 (電源ONしてください)";
    valText.style.color = "var(--primary-color)";
    slider.value = 1100;
    pwmValues[i] = 1100;
    publishPwmCommands();

    // 4.0秒後にステップ2へ (電源を入れてビープ音が鳴り終わるのを待つ)
    setTimeout(() => {
      // ステップ2: MAX (1900) を送信
      valText.textContent = "MAX 送信中...";
      valText.style.color = "var(--danger-color)";
      slider.value = 1900;
      pwmValues[i] = 1900;
      publishPwmCommands();

      // 4.0秒後にステップ3へ (最大値保存のビープ音が鳴るのを待つ)
      setTimeout(() => {
        // ステップ3: ニュートラル (1500) に戻す
        valText.textContent = "完了 (1500)";
        valText.style.color = "#34a853"; // Google Green
        slider.value = 1500;
        pwmValues[i] = 1500;
        publishPwmCommands();

        // 2秒後に表示を元に戻して操作を復旧
        setTimeout(() => {
          valText.textContent = "1500";
          valText.style.color = ""; // デフォルトに戻す
          slider.disabled = false;
          centerBtn.disabled = false;
          calBtn.disabled = false;
        }, 2000);

      }, 4000);

    }, 4000);
  }

  // ボタンイベントの登録
  btnConnect.addEventListener('click', connectROS);
  btnDisconnect.addEventListener('click', disconnectROS);
  btnResetAll.addEventListener('click', resetAllPwm);
  btnPing.addEventListener('click', togglePing);
});
