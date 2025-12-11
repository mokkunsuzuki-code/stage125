# qsp_core/qsp_108_protocol.py
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


@dataclass
class QSP108Ciphertext:
    iv: bytes
    ciphertext: bytes
    tag: bytes


def qsp108_encrypt(
    plaintext: bytes,
    key: bytes,
    associated_data: Optional[bytes] = None,
) -> QSP108Ciphertext:
    aesgcm = AESGCM(key)
    iv = os.urandom(12)
    ct_all = aesgcm.encrypt(iv, plaintext, associated_data)
    return QSP108Ciphertext(iv=iv, ciphertext=ct_all[:-16], tag=ct_all[-16:])


def qsp108_decrypt(
    key: bytes,
    cipher: QSP108Ciphertext,
    associated_data: Optional[bytes] = None,
) -> bytes:
    aesgcm = AESGCM(key)
    ct_all = cipher.ciphertext + cipher.tag
    return aesgcm.decrypt(cipher.iv, ct_all, associated_data)
