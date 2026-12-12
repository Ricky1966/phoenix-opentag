"""Python interface to the shared Phoenix OpenPrintTag decoder."""

import ctypes as C
import json
import re
from pathlib import Path
from functools import lru_cache


class TagDecodeError(ValueError):
    def __init__(self, code):
        self.code = code
        messages = {
            1: "Incomplete tag data",
            2: "Invalid tag",
            3: "Not an OpenPrintTag",
            4: "Invalid parameters",
            5: "Output buffer too small",
            6: "Internal decoder error",
        }
        super().__init__(messages.get(code, f"Unknown error {code}"))


@lru_cache(maxsize=1)
def _load_decoder():
    path = Path(__file__).with_name("libphoenix_tag_parser.so")
    lib = C.CDLL(str(path))

    decode = lib.phoenix_decode_tag

    decode.argtypes = [
        C.POINTER(C.c_uint8),
        C.c_size_t,
        C.c_char_p,
        C.c_char_p,
        C.c_char_p,
        C.POINTER(C.c_char),
        C.c_size_t,
    ]

    decode.restype = C.c_int

    return lib, decode


def decode_tag(
    data: bytes,
    uid: str,
    *,
    reader_id: str,
    firmware: str,
) -> dict:
    """Decode raw Type 5 data using a canonical NFC-V UID."""

    if not data:
        raise TagDecodeError(1)

    if not re.fullmatch(r"[0-9A-F]{16}", uid):
        raise TagDecodeError(4)

    if "\0" in reader_id or "\0" in firmware:
        raise TagDecodeError(4)

    lib, decode = _load_decoder()

    raw = (C.c_uint8 * len(data)).from_buffer_copy(data)
    output = C.create_string_buffer(4096)

    result = decode(
        raw,
        len(data),
        uid.encode("ascii"),
        reader_id.encode("utf-8"),
        firmware.encode("utf-8"),
        output,
        len(output),
    )

    if result != 0:
        raise TagDecodeError(result)

    return json.loads(output.value.decode("utf-8"))
