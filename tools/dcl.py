"""Bounded Python port of Mark Adler's blast 1.3 PKWARE DCL decoder.

Altered source: Python implementation with explicit input/output limits.
Original: https://github.com/madler/zlib/tree/master/contrib/blast

Copyright (C) 2003, 2012, 2013 Mark Adler

This software is provided 'as-is', without any express or implied
warranty. In no event will the author be held liable for any damages
arising from the use of this software.

Permission is granted to anyone to use this software for any purpose,
including commercial applications, and to alter it and redistribute it
freely, subject to the following restrictions:

1. The origin of this software must not be misrepresented; you must not
   claim that you wrote the original software. If you use this software
   in a product, an acknowledgment in the product documentation would be
   appreciated but is not required.
2. Altered source versions must be plainly marked as such, and must not be
   misrepresented as being the original software.
3. This notice may not be removed or altered from any source distribution.

Mark Adler    madler@alumni.caltech.edu
"""


def _table(repeats):
    lengths = [value & 15 for value in repeats for _ in range((value >> 4) + 1)]
    counts = [lengths.count(n) for n in range(14)]
    symbols = sorted(range(len(lengths)), key=lambda n: (lengths[n], n))
    return counts, symbols


_LITERAL = _table((
    11, 124, 8, 7, 28, 7, 188, 13, 76, 4, 10, 8, 12, 10, 12, 10, 8, 23, 8,
    9, 7, 6, 7, 8, 7, 6, 55, 8, 23, 24, 12, 11, 7, 9, 11, 12, 6, 7, 22, 5,
    7, 24, 6, 11, 9, 6, 7, 22, 7, 11, 38, 7, 9, 8, 25, 11, 8, 11, 9, 12,
    8, 12, 5, 38, 5, 38, 5, 11, 7, 5, 6, 21, 6, 10, 53, 8, 7, 24, 10, 27,
    44, 253, 253, 253, 252, 252, 252, 13, 12, 45, 12, 45, 12, 61, 12, 45,
    44, 173))
_LENGTH = _table((2, 35, 36, 53, 38, 23))
_DISTANCE = _table((2, 20, 53, 230, 247, 151, 248))
_BASE = (3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264)
_EXTRA = (0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8)


def decompress(data, limit):
    """Decode one stream, rejecting truncation, invalid copies and excess output."""
    position = buffer = available = 0

    def bits(count):
        nonlocal position, buffer, available
        while available < count:
            if position >= len(data):
                raise ValueError('The disk installer data is truncated. Download it again.')
            buffer |= data[position] << available
            position += 1
            available += 8
        value = buffer & ((1 << count) - 1)
        buffer >>= count
        available -= count
        return value

    def decode(table):
        counts, symbols = table
        code = first = index = 0
        for length in range(1, 14):
            code |= bits(1) ^ 1
            count = counts[length]
            if code < first + count:
                return symbols[index + code - first]
            index += count
            first = (first + count) << 1
            code <<= 1
        raise ValueError('Invalid compressed disk installer data.')

    coded, dictionary = bits(8), bits(8)
    if coded not in (0, 1) or dictionary not in (4, 5, 6):
        raise ValueError('Unsupported disk installer compression.')
    output = bytearray()
    while True:
        if bits(1):
            symbol = decode(_LENGTH)
            length = _BASE[symbol] + bits(_EXTRA[symbol])
            if length == 519:
                return bytes(output)
            extra = 2 if length == 2 else dictionary
            distance = (decode(_DISTANCE) << extra) + bits(extra) + 1
            if distance > len(output):
                raise ValueError('Invalid back-reference in disk installer data.')
            if len(output) + length > limit:
                raise ValueError('Disk installer data exceeds the expected game file size.')
            for _ in range(length):
                output.append(output[-distance])
        else:
            if len(output) >= limit:
                raise ValueError('Disk installer data exceeds the expected game file size.')
            output.append(decode(_LITERAL) if coded else bits(8))
