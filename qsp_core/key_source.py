# qsp_core/key_source.py
"""
Stage123: QKD 鍵ソース定義

- QKDKeySourceType : 鍵の取得方法 (SIMULATED / LOCAL_FILE / API / HARDWARE)
- QKDKeySource     : 実際に鍵を取り出すクラス
- create_qkd_source: ソース種別とパラメータから QKDKeySource を作成
"""

from __future__ import annotations

import os
from enum import Enum
from pathlib import Path
from typing import List, Optional


DEFAULT_KEY_LEN = 32


class QKDKeySourceType(str, Enum):
    """QKD 鍵の取得方法の種類"""

    SIMULATED = "simulated"     # os.urandom で疑似 QKD 鍵を生成
    LOCAL_FILE = "local_file"   # ローカルのバイナリファイルから読み出し
    API = "api"                 # 将来拡張用: QKD デーモン API から取得
    HARDWARE = "hardware"       # 将来拡張用: 専用ハードウェアから取得


class QKDKeySource:
    """
    実際に鍵バイト列を取り出すクラス

    他のコードからは:
        source = QKDKeySource(...)
        keys = source.get_keys(10)  # List[bytes]
    のように使います。
    """

    def __init__(
        self,
        source_type: QKDKeySourceType,
        key_len: int = DEFAULT_KEY_LEN,
        local_file_path: Optional[Path] = None,
    ) -> None:
        self.source_type = source_type
        self.key_len = key_len
        self.local_file_path = local_file_path

        # LOCAL_FILE のときだけファイルチェック
        if self.source_type == QKDKeySourceType.LOCAL_FILE:
            if self.local_file_path is None:
                raise ValueError("LOCAL_FILE では local_file_path が必要です。")
            if not self.local_file_path.exists():
                raise FileNotFoundError(
                    f"QKD 鍵ファイルが見つかりません: {self.local_file_path}"
                )

    # ---- メイン API -----------------------------------------------------

    def get_keys(self, num_keys: int) -> List[bytes]:
        """
        num_keys 本の鍵を取得して返す。
        失敗したら例外を投げる。
        """

        if self.source_type == QKDKeySourceType.SIMULATED:
            # 疑似 QKD: ランダムバイトを生成
            return [os.urandom(self.key_len) for _ in range(num_keys)]

        if self.source_type == QKDKeySourceType.LOCAL_FILE:
            return self._get_keys_from_file(num_keys)

        # まだ実装していないソース種別は、とりあえず SIMULATED と同様に動かす
        # （将来ここに API / HARDWARE 実装を追加する）
        return [os.urandom(self.key_len) for _ in range(num_keys)]

    # ---- 内部ヘルパー ---------------------------------------------------

    def _get_keys_from_file(self, num_keys: int) -> List[bytes]:
        assert self.local_file_path is not None

        keys: List[bytes] = []

        with self.local_file_path.open("rb") as f:
            while len(keys) < num_keys:
                chunk = f.read(self.key_len)
                if not chunk or len(chunk) < self.key_len:
                    break
                keys.append(chunk)

        if not keys:
            raise ValueError(
                f"QKD 鍵ファイル {self.local_file_path} から鍵を読み出せませんでした。"
            )

        return keys


def create_qkd_source(
    source_type: QKDKeySourceType,
    key_len: int = DEFAULT_KEY_LEN,
    local_file_path: Optional[Path] = None,
) -> QKDKeySource:
    """
    他のモジュールから使うファクトリ関数。

    例:
        source = create_qkd_source(QKDKeySourceType.SIMULATED, key_len=32)
    """
    return QKDKeySource(
        source_type=source_type,
        key_len=key_len,
        local_file_path=local_file_path,
    )
