# Byterex API

MacにUSB接続したSO-101フォロワーの位置を取得するFastAPIです。標準設定では実機接続が無効になっています。Python 3.10以上を使用します。

## 実機なしで起動する

リポジトリルートから実行します。

```sh
python -m pip install -e "./api[dev]"
python -m pytest api/tests
python -m uvicorn byterex.main:app --host 127.0.0.1 --port 8000 --workers 1
```

別のターミナルから確認します。

```sh
curl -fsS http://127.0.0.1:8000/v1/health
curl -fsS http://127.0.0.1:8000/v1/state
```

`GET /v1/health` はAPIが応答できるときに `{"status":"ok"}` を返します。機器側の状態は `GET /v1/state` で確認します。

| フィールド | 内容 |
| --- | --- |
| `connection` | `disabled`（無効）、`disconnected`（未接続・切断）、`connecting`（接続処理中）、`connected`（バス接続と校正の確認済み） |
| `measurement_status` | `unavailable`（取得実績なし）、`fresh`（接続中で有効な観測）、`stale`（切断・読み取り失敗・取得後の経過時間超過） |
| `joints` | 最後に取得した各関節の `name`、`value`、`unit`。取得前は空配列 |
| `last_observed_at` | 最後に全関節を取得した時刻（UTC）。取得前は `null` |
| `connection_error` / `read_error` | 接続・解放時のエラーと読み取り時のエラー。該当するエラーがなければ `null` |

現在の位置として使えるのは `measurement_status` が `fresh` の場合です。`stale` の場合も確認用に前回の値と取得時刻を返します。通信が止まって読み取りが戻らない場合も、経過時間がしきい値に達すると `stale` になります。接続や読み取りが失敗した場合はポートを閉じ、最低1秒待って再接続します。ポートの解放自体が失敗した場合は、エラーを保持して自動再接続を停止します。

## Macの既存conda環境で実機を確認する

1. リポジトリルートで、使用中のLeRobotのバージョンを確認します。この実装の実機用依存はLeRobot 0.4.4とFeetech Servo SDK 1.0.0です。既存環境が別バージョンの場合は、テレオペ環境を維持するためにconda環境を複製し、複製側で次のインストール手順を実行できます。

   ```sh
   conda activate lerobot
   python -m pip show lerobot feetech-servo-sdk
   python -m pip install -e "./api[so101]"
   ```

2. `cp api/.env.example api/.env` を実行し、次を設定します。USBポートは接続先のMacで確認した値に置き換えます。

   ```dotenv
   BYTEREX_SO101_ENABLED=true
   BYTEREX_SO101_PORT=/dev/tty.usbmodem5B7B0160911
   BYTEREX_SO101_ID=byterex_follower_arm
   BYTEREX_SO101_CALIBRATION_DIR=/absolute/path/to/calibration/directory
   ```

   校正ディレクトリには、既存の `byterex_follower_arm.json` があるフォルダを指定します。ディレクトリを省略すると、LeRobot 0.4.4は既定で `~/.cache/huggingface/lerobot/calibration/robots/so_follower/` を参照します（`HF_LEROBOT_HOME` などで変更可能）。別バージョンで作成したファイルが `robots/so101_follower/` などにある場合も、ファイルのあるディレクトリを直接指定できます。観測の間隔と有効期間は、それぞれ `BYTEREX_POLL_INTERVAL_SECONDS`（既定0.25秒）と `BYTEREX_STALE_AFTER_SECONDS`（既定2秒）で調整できます。

3. USBポートを使っているテレオペやPythonセッションを終了し、アームを安定した姿勢に置きます。ポートを開くプロセスが一つになるように、Uvicornを1ワーカーで起動します。

   ```sh
   python -m uvicorn byterex.main:app --host 127.0.0.1 --port 8000 --workers 1 --env-file api/.env
   ```

4. 別のターミナルで `curl -fsS http://127.0.0.1:8000/v1/state` を実行し、`connected`、`fresh`、UTC時刻と6関節の値を確認します。`shoulder_pan`、`shoulder_lift`、`elbow_flex`、`wrist_flex`、`wrist_roll` の単位は度（`deg`）、`gripper` は校正範囲内の正規化値（`%`、0〜100）です。校正エラーの場合は `connection_error` に表示されたファイルと実機への校正の適用を確認します。USB接続を失った場合は前回値が `stale` になり、読み取り失敗が検出されると `read_error` が入ります。終了時は Ctrl+C でワーカーの終了とポートの解放を待ちます。

### LeRobotの接続処理

LeRobot 0.4.4の `SO101Follower.connect(calibrate=False)` でも、`configure()` はモーターの動作モードや係数などを書き込み、トルクを一時解除してから有効化します。このAPIは `SO101Follower` が構築するFeetechバスを開き、モーターの応答・ファームウェアと既存校正の一致を確認し、`Present_Position` を同期読み取りします。校正ファイルの欠損・不備やモーター側との不一致は接続エラーになります。校正やトルク設定の変更を伴わず、切断時はシリアルポートを閉じます。

[LeRobot 0.4.4のフォロワー実装](https://github.com/huggingface/lerobot/blob/v0.4.4/src/lerobot/robots/so_follower/so_follower.py) · [バス実装](https://github.com/huggingface/lerobot/blob/v0.4.4/src/lerobot/motors/motors_bus.py) · [Feetech実装](https://github.com/huggingface/lerobot/blob/v0.4.4/src/lerobot/motors/feetech/feetech.py)
