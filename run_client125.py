# run_client125.py
"""
Stage125 クライアント起動スクリプト

1. サーバへ接続 & Handshake
2. TEXT を1回送信
"""

import asyncio

from api.qsp_client_async import QSPClientAsync


async def main() -> None:
    client = QSPClientAsync()
    await client.connect()
    await client.send_text("Hello from Stage125 client!")
    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
