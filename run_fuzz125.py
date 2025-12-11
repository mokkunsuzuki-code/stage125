# run_fuzz125.py
"""
Stage125 fuzz テスト実行スクリプト
"""

import asyncio

from diagnostics.fuzz_tester import send_random_garbage


async def main() -> None:
    await send_random_garbage(rounds=20)


if __name__ == "__main__":
    asyncio.run(main())
