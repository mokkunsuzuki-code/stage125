QSP-125: Error-Resilient Quantum-Safe Protocol

Stage125: エラー設計 / 総合安定化（プロトコル完成版）

このリポジトリの `stage125` では、量子安全プロトコル QSP の
**エラー設計と総合安定化** を行ったバージョンを実装しています。

- Python 非同期 I/O（`asyncio`）ベース
- ハンドシェイク付き独自フレーミング（`QSP-125`）
- QKD キープールからの共通鍵消費（別ステージで生成された量子鍵を想定）
- TEXT 送受信の暗号化・復号
- ベンチマーク用クライアント
- fuzz（ランダムゴミデータ）による耐攻撃性テスト
- エラーコード / 不正フレーム拒否 / セッション管理の強化

---

## Features (Stage125)

### 1. プロトコルとフレーム構造

- `QSP-125` プロトコルバージョン
- 固定長ヘッダー + 可変長ペイロード
- フレーム種別:
  - `HANDSHAKE`
  - `TEXT`
  - `ERROR`
  - `CLOSE`
- `session_id`, `stream_id`, `seq` などをヘッダーに保持し、
  マルチストリーム + 信頼性制御の基礎を実装。

### 2. エラー設計

- 不正なフレーム / 足りないバイト列 / 想定外サイズを検出すると
  - `ERROR` フレーム送信（サーバー → クライアント）
  - ログにエラー理由を記録
  - セッションを安全にクローズ
- これにより、攻撃的な入力やバグによるクラッシュを防止。

### 3. セッション管理と再開

- 正常終了時は `CLOSE` フレーム＋ログ出力
- クライアントは再接続することで、新しいセッションとして通信を再開可能
- サーバーは、1 セッションの終了後もプロセスを維持し、
  次の接続を継続的に受け入れ。

### 4. rate-limit（過剰送信の抑制）

- 単位時間当たりのフレーム送信数・ペイロード量を計測
- 過剰な送信を検出した場合は、ログ出力・セッション切断などで防御

### 5. ベンチマーク

- `run_bench125_text.py`  
  - 指定回数、TEXT フレームを送信して応答時間を計測
  - クライアント側で総ラウンド数と経過時間をログ出力
- サーバー側では復号に成功した TEXT をログに記録し、
  セッションを正常クローズ。

### 6. fuzz（耐攻撃性）テスト

- `run_fuzz125.py`
  - `diagnostics.fuzz_tester.send_random_garbage()` を利用
  - ランダムサイズ / ランダム内容 / 途中切断 などの
    「壊れたフレーム」を連続送信
- サーバー側では:
  - `IncompleteReadError` や「payload too short」などの異常を検出
  - 例外をログに記録したうえでセッションを安全にクローズ
  - サーバープロセス自体は落ちずに待ち受け継続
- これにより、実際の攻撃やノイズを想定した耐久テストを実施。

---

## Directory Structure (Stage125)

```text
stage125/
  ├── api/
  │   ├── qsp_client_async.py   # 非同期クライアント実装
  │   └── qsp_server_async.py   # 非同期サーバー実装
  ├── transport/
  │   └── message_frame.py      # フレーム構造・encode/decode
  ├── diagnostics/
  │   └── fuzz_tester.py        # fuzz テスト用ユーティリティ
  ├── run_server125.py          # サーバー起動スクリプト
  ├── run_client125.py          # 単発 TEXT 送信用クライアント
  ├── run_bench125_text.py      # TEXT ベンチマーク
  ├── run_fuzz125.py            # fuzz 耐久テスト
  └── README.md                 # このファイル
※ 実際のファイル構成に合わせて適宜調整してください。

Requirements
Python 3.10+

仮想環境推奨（venv / virtualenv など）

主要パッケージ（例）:

bash
コードをコピーする
pip install cryptography
※ そのほか、このプロジェクトで使用しているパッケージがあれば追加してください。

How to Run
1. サーバー起動
bash
コードをコピーする
cd stage125
python3 run_server125.py
ターミナルに

Stage125 server started on ...

Client connected from 127.0.0.1

などが表示されれば成功です。

2. 単発クライアント（TEXT）
別ターミナルで:

bash
コードをコピーする
cd stage125
python3 run_client125.py
期待される挙動:

クライアント側:

Handshake sent ...

TEXT sent sid=1, seq=1, bytes=...

Connection closed

サーバー側:

Handshake received ...

TEXT decrypted from 127.0.0.1: "Hello from Stage125 client!"

Session closed / Client disconnected normally

3. ベンチマーク
bash
コードをコピーする
cd stage125
python3 run_bench125_text.py
複数ラウンド分の TEXT 送受信を行い、

最後に Benchmark ... sec のような結果が表示されます。

4. fuzz（耐久）テスト
bash
コードをコピーする
cd stage125
python3 run_fuzz125.py
fuzz クライアント側:

[FUZZ] [INFO] [ROUND n] mode=... が複数ラウンド表示されます。

サーバー側:

IncompleteReadError や「payload too short」などのログが出ますが、

サーバープロセスは落ちず、各セッションをクローズして処理を継続します。

これは 異常データを正しく検出して防御できている ことを意味します。

Level / Positioning
Stage125 は、

独自プロトコル（QSP-125）の

エラー設計・耐攻撃性・安定性まで含めた

実運用レベルの完成版 を目指したステージです。

やっている内容は、QUIC や TLS などのプロトコル実装が行う:

フレーム設計

エラー処理

rate-limit

fuzz による負荷・攻撃テスト

と同じレイヤーの技術になります。

License
このステージのソースコードは MIT License で提供されます。

text
コードをコピーする
Copyright (c) 2025 Motohiro Suzuki