# run_server125.py
"""
Stage125 サーバ起動スクリプト
"""

import asyncio

from api.qsp_server_async import QSPServerAsync


async def main() -> None:
    server = QSPServerAsync()
    await server.start()


if __name__ == "__main__":
    asyncio.run(main())
