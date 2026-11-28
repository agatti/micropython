"""
Single-filed, slightly cut-down, and somewhat more MicroPython-friendly
version of the `python-qrcode` Python package, available from
https://github.com/lincolnloop/python-qrcode.
"""

import array
import re
import sys

from micropython import const

try:
    from bisect import bisect_left
except ImportError:
    # Straight from MicroPython's stdlib.
    def bisect_left(a, x, lo=0, hi=None):
        if lo < 0:
            raise ValueError("lo must be non-negative")
        if hi is None:
            hi = len(a)
        while lo < hi:
            mid = (lo + hi) // 2
            if a[mid] < x:
                lo = mid + 1
            else:
                hi = mid
        return lo


ERROR_CORRECT_H = const(2)
ERROR_CORRECT_L = const(1)
ERROR_CORRECT_M = const(0)
ERROR_CORRECT_Q = const(3)


RS_BLOCK_OFFSET = const((1, 0, 3, 2))


class DataOverflowError(Exception): ...


rsPoly_LUT = {
    7: const(b"\x01\x7f\x7a\x9a\xa4\x0b\x44\x75"),
    10: const(b"\x01\xd8\xc2\x9f\x6f\xc7\x5e\x5f\x71\x9d\xc1"),
    13: const(b"\x01\x89\x49\xe3\x11\xb1\x11\x34\x0d\x2e\x2b\x53\x84\x78"),
    15: const(b"\x01\x1d\xc4\x6f\xa3\x70\x4a\x0a\x69\x69\x8b\x84\x97\x20\x86\x1a"),
    16: const(b"\x01\x3b\x0d\x68\xbd\x44\xd1\x1e\x08\xa3\x41\x29\xe5\x62\x32\x24\x3b"),
    17: const(b"\x01\x77\x42\x53\x78\x77\x16\xc5\x53\xf9\x29\x8f\x86\x55\x35\x7d\x63\x4f"),
    18: const(b"\x01\xef\xfb\xb7\x71\x95\xaf\xc7\xd7\xf0\xdc\x49\x52\xad\x4b\x20\x43\xd9\x92"),
    20: const(
        b"\x01\x98\xb9\xf0\x05\x6f\x63\x06\xdc\x70\x96\x45\x24\xbb\x16\xe4\xc6\x79\x79\xa5\xae"
    ),
    22: const(
        b"\x01\x59\xb3\x83\xb0\xb6\xf4\x13\xbd\x45\x28\x1c\x89\x1d\x7b\x43\xfd\x56\xda\xe6\x1a"
        b"\x91\xf5"
    ),
    24: const(
        b"\x01\x7a\x76\xa9\x46\xb2\xed\xd8\x66\x73\x96\xe5\x49\x82\x48\x3d\x2b\xce\x01\xed\xf7"
        b"\x7f\xd9\x90\x75"
    ),
    26: const(
        b"\x01\xf6\x33\xb7\x04\x88\x62\xc7\x98\x4d\x38\xce\x18\x91\x28\xd1\x75\xe9\x2a\x87\x44"
        b"\x46\x90\x92\x4d\x2b\x5e"
    ),
    28: const(
        b"\x01\xfc\x09\x1c\x0d\x12\xfb\xd0\x96\x67\xae\x64\x29\xa7\x0c\xf7\x38\x75\x77\xe9\x7f"
        b"\xb5\x64\x79\x93\xb0\x4a\x3a\xc5"
    ),
    30: const(
        b"\x01\xd4\xf6\x4d\x49\xc3\xc0\x4b\x62\x05\x46\x67\xb1\x16\xd9\x8a\x33\xb5\xf6\x48\x19"
        b"\x12\x2e\xe4\x4a\xd8\xc3\x0b\x6a\x82\x96"
    ),
}


EXP_TABLE = const(
    b"\x01\x02\x04\x08\x10\x20\x40\x80\x1d\x3a\x74\xe8\xcd\x87\x13\x26"
    b"\x4c\x98\x2d\x5a\xb4\x75\xea\xc9\x8f\x03\x06\x0c\x18\x30\x60\xc0"
    b"\x9d\x27\x4e\x9c\x25\x4a\x94\x35\x6a\xd4\xb5\x77\xee\xc1\x9f\x23"
    b"\x46\x8c\x05\x0a\x14\x28\x50\xa0\x5d\xba\x69\xd2\xb9\x6f\xde\xa1"
    b"\x5f\xbe\x61\xc2\x99\x2f\x5e\xbc\x65\xca\x89\x0f\x1e\x3c\x78\xf0"
    b"\xfd\xe7\xd3\xbb\x6b\xd6\xb1\x7f\xfe\xe1\xdf\xa3\x5b\xb6\x71\xe2"
    b"\xd9\xaf\x43\x86\x11\x22\x44\x88\x0d\x1a\x34\x68\xd0\xbd\x67\xce"
    b"\x81\x1f\x3e\x7c\xf8\xed\xc7\x93\x3b\x76\xec\xc5\x97\x33\x66\xcc"
    b"\x85\x17\x2e\x5c\xb8\x6d\xda\xa9\x4f\x9e\x21\x42\x84\x15\x2a\x54"
    b"\xa8\x4d\x9a\x29\x52\xa4\x55\xaa\x49\x92\x39\x72\xe4\xd5\xb7\x73"
    b"\xe6\xd1\xbf\x63\xc6\x91\x3f\x7e\xfc\xe5\xd7\xb3\x7b\xf6\xf1\xff"
    b"\xe3\xdb\xab\x4b\x96\x31\x62\xc4\x95\x37\x6e\xdc\xa5\x57\xae\x41"
    b"\x82\x19\x32\x64\xc8\x8d\x07\x0e\x1c\x38\x70\xe0\xdd\xa7\x53\xa6"
    b"\x51\xa2\x59\xb2\x79\xf2\xf9\xef\xc3\x9b\x2b\x56\xac\x45\x8a\x09"
    b"\x12\x24\x48\x90\x3d\x7a\xf4\xf5\xf7\xf3\xfb\xeb\xcb\x8b\x0b\x16"
    b"\x2c\x58\xb0\x7d\xfa\xe9\xcf\x83\x1b\x36\x6c\xd8\xad\x47\x8e\x01"
)


LOG_TABLE = const(
    b"\x00\x00\x01\x19\x02\x32\x1a\xc6\x03\xdf\x33\xee\x1b\x68\xc7\x4b"
    b"\x04\x64\xe0\x0e\x34\x8d\xef\x81\x1c\xc1\x69\xf8\xc8\x08\x4c\x71"
    b"\x05\x8a\x65\x2f\xe1\x24\x0f\x21\x35\x93\x8e\xda\xf0\x12\x82\x45"
    b"\x1d\xb5\xc2\x7d\x6a\x27\xf9\xb9\xc9\x9a\x09\x78\x4d\xe4\x72\xa6"
    b"\x06\xbf\x8b\x62\x66\xdd\x30\xfd\xe2\x98\x25\xb3\x10\x91\x22\x88"
    b"\x36\xd0\x94\xce\x8f\x96\xdb\xbd\xf1\xd2\x13\x5c\x83\x38\x46\x40"
    b"\x1e\x42\xb6\xa3\xc3\x48\x7e\x6e\x6b\x3a\x28\x54\xfa\x85\xba\x3d"
    b"\xca\x5e\x9b\x9f\x0a\x15\x79\x2b\x4e\xd4\xe5\xac\x73\xf3\xa7\x57"
    b"\x07\x70\xc0\xf7\x8c\x80\x63\x0d\x67\x4a\xde\xed\x31\xc5\xfe\x18"
    b"\xe3\xa5\x99\x77\x26\xb8\xb4\x7c\x11\x44\x92\xd9\x23\x20\x89\x2e"
    b"\x37\x3f\xd1\x5b\x95\xbc\xcf\xcd\x90\x87\x97\xb2\xdc\xfc\xbe\x61"
    b"\xf2\x56\xd3\xab\x14\x2a\x5d\x9e\x84\x3c\x39\x53\x47\x6d\x41\xa2"
    b"\x1f\x2d\x43\xd8\xb7\x7b\xa4\x76\xc4\x17\x49\xec\x7f\x0c\x6f\xf6"
    b"\x6c\xa1\x3b\x52\x29\x9d\x55\xaa\xfb\x60\x86\xb1\xbb\xcc\x3e\x5a"
    b"\xcb\x59\x5f\xb0\x9c\xa9\xa0\x51\x0b\xf5\x16\xeb\x7a\x75\x2c\xd7"
    b"\x4f\xae\xd5\xe9\xe6\xe7\xad\xe8\x74\xd6\xf4\xea\xa8\x50\x58\xaf"
)


RS_BLOCK_TABLE = (
    b"\x01\x1a\x13",
    b"\x01\x1a\x10",
    b"\x01\x1a\x0d",
    b"\x01\x1a\x09",
    b"\x01\x2c\x22",
    b"\x01\x2c\x1c",
    b"\x01\x2c\x16",
    b"\x01\x2c\x10",
    b"\x01\x46\x37",
    b"\x01\x46\x2c",
    b"\x02\x23\x11",
    b"\x02\x23\x0d",
    b"\x01\x64\x50",
    b"\x02\x32\x20",
    b"\x02\x32\x18",
    b"\x04\x19\x09",
    b"\x01\x86\x6c",
    b"\x02\x43\x2b",
    b"\x02\x21\x0f\x02\x22\x10",
    b"\x02\x21\x0b\x02\x22\x0c",
    b"\x02\x56\x44",
    b"\x04\x2b\x1b",
    b"\x04\x2b\x13",
    b"\x04\x2b\x0f",
    b"\x02\x62\x4e",
    b"\x04\x31\x1f",
    b"\x02\x20\x0e\x04\x21\x0f",
    b"\x04\x27\x0d\x01\x28\x0e",
    b"\x02\x79\x61",
    b"\x02\x3c\x26\x02\x3d\x27",
    b"\x04\x28\x12\x02\x29\x13",
    b"\x04\x28\x0e\x02\x29\x0f",
    b"\x02\x92\x74",
    b"\x03\x3a\x24\x02\x3b\x25",
    b"\x04\x24\x10\x04\x25\x11",
    b"\x04\x24\x0c\x04\x25\x0d",
    b"\x02\x56\x44\x02\x57\x45",
    b"\x04\x45\x2b\x01\x46\x2c",
    b"\x06\x2b\x13\x02\x2c\x14",
    b"\x06\x2b\x0f\x02\x2c\x10",
    b"\x04\x65\x51",
    b"\x01\x50\x32\x04\x51\x33",
    b"\x04\x32\x16\x04\x33\x17",
    b"\x03\x24\x0c\x08\x25\x0d",
    b"\x02\x74\x5c\x02\x75\x5d",
    b"\x06\x3a\x24\x02\x3b\x25",
    b"\x04\x2e\x14\x06\x2f\x15",
    b"\x07\x2a\x0e\x04\x2b\x0f",
    b"\x04\x85\x6b",
    b"\x08\x3b\x25\x01\x3c\x26",
    b"\x08\x2c\x14\x04\x2d\x15",
    b"\x0c\x21\x0b\x04\x22\x0c",
    b"\x03\x91\x73\x01\x92\x74",
    b"\x04\x40\x28\x05\x41\x29",
    b"\x0b\x24\x10\x05\x25\x11",
    b"\x0b\x24\x0c\x05\x25\x0d",
    b"\x05\x6d\x57\x01\x6e\x58",
    b"\x05\x41\x29\x05\x42\x2a",
    b"\x05\x36\x18\x07\x37\x19",
    b"\x0b\x24\x0c\x07\x25\x0d",
    b"\x05\x7a\x62\x01\x7b\x63",
    b"\x07\x49\x2d\x03\x4a\x2e",
    b"\x0f\x2b\x13\x02\x2c\x14",
    b"\x03\x2d\x0f\x0d\x2e\x10",
    b"\x01\x87\x6b\x05\x88\x6c",
    b"\x0a\x4a\x2e\x01\x4b\x2f",
    b"\x01\x32\x16\x0f\x33\x17",
    b"\x02\x2a\x0e\x11\x2b\x0f",
    b"\x05\x96\x78\x01\x97\x79",
    b"\x09\x45\x2b\x04\x46\x2c",
    b"\x11\x32\x16\x01\x33\x17",
    b"\x02\x2a\x0e\x13\x2b\x0f",
    b"\x03\x8d\x71\x04\x8e\x72",
    b"\x03\x46\x2c\x0b\x47\x2d",
    b"\x11\x2f\x15\x04\x30\x16",
    b"\x09\x27\x0d\x10\x28\x0e",
    b"\x03\x87\x6b\x05\x88\x6c",
    b"\x03\x43\x29\x0d\x44\x2a",
    b"\x0f\x36\x18\x05\x37\x19",
    b"\x0f\x2b\x0f\x0a\x2c\x10",
    b"\x04\x90\x74\x04\x91\x75",
    b"\x11\x44\x2a",
    b"\x11\x32\x16\x06\x33\x17",
    b"\x13\x2e\x10\x06\x2f\x11",
    b"\x02\x8b\x6f\x07\x8c\x70",
    b"\x11\x4a\x2e",
    b"\x07\x36\x18\x10\x37\x19",
    b"\x22\x25\x0d",
    b"\x04\x97\x79\x05\x98\x7a",
    b"\x04\x4b\x2f\x0e\x4c\x30",
    b"\x0b\x36\x18\x0e\x37\x19",
    b"\x10\x2d\x0f\x0e\x2e\x10",
    b"\x06\x93\x75\x04\x94\x76",
    b"\x06\x49\x2d\x0e\x4a\x2e",
    b"\x0b\x36\x18\x10\x37\x19",
    b"\x1e\x2e\x10\x02\x2f\x11",
    b"\x08\x84\x6a\x04\x85\x6b",
    b"\x08\x4b\x2f\x0d\x4c\x30",
    b"\x07\x36\x18\x16\x37\x19",
    b"\x16\x2d\x0f\x0d\x2e\x10",
    b"\x0a\x8e\x72\x02\x8f\x73",
    b"\x13\x4a\x2e\x04\x4b\x2f",
    b"\x1c\x32\x16\x06\x33\x17",
    b"\x21\x2e\x10\x04\x2f\x11",
    b"\x08\x98\x7a\x04\x99\x7b",
    b"\x16\x49\x2d\x03\x4a\x2e",
    b"\x08\x35\x17\x1a\x36\x18",
    b"\x0c\x2d\x0f\x1c\x2e\x10",
    b"\x03\x93\x75\x0a\x94\x76",
    b"\x03\x49\x2d\x17\x4a\x2e",
    b"\x04\x36\x18\x1f\x37\x19",
    b"\x0b\x2d\x0f\x1f\x2e\x10",
    b"\x07\x92\x74\x07\x93\x75",
    b"\x15\x49\x2d\x07\x4a\x2e",
    b"\x01\x35\x17\x25\x36\x18",
    b"\x13\x2d\x0f\x1a\x2e\x10",
    b"\x05\x91\x73\x0a\x92\x74",
    b"\x13\x4b\x2f\x0a\x4c\x30",
    b"\x0f\x36\x18\x19\x37\x19",
    b"\x17\x2d\x0f\x19\x2e\x10",
    b"\x0d\x91\x73\x03\x92\x74",
    b"\x02\x4a\x2e\x1d\x4b\x2f",
    b"\x2a\x36\x18\x01\x37\x19",
    b"\x17\x2d\x0f\x1c\x2e\x10",
    b"\x11\x91\x73",
    b"\x0a\x4a\x2e\x17\x4b\x2f",
    b"\x0a\x36\x18\x23\x37\x19",
    b"\x13\x2d\x0f\x23\x2e\x10",
    b"\x11\x91\x73\x01\x92\x74",
    b"\x0e\x4a\x2e\x15\x4b\x2f",
    b"\x1d\x36\x18\x13\x37\x19",
    b"\x0b\x2d\x0f\x2e\x2e\x10",
    b"\x0d\x91\x73\x06\x92\x74",
    b"\x0e\x4a\x2e\x17\x4b\x2f",
    b"\x2c\x36\x18\x07\x37\x19",
    b"\x3b\x2e\x10\x01\x2f\x11",
    b"\x0c\x97\x79\x07\x98\x7a",
    b"\x0c\x4b\x2f\x1a\x4c\x30",
    b"\x27\x36\x18\x0e\x37\x19",
    b"\x16\x2d\x0f\x29\x2e\x10",
    b"\x06\x97\x79\x0e\x98\x7a",
    b"\x06\x4b\x2f\x22\x4c\x30",
    b"\x2e\x36\x18\x0a\x37\x19",
    b"\x02\x2d\x0f\x40\x2e\x10",
    b"\x11\x98\x7a\x04\x99\x7b",
    b"\x1d\x4a\x2e\x0e\x4b\x2f",
    b"\x31\x36\x18\x0a\x37\x19",
    b"\x18\x2d\x0f\x2e\x2e\x10",
    b"\x04\x98\x7a\x12\x99\x7b",
    b"\x0d\x4a\x2e\x20\x4b\x2f",
    b"\x30\x36\x18\x0e\x37\x19",
    b"\x2a\x2d\x0f\x20\x2e\x10",
    b"\x14\x93\x75\x04\x94\x76",
    b"\x28\x4b\x2f\x07\x4c\x30",
    b"\x2b\x36\x18\x16\x37\x19",
    b"\x0a\x2d\x0f\x43\x2e\x10",
    b"\x13\x94\x76\x06\x95\x77",
    b"\x12\x4b\x2f\x1f\x4c\x30",
    b"\x22\x36\x18\x22\x37\x19",
    b"\x14\x2d\x0f\x3d\x2e\x10",
)


def glog(n):
    if n < 1:  # pragma: no cover
        raise ValueError(f"glog({n})")
    return LOG_TABLE[n]


def gexp(n):
    return EXP_TABLE[n % 255]


class Polynomial:
    def __init__(self, num, shift):
        if not num:  # pragma: no cover
            raise ValueError(f"{len(num)}/{shift}")

        offset = 0
        for offset in range(len(num)):
            if num[offset] != 0:
                break

        self.num = [value for value in num[offset:]] + [0] * shift

    def __getitem__(self, index):
        return self.num[index]

    def __iter__(self):
        return iter(self.num)

    def __len__(self):
        return len(self.num)

    def __mul__(self, other):
        num = [0] * (len(self) + len(other) - 1)

        for i, item in enumerate(self):
            for j, other_item in enumerate(other):
                if item == 0 or other_item == 0:
                    continue
                num[i + j] ^= gexp(glog(item) + glog(other_item))

        return Polynomial(num, 0)

    def __mod__(self, other):
        num = []
        difference = 0
        current = self
        while difference >= 0:
            difference = len(current) - len(other)
            if difference < 0:
                return current

            if current[0] == 0:
                num = list(current[1:])
                if difference:
                    num.append(0)
                current = Polynomial(num, 0)
                continue

            ratio = glog(current[0]) - glog(other[0])

            num = [
                item ^ gexp(glog(other_item) + ratio) for item, other_item in zip(current, other)
            ]
            if difference:
                num.extend(current[-difference:])
            current = Polynomial(num, 0)


_RSBLOCK_TOTAL_COUNT = const(0)
_RSBLOCK_DATA_COUNT = const(1)


def rs_blocks(version, error_correction):
    if error_correction not in RS_BLOCK_OFFSET:  # pragma: no cover
        raise ValueError(
            f"bad rs block @ version: {version} / error_correction: {error_correction}"
        )
    offset = RS_BLOCK_OFFSET[error_correction]
    rs_block = RS_BLOCK_TABLE[(version - 1) * 4 + offset]

    blocks = []

    for i in range(0, len(rs_block), 3):
        count, total_count, data_count = rs_block[i : i + 3]
        for _ in range(count):
            blocks.append((total_count, data_count))

    return blocks


# QR encoding modes.
MODE_NUMBER = const(1 << 0)
MODE_ALPHA_NUM = const(1 << 1)
MODE_8BIT_BYTE = const(1 << 2)
MODE_KANJI = const(1 << 3)

# Encoding mode sizes.
MODE_SIZE_SMALL = {
    MODE_NUMBER: 10,
    MODE_ALPHA_NUM: 9,
    MODE_8BIT_BYTE: 8,
    MODE_KANJI: 8,
}
MODE_SIZE_MEDIUM = {
    MODE_NUMBER: 12,
    MODE_ALPHA_NUM: 11,
    MODE_8BIT_BYTE: 16,
    MODE_KANJI: 10,
}
MODE_SIZE_LARGE = {
    MODE_NUMBER: 14,
    MODE_ALPHA_NUM: 13,
    MODE_8BIT_BYTE: 16,
    MODE_KANJI: 12,
}

ALPHA_NUM = const(b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:")
RE_ALPHA_NUM = re.compile(rb"^[0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ\ \$%\*\+\-\./:]*\Z")

# The number of bits for numeric delimited data lengths.
NUMBER_LENGTH = {3: 10, 2: 7, 1: 4}

PATTERN_POSITION_TABLE = (
    b"",
    b"\x06\x12",
    b"\x06\x16",
    b"\x06\x1a",
    b"\x06\x1e",
    b"\x06\x22",
    b"\x06\x16\x26",
    b"\x06\x18\x2a",
    b"\x06\x1a\x2e",
    b"\x06\x1c\x32",
    b"\x06\x1e\x36",
    b"\x06\x20\x3a",
    b"\x06\x22\x3e",
    b"\x06\x1a\x2e\x42",
    b"\x06\x1a\x30\x46",
    b"\x06\x1a\x32\x4a",
    b"\x06\x1e\x36\x4e",
    b"\x06\x1e\x38\x52",
    b"\x06\x1e\x3a\x56",
    b"\x06\x22\x3e\x5a",
    b"\x06\x1c\x32\x48\x5e",
    b"\x06\x1a\x32\x4a\x62",
    b"\x06\x1e\x36\x4e\x66",
    b"\x06\x1c\x36\x50\x6a",
    b"\x06\x20\x3a\x54\x6e",
    b"\x06\x1e\x3a\x56\x72",
    b"\x06\x22\x3e\x5a\x76",
    b"\x06\x1a\x32\x4a\x62\x7a",
    b"\x06\x1e\x36\x4e\x66\x7e",
    b"\x06\x1a\x34\x4e\x68\x82",
    b"\x06\x1e\x38\x52\x6c\x86",
    b"\x06\x22\x3c\x56\x70\x8a",
    b"\x06\x1e\x3a\x56\x72\x8e",
    b"\x06\x22\x3e\x5a\x76\x92",
    b"\x06\x1e\x36\x4e\x66\x7e\x96",
    b"\x06\x18\x32\x4c\x66\x80\x9a",
    b"\x06\x1c\x36\x50\x6a\x84\x9e",
    b"\x06\x20\x3a\x54\x6e\x88\xa2",
    b"\x06\x1a\x36\x52\x6e\x8a\xa6",
    b"\x06\x1e\x3a\x56\x72\x8e\xaa",
)

G15 = const(1335)
G18 = const(7973)
G15_MASK = const(21522)

PAD0 = const(0xEC)
PAD1 = const(0x11)

BIT_LIMIT_TABLE = (
    array.array(
        "H",
        b"\x00\x00\x80\x00\xe0\x00\x60\x01\x00\x02\xb0\x02\x60\x03\xe0"
        b"\x03\xd0\x04\xb0\x05\xc0\x06\xf0\x07\x10\x09\x70\x0a\x68\x0b"
        b"\xf8\x0c\x28\x0e\xd8\x0f\x98\x11\x98\x13\xe8\x14\x50\x16\x70"
        b"\x18\xe0\x1a\x90\x1c\x40\x1f\x30\x21\x40\x23\x48\x25\x98\x27"
        b"\xe8\x2a\x78\x2d\x28\x30\xf8\x32\xe8\x35\xa0\x38\xd0\x3b\x40"
        b"\x3e\xb0\x41\x40\x45\xf0\x48",
    ),
    array.array(
        "H",
        b"\x00\x00\x98\x00\x10\x01\xb8\x01\x80\x02\x60\x03\x40\x04\xe0"
        b"\x04\x10\x06\x40\x07\x90\x08\x20\x0a\x90\x0b\x60\x0d\x68\x0e"
        b"\x58\x10\x68\x12\x38\x14\x88\x16\xd8\x18\xe8\x1a\x20\x1d\x70"
        b"\x1f\x30\x22\xb0\x24\xe0\x27\xd0\x2a\xe0\x2d\xd8\x2f\xf8\x32"
        b"\x38\x36\x98\x39\x18\x3d\xb8\x40\x78\x44\x10\x48\x10\x4c\x30"
        b"\x50\x70\x54\xe0\x57\x60\x5c",
    ),
    array.array(
        "H",
        b"\x00\x00\x48\x00\x80\x00\xd0\x00\x20\x01\x70\x01\xe0\x01\x10"
        b"\x02\xb0\x02\x20\x03\xd0\x03\x60\x04\xf0\x04\xa0\x05\x28\x06"
        b"\xf8\x06\xe8\x07\xd8\x08\xc8\x09\xa8\x0a\x08\x0c\xb0\x0c\xd0"
        b"\x0d\x80\x0e\x10\x10\xd0\x10\xa0\x12\xa0\x13\xa8\x14\xe8\x15"
        b"\x48\x17\xc8\x18\x68\x1a\x28\x1c\x08\x1e\xd0\x1e\xf0\x20\x40"
        b"\x22\xb0\x23\x30\x26\xe0\x27",
    ),
    array.array(
        "H",
        b"\x00\x00\x68\x00\xb0\x00\x10\x01\x80\x01\xf0\x01\x60\x02\xc0"
        b"\x02\x70\x03\x20\x04\xd0\x04\xa0\x05\x70\x06\xa0\x07\x28\x08"
        b"\x38\x09\x28\x0a\x78\x0b\x68\x0c\xe8\x0d\x28\x0f\x00\x10\xc0"
        b"\x11\x30\x13\xc0\x14\x70\x16\x90\x17\x40\x19\x38\x1b\x78\x1c"
        b"\xc8\x1e\x48\x20\xd8\x22\x98\x24\x78\x26\x30\x28\x50\x2a\x90"
        b"\x2c\xf0\x2e\x70\x31\x10\x34",
    ),
)


BCH_G15 = const(11)
BCH_G18 = const(13)


def BCH_type_info(data):
    d = data << 10
    while BCH_digit(d) - BCH_G15 >= 0:
        d ^= G15 << (BCH_digit(d) - BCH_G15)

    return ((data << 10) | d) ^ G15_MASK


def BCH_type_number(data):
    d = data << 12
    while BCH_digit(d) - BCH_G18 >= 0:
        d ^= G18 << (BCH_digit(d) - BCH_G18)
    return (data << 12) | d


def BCH_digit(data):
    digit = 0
    while data != 0:
        digit += 1
        data >>= 1
    return digit


def pattern_position(version):
    return PATTERN_POSITION_TABLE[version - 1]


def build_mask_func(pattern):
    """
    Return the mask function for the given mask pattern.
    """
    if pattern == 0:  # 000
        return lambda i, j: (i + j) % 2 == 0
    if pattern == 1:  # 001
        return lambda i, j: i % 2 == 0
    if pattern == 2:  # 010
        return lambda i, j: j % 3 == 0
    if pattern == 3:  # 011
        return lambda i, j: (i + j) % 3 == 0
    if pattern == 4:  # 100
        return lambda i, j: ((i // 2) + (j // 3)) % 2 == 0
    if pattern == 5:  # 101
        return lambda i, j: (i * j) % 2 + (i * j) % 3 == 0
    if pattern == 6:  # 110
        return lambda i, j: ((i * j) % 2 + (i * j) % 3) % 2 == 0
    if pattern == 7:  # 111
        return lambda i, j: ((i * j) % 3 + (i + j) % 2) % 2 == 0
    raise TypeError("Bad mask pattern: " + pattern)  # pragma: no cover


def mode_sizes_for_version(version):
    if version < 10:
        return MODE_SIZE_SMALL
    if version < 27:
        return MODE_SIZE_MEDIUM
    return MODE_SIZE_LARGE


def length_in_bits(mode, version):
    if mode not in (MODE_NUMBER, MODE_ALPHA_NUM, MODE_8BIT_BYTE, MODE_KANJI):
        raise TypeError(f"Invalid mode ({mode})")  # pragma: no cover

    check_version(version)

    return mode_sizes_for_version(version)[mode]


def check_version(version):
    if version < 1 or version > 40:
        raise ValueError(f"Invalid version (was {version}, expected 1 to 40)")


def lost_point(modules):
    modules_count = len(modules)

    lost_point = 0

    lost_point = _lost_point_level1(modules, modules_count)
    lost_point += _lost_point_level2(modules, modules_count)
    lost_point += _lost_point_level3(modules, modules_count)
    lost_point += _lost_point_level4(modules, modules_count)

    return lost_point


def _lost_point_level1(modules, modules_count):
    lost_point = 0

    modules_range = range(modules_count)
    container = [0] * (modules_count + 1)

    for row in modules_range:
        this_row = modules[row]
        previous_color = this_row[0]
        length = 0
        for col in modules_range:
            if this_row[col] == previous_color:
                length += 1
            else:
                if length >= 5:
                    container[length] += 1
                length = 1
                previous_color = this_row[col]
        if length >= 5:
            container[length] += 1

    for col in modules_range:
        previous_color = modules[0][col]
        length = 0
        for row in modules_range:
            if modules[row][col] == previous_color:
                length += 1
            else:
                if length >= 5:
                    container[length] += 1
                length = 1
                previous_color = modules[row][col]
        if length >= 5:
            container[length] += 1

    lost_point += sum(
        container[each_length] * (each_length - 2) for each_length in range(5, modules_count + 1)
    )

    return lost_point


def _lost_point_level2(modules, modules_count):
    lost_point = 0

    modules_range = range(modules_count - 1)
    for row in modules_range:
        this_row = modules[row]
        next_row = modules[row + 1]
        # use iter() and next() to skip next four-block. e.g.
        # d a f   if top-right a != b bottom-right,
        # c b e   then both abcd and abef won't lost any point.
        modules_range_iter = iter(modules_range)
        for col in modules_range_iter:
            top_right = this_row[col + 1]
            if top_right != next_row[col + 1]:
                # reduce 33.3% of runtime via next().
                # None: raise nothing if there is no next item.
                next(modules_range_iter, None)
            elif top_right != this_row[col] or top_right != next_row[col]:
                continue
            else:
                lost_point += 3

    return lost_point


def _lost_point_level3(modules, modules_count):
    # 1 : 1 : 3 : 1 : 1 ratio (dark:light:dark:light:dark) pattern in
    # row/column, preceded or followed by light area 4 modules wide. From ISOIEC.
    # pattern1:     10111010000
    # pattern2: 00001011101
    modules_range = range(modules_count)
    modules_range_short = range(modules_count - 10)
    lost_point = 0

    for row in modules_range:
        this_row = modules[row]
        modules_range_short_iter = iter(modules_range_short)
        col = 0
        for col in modules_range_short_iter:
            if (
                not this_row[col + 1]
                and this_row[col + 4]
                and not this_row[col + 5]
                and this_row[col + 6]
                and not this_row[col + 9]
                and (
                    (
                        this_row[col + 0]
                        and this_row[col + 2]
                        and this_row[col + 3]
                        and not this_row[col + 7]
                        and not this_row[col + 8]
                        and not this_row[col + 10]
                    )
                    or (
                        not this_row[col + 0]
                        and not this_row[col + 2]
                        and not this_row[col + 3]
                        and this_row[col + 7]
                        and this_row[col + 8]
                        and this_row[col + 10]
                    )
                )
            ):
                lost_point += 40
            # horspool algorithm.
            # if this_row[col + 10]:
            #   pattern1 shift 4, pattern2 shift 2. So min=2.
            # else:
            #   pattern1 shift 1, pattern2 shift 1. So min=1.
            if this_row[col + 10]:
                next(modules_range_short_iter, None)

    for col in modules_range:
        modules_range_short_iter = iter(modules_range_short)
        row = 0
        for row in modules_range_short_iter:
            if (
                not modules[row + 1][col]
                and modules[row + 4][col]
                and not modules[row + 5][col]
                and modules[row + 6][col]
                and not modules[row + 9][col]
                and (
                    (
                        modules[row + 0][col]
                        and modules[row + 2][col]
                        and modules[row + 3][col]
                        and not modules[row + 7][col]
                        and not modules[row + 8][col]
                        and not modules[row + 10][col]
                    )
                    or (
                        not modules[row + 0][col]
                        and not modules[row + 2][col]
                        and not modules[row + 3][col]
                        and modules[row + 7][col]
                        and modules[row + 8][col]
                        and modules[row + 10][col]
                    )
                )
            ):
                lost_point += 40
            if modules[row + 10][col]:
                next(modules_range_short_iter, None)

    return lost_point


def _lost_point_level4(modules, modules_count):
    dark_count = sum(map(sum, modules))
    percent = float(dark_count) / (modules_count**2)
    # Every 5% departure from 50%, rating++
    rating = int(abs(percent * 100 - 50) / 5)
    return rating * 10


def optimal_data_chunks(data, minimum=4):
    """
    An iterator returning QRData chunks optimized to the data content.

    :param minimum: The minimum number of bytes in a row to split as a chunk.
    """
    data = to_bytestring(data)
    num_pattern = rb"\d"
    alpha_pattern = rb"^[0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ\ \$%\*\+\-\./:]"
    if len(data) <= minimum:
        num_pattern = re.compile(b"^" + num_pattern + b"+$")
        alpha_pattern = re.compile(b"^" + alpha_pattern + b"+$")
    else:
        re_repeat = b"{" + str(minimum).encode("ascii") + b",}"
        num_pattern = re.compile(num_pattern + re_repeat)
        alpha_pattern = re.compile(alpha_pattern + re_repeat)
    num_bits = _optimal_split(data, num_pattern)
    for is_num, chunk in num_bits:
        if is_num:
            yield QRData(chunk, mode=MODE_NUMBER, check_data=False)
        else:
            for is_alpha, sub_chunk in _optimal_split(chunk, alpha_pattern):
                mode = MODE_ALPHA_NUM if is_alpha else MODE_8BIT_BYTE
                yield QRData(sub_chunk, mode=mode, check_data=False)


def _optimal_split(data, pattern):
    while data:
        match = re.search(pattern, data)
        if not match:
            break
        match_contents = match.group(0)
        start = data.index(match_contents)
        end = start + len(match_contents)
        if start:
            yield False, data[:start]
        yield True, data[start:end]
        data = data[end:]
    if data:
        yield False, data


def to_bytestring(data):
    """
    Convert data to a (utf-8 encoded) byte-string if it isn't a byte-string
    already.
    """
    if not isinstance(data, bytes):
        data = str(data).encode("utf-8")
    return data


def optimal_mode(data):
    """
    Calculate the optimal mode for this chunk of data.
    """
    if data.isdigit():
        return MODE_NUMBER
    if RE_ALPHA_NUM.match(data):
        return MODE_ALPHA_NUM
    return MODE_8BIT_BYTE


class QRData:
    """
    Data held in a QR compatible format.

    Doesn't currently handle KANJI.
    """

    def __init__(self, data, mode=None, check_data=True):
        """
        If ``mode`` isn't provided, the most compact QR data type possible is
        chosen.
        """
        if check_data:
            data = to_bytestring(data)

        if mode is None:
            self.mode = optimal_mode(data)
        else:
            self.mode = mode
            if mode not in (MODE_NUMBER, MODE_ALPHA_NUM, MODE_8BIT_BYTE):
                raise TypeError(f"Invalid mode ({mode})")  # pragma: no cover
            if check_data and mode < optimal_mode(data):  # pragma: no cover
                raise ValueError(f"Provided data can not be represented in mode {mode}")

        self.data = data

    def __len__(self):
        return len(self.data)

    def write(self, buffer):
        if self.mode == MODE_NUMBER:
            for i in range(0, len(self.data), 3):
                chars = self.data[i : i + 3]
                bit_length = NUMBER_LENGTH[len(chars)]
                buffer.put(int(chars), bit_length)
        elif self.mode == MODE_ALPHA_NUM:
            for i in range(0, len(self.data), 2):
                chars = self.data[i : i + 2]
                if len(chars) > 1:
                    buffer.put(ALPHA_NUM.find(chars[0]) * 45 + ALPHA_NUM.find(chars[1]), 11)
                else:
                    buffer.put(ALPHA_NUM.find(chars), 6)
        else:
            # Iterating a bytestring in Python 3 returns an integer,
            # no need to ord().
            data = self.data
            for c in data:
                buffer.put(c, 8)

    def __repr__(self):
        return repr(self.data)


class BitBuffer:
    def __init__(self):
        self.buffer: list[int] = []
        self.length = 0

    def __repr__(self):
        return ".".join([str(n) for n in self.buffer])

    def get(self, index):
        buf_index = index // 8
        return ((self.buffer[buf_index] >> (7 - index % 8)) & 1) == 1

    def put(self, num, length):
        for i in range(length):
            self.put_bit(((num >> (length - i - 1)) & 1) == 1)

    def __len__(self):
        return self.length

    def put_bit(self, bit):
        buf_index = self.length // 8
        if len(self.buffer) <= buf_index:
            self.buffer.append(0)
        if bit:
            self.buffer[buf_index] |= 0x80 >> (self.length % 8)
        self.length += 1


def create_bytes(buffer, rs_blocks):
    offset = 0

    maxDcCount = 0
    maxEcCount = 0

    dcdata = []
    ecdata = []

    for rs_block in rs_blocks:
        dcCount = rs_block[_RSBLOCK_DATA_COUNT]
        ecCount = rs_block[_RSBLOCK_TOTAL_COUNT] - dcCount

        maxDcCount = max(maxDcCount, dcCount)
        maxEcCount = max(maxEcCount, ecCount)

        current_dc = [0xFF & buffer.buffer[i + offset] for i in range(dcCount)]
        offset += dcCount

        # Get error correction polynomial.
        if ecCount in rsPoly_LUT:
            rsPoly = Polynomial(rsPoly_LUT[ecCount], 0)
        else:
            rsPoly = Polynomial([1], 0)
            for i in range(ecCount):
                rsPoly = rsPoly * Polynomial([1, gexp(i)], 0)

        rawPoly = Polynomial(current_dc, len(rsPoly) - 1)

        modPoly = rawPoly % rsPoly
        current_ec = []
        mod_offset = len(modPoly) - ecCount
        for i in range(ecCount):
            modIndex = i + mod_offset
            current_ec.append(modPoly[modIndex] if (modIndex >= 0) else 0)

        dcdata.append(current_dc)
        ecdata.append(current_ec)

    data = []
    for i in range(maxDcCount):
        for dc in dcdata:
            if i < len(dc):
                data.append(dc[i])
    for i in range(maxEcCount):
        for ec in ecdata:
            if i < len(ec):
                data.append(ec[i])

    return data


def create_data(version, error_correction, data_list):
    buffer = BitBuffer()
    for data in data_list:
        buffer.put(data.mode, 4)
        buffer.put(len(data), length_in_bits(data.mode, version))
        data.write(buffer)

    # Calculate the maximum number of bits for the given version.
    rs_blocks_data = rs_blocks(version, error_correction)
    bit_limit = sum(block[_RSBLOCK_DATA_COUNT] * 8 for block in rs_blocks_data)
    if len(buffer) > bit_limit:
        raise DataOverflowError(
            f"Code length overflow. Data size ({len(buffer)}) > size available ({bit_limit})"
        )

    # Terminate the bits (add up to four 0s).
    for _ in range(min(bit_limit - len(buffer), 4)):
        buffer.put_bit(False)

    # Delimit the string into 8-bit words, padding with 0s if necessary.
    delimit = len(buffer) % 8
    if delimit:
        for _ in range(8 - delimit):
            buffer.put_bit(False)

    # Add special alternating padding bitstrings until buffer is full.
    bytes_to_fill = (bit_limit - len(buffer)) // 8
    for i in range(bytes_to_fill):
        if i % 2 == 0:
            buffer.put(PAD0, 8)
        else:
            buffer.put(PAD1, 8)

    return create_bytes(buffer, rs_blocks_data)


precomputed_qr_blanks = {}


def make(data=None, **kwargs):
    qr = QRCode(**kwargs)
    qr.add_data(data)
    return qr.print_tty()


def _check_box_size(size):
    if int(size) <= 0:
        raise ValueError(f"Invalid box size (was {size}, expected larger than 0)")


def _check_border(size):
    if int(size) < 0:
        raise ValueError(f"Invalid border value (was {size}, expected 0 or larger than that)")


def _check_mask_pattern(mask_pattern):
    if mask_pattern is None:
        return
    if not isinstance(mask_pattern, int):
        raise TypeError(f"Invalid mask pattern (was {type(mask_pattern)}, expected int)")
    if mask_pattern < 0 or mask_pattern > 7:
        raise ValueError(f"Mask pattern should be in range(8) (got {mask_pattern})")


def copy_2d_array(x):
    return [row[:] for row in x]


class ActiveWithNeighbors:
    NW: bool
    N: bool
    NE: bool
    W: bool
    me: bool
    E: bool
    SW: bool
    S: bool
    SE: bool

    def __bool__(self):
        return self.me


ASCII_CODES = ("\u00a0", "\u2580", "\u2584", "\u2588")
REVERSE_ASCII_CODES = ("\u2588", "\u2584", "\u2580", "\u00a0")


class QRCode:
    _version = None

    def __init__(
        self,
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=4,
        mask_pattern=None,
    ):
        _check_box_size(box_size)
        _check_border(border)
        self.clear()
        self.version = version
        self.error_correction = int(error_correction)
        self.box_size = int(box_size)
        # Spec says border should be at least four boxes wide, but allow for
        # any (e.g. for producing printable QR codes).
        self.border = int(border)
        self.mask_pattern = mask_pattern

    @property
    def version(self):
        if self._version is None:
            self.best_fit()
        return self._version

    @version.setter
    def version(self, value):
        if value is not None:
            value = int(value)
            check_version(value)
        self._version = value

    @property
    def mask_pattern(self):
        return self._mask_pattern

    @mask_pattern.setter
    def mask_pattern(self, pattern):
        _check_mask_pattern(pattern)
        self._mask_pattern = pattern

    def clear(self):
        """
        Reset the internal data.
        """
        self.modules = [[]]
        self.modules_count = 0
        self.data_cache = None
        self.data_list = []
        self._version = None

    def add_data(self, data, optimize=20):
        """
        Add data to this QR Code.

        :param optimize: Data will be split into multiple chunks to optimize
            the QR size by finding to more compressed modes of at least this
            length. Set to ``0`` to avoid optimizing at all.
        """
        if isinstance(data, QRData):
            self.data_list.append(data)
        elif optimize:
            self.data_list.extend(optimal_data_chunks(data, minimum=optimize))
        else:
            self.data_list.append(QRData(data))
        self.data_cache = None

    def make(self, fit=True):
        """
        Compile the data into a QR Code array.

        :param fit: If ``True`` (or if a size has not been provided), find the
            best fit for the data to avoid data overflow errors.
        """
        if fit or (self.version is None):
            self.best_fit(start=self.version)
        if self.mask_pattern is None:
            self.makeImpl(self.best_mask_pattern())
        else:
            self.makeImpl(self.mask_pattern)

    def makeImpl(self, mask_pattern):
        self.modules_count = self.version * 4 + 17

        if self.version in precomputed_qr_blanks:
            self.modules = copy_2d_array(precomputed_qr_blanks[self.version])
        else:
            self.modules = [[None] * self.modules_count for i in range(self.modules_count)]
            self.setup_position_probe_pattern(0, 0)
            self.setup_position_probe_pattern(self.modules_count - 7, 0)
            self.setup_position_probe_pattern(0, self.modules_count - 7)
            self.setup_position_adjust_pattern()
            self.setup_timing_pattern()

            precomputed_qr_blanks[self.version] = copy_2d_array(self.modules)

        self.setup_type_info(mask_pattern)

        if self.version >= 7:
            self.setup_type_number()

        if self.data_cache is None:
            self.data_cache = create_data(self.version, self.error_correction, self.data_list)
        self.map_data(self.data_cache, mask_pattern)

    def setup_position_probe_pattern(self, row, col):
        for r in range(-1, 8):
            if row + r <= -1 or self.modules_count <= row + r:
                continue

            for c in range(-1, 8):
                if col + c <= -1 or self.modules_count <= col + c:
                    continue

                if (
                    (0 <= r <= 6 and c in {0, 6})
                    or (0 <= c <= 6 and r in {0, 6})
                    or (2 <= r <= 4 and 2 <= c <= 4)
                ):
                    self.modules[row + r][col + c] = True
                else:
                    self.modules[row + r][col + c] = False

    def best_fit(self, start=None):
        """
        Find the minimum size required to fit in the data.
        """
        if start is None:
            start = 1
        check_version(start)

        # Corresponds to the code in create_data, except we don't yet know
        # version, so optimistically assume start and check later
        mode_sizes = mode_sizes_for_version(start)
        buffer = BitBuffer()
        for data in self.data_list:
            buffer.put(data.mode, 4)
            buffer.put(len(data), mode_sizes[data.mode])
            data.write(buffer)

        needed_bits = len(buffer)
        # Create a thread-local copy of the table to avoid concurrent access issues (Python 3.13+)
        self.version = bisect_left(BIT_LIMIT_TABLE[self.error_correction][:], needed_bits, start)
        if self.version == 41:
            raise DataOverflowError

        # Now check whether we need more bits for the mode sizes, recursing if
        # our guess was too low
        if mode_sizes is not mode_sizes_for_version(self.version):
            self.best_fit(start=self.version)
        return self.version

    def best_mask_pattern(self):
        """
        Find the most efficient mask pattern.
        """
        min_lost_point = 0
        pattern = 0

        for i in range(8):
            self.makeImpl(i)

            lost_point_data = lost_point(self.modules)

            if i == 0 or min_lost_point > lost_point_data:
                min_lost_point = lost_point_data
                pattern = i

        return pattern

    def print_tty(self, out=None):
        """
        Output the QR Code only using TTY colors.

        If the data has not been compiled yet, make it first.
        """
        if out is None:
            out = sys.stdout

        if self.data_cache is None:
            self.make()

        modcount = self.modules_count
        out.write("\x1b[1;47m" + (" " * (modcount * 2 + 4)) + "\x1b[0m\n")
        for r in range(modcount):
            out.write("\x1b[1;47m  \x1b[40m")
            for c in range(modcount):
                if self.modules[r][c]:
                    out.write("  ")
                else:
                    out.write("\x1b[1;47m  \x1b[40m")
            out.write("\x1b[1;47m  \x1b[0m\n")
        out.write("\x1b[1;47m" + (" " * (modcount * 2 + 4)) + "\x1b[0m\n")

    def print_ascii(self, out=None, tty=False, invert=False):
        """
        Output the QR Code using ASCII characters.

        :param tty: use fixed TTY color codes (forces invert=True)
        :param invert: invert the ASCII characters (solid <-> transparent)
        """
        if out is None:
            out = sys.stdout

        if self.data_cache is None:
            self.make()

        modcount = self.modules_count
        if tty:
            invert = True
        codes = REVERSE_ASCII_CODES if invert else ASCII_CODES

        def get_module(x, y):
            if invert and self.border and max(x, y) >= modcount + self.border:
                return 1
            if min(x, y) < 0 or max(x, y) >= modcount:
                return 0
            return self.modules[x][y]

        for r in range(-self.border, modcount + self.border, 2):
            if tty:
                if not invert or r < modcount + self.border - 1:
                    out.write("\x1b[48;5;232m")  # Background black
                out.write("\x1b[38;5;255m")  # Foreground white
            for c in range(-self.border, modcount + self.border):
                pos = get_module(r, c) + (get_module(r + 1, c) << 1)
                out.write(codes[pos])
            if tty:
                out.write("\x1b[0m")
            out.write("\n")

    # return true if and only if (row, col) is in the module
    def is_constrained(self, row, col):
        return row >= 0 and row < len(self.modules) and col >= 0 and col < len(self.modules[row])

    def setup_timing_pattern(self):
        for r in range(8, self.modules_count - 8):
            if self.modules[r][6] is not None:
                continue
            self.modules[r][6] = r % 2 == 0

        for c in range(8, self.modules_count - 8):
            if self.modules[6][c] is not None:
                continue
            self.modules[6][c] = c % 2 == 0

    def setup_position_adjust_pattern(self):
        pos = pattern_position(self.version)

        for i in range(len(pos)):
            row = pos[i]

            for j in range(len(pos)):
                col = pos[j]

                if self.modules[row][col] is not None:
                    continue

                for r in range(-2, 3):
                    for c in range(-2, 3):
                        if r in (-2, 2) or c in (-2, 2) or (r == 0 and c == 0):
                            self.modules[row + r][col + c] = True
                        else:
                            self.modules[row + r][col + c] = False

    def setup_type_number(self):
        bits = BCH_type_number(self.version)

        for i in range(18):
            mod = ((bits >> i) & 1) == 1
            self.modules[i // 3][i % 3 + self.modules_count - 8 - 3] = mod

        for i in range(18):
            mod = ((bits >> i) & 1) == 1
            self.modules[i % 3 + self.modules_count - 8 - 3][i // 3] = mod

    def setup_type_info(self, mask_pattern):
        data = (self.error_correction << 3) | mask_pattern
        bits = BCH_type_info(data)

        # vertical
        for i in range(15):
            mod = ((bits >> i) & 1) == 1

            if i < 6:
                self.modules[i][8] = mod
            elif i < 8:
                self.modules[i + 1][8] = mod
            else:
                self.modules[self.modules_count - 15 + i][8] = mod

        # horizontal
        for i in range(15):
            mod = ((bits >> i) & 1) == 1

            if i < 8:
                self.modules[8][self.modules_count - i - 1] = mod
            elif i < 9:
                self.modules[8][15 - i - 1 + 1] = mod
            else:
                self.modules[8][15 - i - 1] = mod

        # fixed module
        self.modules[self.modules_count - 8][8] = True

    def map_data(self, data, mask_pattern):
        inc = -1
        row = self.modules_count - 1
        bitIndex = 7
        byteIndex = 0

        mask_func = build_mask_func(mask_pattern)

        data_len = len(data)

        for col in range(self.modules_count - 1, 0, -2):
            if col <= 6:
                col -= 1

            col_range = (col, col - 1)

            while True:
                for c in col_range:
                    if self.modules[row][c] is None:
                        dark = False

                        if byteIndex < data_len:
                            dark = ((data[byteIndex] >> bitIndex) & 1) == 1

                        if mask_func(row, c):
                            dark = not dark

                        self.modules[row][c] = dark
                        bitIndex -= 1

                        if bitIndex == -1:
                            byteIndex += 1
                            bitIndex = 7

                row += inc

                if row < 0 or self.modules_count <= row:
                    row -= inc
                    inc = -inc
                    break

    def get_matrix(self):
        """
        Return the QR Code as a multidimensional array, including the border.

        To return the array without a border, set ``self.border`` to 0 first.
        """
        if self.data_cache is None:
            self.make()

        if not self.border:
            return self.modules

        width = len(self.modules) + self.border * 2
        code = [[False] * width] * self.border
        x_border = [False] * self.border
        for module in self.modules:
            code.append(x_border + module + x_border)
        code += [[False] * width] * self.border

        return code

    def active_with_neighbors(self, row, col):
        context = []
        for r in range(row - 1, row + 2):
            for c in range(col - 1, col + 2):
                context.append(self.is_constrained(r, c) and bool(self.modules[r][c]))
        return ActiveWithNeighbors(*context)
