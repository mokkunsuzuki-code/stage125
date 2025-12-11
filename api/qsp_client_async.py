# api/qsp_client_async.py
from __future__ import annotations

import asyncio
import json
import time
import uuid
from enum import Enum
from typing import Dict, Optional

from diagnostics.logging_config import get_logger
from qsp_core.qsp_108_protocol import (
    QSP108Ciphertext,
    qsp108_encrypt,
)
from transport.message_frame import (
    QSPFrameHeader,
    QSPFrameType,
    encode_frame,
    decode_error_payload,
    ErrorCode,
)

logger = get_logger(__name__, "CLIENT")

DEBUG_KEY = b"\x11" * 32  # Stage125: まずは固定鍵で動作確認


class SessionState(Enum):
    INIT = "INIT"
    HANDSHAKE_SENT = "HANDSHAKE_SENT"
    ESTABLISHED = "ESTABLISHED"
    CLOSING = "CLOSING"
    CLOSED = "CLOSED"


class QSPClientAsync:
    """
    Stage125 クライアント

    - Handshake フレーム送信
    - TEXT (MSG) フレーム送信
    - ERROR フレームの受信（任意）
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 9025) -> None:
        self.host = host
        self.port = port
        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self.state: SessionState = SessionState.INIT
        self._seq: Dict[int, int] = {}
        self.session_id: Optional[str] = None  # 再開用（簡易版）

    def _next_seq(self, stream_id: int) -> int:
        self._seq[stream_id] = self._seq.get(stream_id, 0) + 1
        return self._seq[stream_id]

    async def connect(self) -> None:
        self.reader, self.writer = await asyncio.open_connection(self.host, self.port)
        self.state = SessionState.INIT

        # Handshake 送信
        self.session_id = self.session_id or str(uuid.uuid4())
        handshake = {
            "client_id": str(uuid.uuid4()),
            "protocol": "QSP-125",
            "timestamp": time.time(),
            "session_id": self.session_id,
        }
        payload = json.dumps(handshake).encode("utf-8")
        header = QSPFrameHeader(
            version=1,
            frame_type=QSPFrameType.HANDSHAKE,
            stream_id=0,
            seq=0,
            payload_len=len(payload),
        )
        self.writer.write(encode_frame(header, payload))
        await self.writer.drain()
        self.state = SessionState.HANDSHAKE_SENT
        logger.info(f"Handshake sent: {handshake}")

    async def send_text(self, message: str, stream_id: int = 1) -> None:
        if self.writer is None:
            raise RuntimeError("Not connected")

        if self.state not in (SessionState.HANDSHAKE_SENT, SessionState.ESTABLISHED):
            raise RuntimeError(f"Invalid state for send_text: {self.state}")

        cipher: QSP108Ciphertext = qsp108_encrypt(message.encode("utf-8"), DEBUG_KEY)
        payload = cipher.iv + cipher.ciphertext + cipher.tag

        seq = self._next_seq(stream_id)
        header = QSPFrameHeader(
            version=1,
            frame_type=QSPFrameType.MSG,
            stream_id=stream_id,
            seq=seq,
            payload_len=len(payload),
        )
        self.writer.write(encode_frame(header, payload))
        await self.writer.drain()
        self.state = SessionState.ESTABLISHED
        logger.info(f"TEXT sent sid={stream_id}, seq={seq}, bytes={len(payload)}")

    async def recv_error_once(self) -> None:
        """
        任意: サーバから ERROR フレームが返ってくるか確認したい場合に使う。
        """
        if self.reader is None:
            return
        try:
            header_bytes = await self.reader.readexactly(8)
        except Exception:
            return  # そのまま終了

        # ERROR 以外が来た場合も詳細には扱わずスキップ
        from transport.message_frame import _HEADER_STRUCT, QSPFrameHeader, QSPFrameType

        version, frame_type, stream_id, seq, payload_len = _HEADER_STRUCT.unpack(
            header_bytes
        )
        payload = await self.reader.readexactly(payload_len)
        if QSPFrameType(frame_type) == QSPFrameType.ERROR:
            code, detail = decode_error_payload(payload)
            logger.error(f"ERROR received: code={code.name} detail={detail}")

    async def close(self) -> None:
        if self.writer:
            try:
                self.writer.close()
                await self.writer.wait_closed()
            finally:
                self.state = SessionState.CLOSED
                logger.info("Connection closed")
