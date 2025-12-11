# transport/message_frame.py
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import Tuple


class QSPFrameType(IntEnum):
    HANDSHAKE = 1
    MSG = 2
    FILE = 3
    ERROR = 0xEE  # Stage125: エラーフレーム


class ErrorCode(IntEnum):
    INVALID_FRAME = 0x01
    DECRYPT_FAIL = 0x02
    UNSUPPORTED_VERSION = 0x03
    REPLAY_ATTACK = 0x04
    RATE_LIMITED = 0x05
    TIMEOUT = 0x06
    SESSION_EXPIRED = 0x07
    FUZZ_INVALID_DATA = 0x08


@dataclass
class QSPFrameHeader:
    version: int
    frame_type: QSPFrameType
    stream_id: int
    seq: int
    payload_len: int


_HEADER_STRUCT = struct.Struct("!BBBBI")  # v, type, sid, seq, len


def encode_frame(header: QSPFrameHeader, payload: bytes) -> bytes:
    if len(payload) != header.payload_len:
        raise ValueError(
            f"payload_len mismatch: header={header.payload_len}, actual={len(payload)}"
        )
    head = _HEADER_STRUCT.pack(
        header.version,
        int(header.frame_type),
        header.stream_id,
        header.seq,
        header.payload_len,
    )
    return head + payload


async def decode_frame(reader) -> Tuple[QSPFrameHeader, bytes]:
    """
    フレームヘッダとペイロードを読み込む。
    ここでは最低限の検証のみ行い、詳細バリデーションは上位で実施。
    """
    header_bytes = await reader.readexactly(_HEADER_STRUCT.size)
    version, frame_type, stream_id, seq, payload_len = _HEADER_STRUCT.unpack(
        header_bytes
    )
    if payload_len < 0:
        raise ValueError("Negative payload_len")
    payload = await reader.readexactly(payload_len)
    header = QSPFrameHeader(
        version=version,
        frame_type=QSPFrameType(frame_type),
        stream_id=stream_id,
        seq=seq,
        payload_len=payload_len,
    )
    return header, payload


# ---------- ERROR payload helpers ----------


def encode_error_payload(code: ErrorCode, detail: str) -> bytes:
    detail_bytes = detail.encode("utf-8")
    return bytes([code]) + struct.pack("!I", len(detail_bytes)) + detail_bytes


def decode_error_payload(payload: bytes) -> Tuple[ErrorCode, str]:
    if len(payload) < 5:
        raise ValueError("ERROR payload too short")
    code_value = payload[0]
    (detail_len,) = struct.unpack("!I", payload[1:5])
    if 5 + detail_len > len(payload):
        raise ValueError("ERROR detail_len mismatch")
    detail_bytes = payload[5 : 5 + detail_len]
    return ErrorCode(code_value), detail_bytes.decode("utf-8")
