QSP Stage125: Error Design & Reliability Architecture
Author: Motohiro Suzuki
Version: Draft 1.0 (2025)

📄 MIT License

Copyright (c) 2025 Motohiro Suzuki

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the “Software”), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

🎯 1. 目的（Purpose）

Stage125 の目的は：

QSP プロトコルに正式なエラー設計・耐攻撃性・接続管理を導入し、
“実運用レベルの完成版プロトコル” に仕上げること。

Stage124 で確認済み：

通信成功率 100%

暗号層正常

ベンチマーク正常

ログ基盤・診断基盤完成

これらを土台に 本格的なプロトコル設計へ進む段階。

🧩 2. 実装内容（Implementation Overview）

Stage125 は以下の 7 要素で構成する。

2-1. ERROR フレームの正式導入（Error Frame）
FrameType = 0xEE
ERROR_FRAME {
    version        (1 byte)
    frame_type     (1 byte = 0xEE)
    error_code     (1 byte)
    detail_len     (4 bytes)
    detail         (variable)
}

エラーコード一覧
Code	名称	内容
0x01	INVALID_FRAME	フレーム構造が不正
0x02	DECRYPT_FAIL	復号エラー / MAC不一致
0x03	UNSUPPORTED_VERSION	バージョン不一致
0x04	REPLAY_ATTACK	seq 重複・逆行
0x05	RATE_LIMITED	レート超過
0x06	TIMEOUT	タイムアウト
0x07	SESSION_EXPIRED	セッション終了後のフレーム
0x08	FUZZ_INVALID_DATA	fuzz攻撃による異常データ
2-2. クローズ理由（Close Reason）
正常終了（Normal）

CLOSE_NORMAL
→ クライアント/サーバが正常終了

異常終了（Abnormal）

CLOSE_ERROR

CLOSE_TIMEOUT

CLOSE_PROTOCOL_VIOLATION

CLOSE_RATE_LIMIT

CLOSE_FUZZ_DETECTED

ログは Stage124 logging を使用し：

[ST125][SERVER][CLOSE][CLOSE_RATE_LIMIT] details...


のように明確化。

2-3. セッション再開（Session Resume）

QUIC Lite の 0-RTT の考え方を導入。

Handshake 時に session_id を発行
{
  client_id,
  protocol,
  session_id: UUID4,
  timestamp
}

Resume 手順

クライアントは接続時に session_id を送信

サーバが session table に存在するか確認

存在 → bypass handshake で即 ESTABLISHED

不存在 → 通常 handshake

2-4. 不正フレーム拒否（Frame Validation）

以下のチェックに失敗すると ERROR_FRAME を返して切断。

payload_len が実際と一致しない

seq が逆行または負数

frame_type が未知

version mismatch

HANDSHAKE前に MSG

CLOSING/CLOSED 状態でフレーム到着

stream_id が範囲外

2-5. Rate-Limit（過剰送信禁止）

1 秒あたりの許可フレーム数を設定：

LIMIT = 50 frames/sec


違反時：

ERROR(rate-limited) を返す

CLOSE_RATE_LIMIT で接続終了

さらに spam攻撃を受けてもプロトコルが落ちない状態にする。

2-6. Fuzz攻撃耐性（Fuzz Testing）
想定する異常フレーム

ランダムbytes

header破壊

大量の0xFFフレーム

seq の乱高下

version mismatch

不正な payload_len

改ざんした AES-GCM データ

プロトコルの要求

crash しない

ERROR_FRAME を返す

ログに "FUZZ_INVALID_DATA" を記録する

状態遷移を壊さない

これにより 攻撃に強いプロトコルに進化する。

2-7. State Machine（状態機械）の正式定義）
INIT
 ↓
HANDSHAKE_SENT
 ↓
ESTABLISHED
 ↓
CLOSING
 ↓
CLOSED


各状態で許可されるフレームを明確化。

例：

INIT → MSGは禁止（INVALID_FRAME）

CLOSED → 何も受けない（SESSION_EXPIRED）

CLOSING → すべて破棄

これによりプロトコルが「一貫性のある動作」を保証する。

🎉 3. 完了基準（Completion Criteria）

ERROR_FRAME 実装済

全フレームのバリデーション

レート制限

Replay攻撃耐性

Fuzz攻撃でクラッシュしない

正常/異常終了がログ分離ができる

セッション再開が動作

Stage124 のベンチが全成功

QKD 統合を受け入れられる状態になる

⭐ 4. Stage125 完成後のプロトコル強度

QUIC/TLS の簡易版レベルに昇格

攻撃耐性が大幅に向上

正式なプロトコルとして “外部に公開できる状態” になる

大学・企業・研究機関に提出しても問題ない品質