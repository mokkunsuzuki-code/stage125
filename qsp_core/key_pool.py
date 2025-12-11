# qsp_core/key_pool.py
"""
Stage123: QKD Key Pool

- QKDKeyPool : QKDKeySource から鍵をまとめて取得し、1 本ずつ消費するプール
"""

from __future__ import annotations

from typing import List

from qsp_core.key_source import QKDKeySource, QKDKeySourceType, create_qkd_source


class QKDKeyPool:
    """
    QKD 鍵のプール管理クラス。

    ・初期化時に N 本まとめて取得
    ・consume_key() で 1 本ずつ取り出し
    ・足りなくなったら自動で補充
    """

    def __init__(
        self,
        qkd_source: QKDKeySource,
        initial_pool_size: int = 256,
        refill_threshold: int = 32,
    ) -> None:
        self.qkd_source = qkd_source
        self.initial_pool_size = initial_pool_size
        self.refill_threshold = refill_threshold

        self._pool: List[bytes] = []
        self._refill(self.initial_pool_size)

    # ------------------------------------------------------------------ #

    def _refill(self, num_keys: int) -> None:
        """内部用: num_keys 本の鍵を追加で取得してプールに足す"""
        new_keys = self.qkd_source.get_keys(num_keys)
        self._pool.extend(new_keys)

    def consume_key(self) -> bytes:
        """
        プールから 1 本取り出して返す。
        足りなくなりそうなら自動補充する。
        """
        if not self._pool:
            # 完全に空になった場合も補充
            self._refill(self.initial_pool_size)
        elif len(self._pool) < self.refill_threshold:
            # 残りが少なくなったらバックグラウンドで足すイメージ（ここでは同期で足す）
            self._refill(self.initial_pool_size)

        return self._pool.pop(0)

    def __len__(self) -> int:
        return len(self._pool)


__all__ = [
    "QKDKeyPool",
    "QKDKeySource",
    "QKDKeySourceType",
    "create_qkd_source",
]
