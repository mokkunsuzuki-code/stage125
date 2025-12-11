# diagnostics/fuzz_tester.py
from __future__ import annotations

import asyncio
import os
import random

from diagnostics.logging_config import get_logger

logger = get_logger(__name__, "FUZZ")


async def send_random_garbage(host: str = "127.0.0.1", port: int = 9025, rounds: int = 20):
    """
    サーバに対してランダムなバイト列や壊れたフレームを送りつける。
    目的：サーバがクラッシュせず、適切に接続を閉じるか確認すること。
    """
    for i in range(rounds):
        try:
            reader, writer = await asyncio.open_connection(host, port)
        except Exception as e:
            logger.error(f"[ROUND {i}] connection failed: {e}")
            continue

        mode = random.choice(["random_bytes", "short_header", "bad_len"])
        logger.info(f"[ROUND {i}] mode={mode}")

        if mode == "random_bytes":
            garbage = os.urandom(random.randint(1, 64))
            writer.write(garbage)

        elif mode == "short_header":
            # ヘッダより短いデータを送る
            writer.write(b"\x01\x02\x03")

        elif mode == "bad_len":
            # payload_len が異常に大きいヘッダを送る
            # version=1, type=MSG(2), sid=1, seq=0, len=999999
            writer.write(b"\x01\x02\x01\x00" + (999999).to_bytes(4, "big"))

        await writer.drain()
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass

        await asyncio.sleep(0.05)
