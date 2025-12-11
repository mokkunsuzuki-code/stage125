# diagnostics/bench_runner.py
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Callable, List


@dataclass
class BenchResult:
    total: int
    success: int = 0
    failed: int = 0
    latencies: List[float] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


async def run_text_benchmark(
    create_client: Callable[[], "QSPClientAsync"],
    num_messages: int = 30,
    message: str = "Hello from Stage125 benchmark",
) -> BenchResult:
    """
    クライアントを何度も生成して TEXT を送信し、
    レイテンシと成功/失敗を集計する。
    """
    result = BenchResult(total=num_messages)

    for _ in range(num_messages):
        client = create_client()
        start = time.perf_counter()
        try:
            await client.connect()
            await client.send_text(message)
            await client.close()
        except Exception as e:
            result.failed += 1
            result.errors.append(str(e))
        else:
            result.success += 1
            latency = time.perf_counter() - start
            result.latencies.append(latency)

    return result
