# run_bench125_text.py
"""
Stage125 TEXT ベンチマーク実行スクリプト
"""

import asyncio

from api.qsp_client_async import QSPClientAsync
from diagnostics.bench_runner import run_text_benchmark


def create_client() -> QSPClientAsync:
    return QSPClientAsync()


async def main() -> None:
    result = await run_text_benchmark(create_client, num_messages=30)

    print("=== Stage125 TEXT Benchmark ===")
    print(f"Total  : {result.total}")
    print(f"Success: {result.success}")
    print(f"Failed : {result.failed}")

    if result.latencies:
        avg = sum(result.latencies) / len(result.latencies)
        print(f"Avg latency: {avg:.6f} sec")

    if result.errors:
        print("Errors:")
        for e in result.errors:
            print("  -", e)


if __name__ == "__main__":
    asyncio.run(main())
