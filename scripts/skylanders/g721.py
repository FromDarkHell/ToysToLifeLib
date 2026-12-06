# Port of the G.721 encoder from the Sun Microsystems CCITT G.711/G.721/G.723 reference
# implementation (g72x.c, g721.c).


#
# This source code is a product of Sun Microsystems, Inc. and is provided
# for unrestricted use.  Users may copy or modify this source code without
# charge.
#
# SUN SOURCE CODE IS PROVIDED AS IS WITH NO WARRANTIES OF ANY KIND INCLUDING
# THE WARRANTIES OF DESIGN, MERCHANTIBILITY AND FITNESS FOR A PARTICULAR
# PURPOSE, OR ARISING FROM A COURSE OF DEALING, USAGE OR TRADE PRACTICE.
#
# Sun source code is provided with no support and without any obligation on
# the part of Sun Microsystems, Inc. to assist in its use, correction,
# modification or enhancement.
#
# SUN MICROSYSTEMS, INC. SHALL HAVE NO LIABILITY WITH RESPECT TO THE
# INFRINGEMENT OF COPYRIGHTS, TRADE SECRETS OR ANY PATENTS BY THIS SOFTWARE
# OR ANY PART THEREOF.
#
# In no event will Sun Microsystems, Inc. be liable for any lost revenue
# or profits or other special, indirect and consequential damages, even if
# Sun has been advised of the possibility of such damages.
#
# Sun Microsystems, Inc.
# 2550 Garcia Avenue
# Mountain View, California  94043

import array
from typing import List

POWER2 = [
    0x1, 0x2, 0x4, 0x8, 0x10, 0x20, 0x40, 0x80,
    0x100, 0x200, 0x400, 0x800, 0x1000, 0x2000, 0x4000,
]  # fmt: skip

QUANTIZER_TABLE = [-124, 80, 178, 246, 300, 349, 400]
DQLN_TABLE = [
    -2048,
    4,
    135,
    213,
    273,
    323,
    373,
    425,
    425,
    373,
    323,
    273,
    213,
    135,
    4,
    -2048,
]
WI_TABLE = [-12, 18, 41, 64, 112, 198, 355, 1122, 1122, 355, 198, 112, 64, 41, 18, -12]
FI_TABLE = [
    0x000, 0x000, 0x000, 0x200, 0x200, 0x200, 0x600, 0xE00,
    0xE00, 0x600, 0x200, 0x200, 0x200, 0x000, 0x000, 0x000,
]  # fmt: skip

# The reference stores these in C shorts, where 0xFC20 reads back as -992
NEGATIVE_ZERO_FLOAT = 0xFC20 - 0x10000


def _quan(value: int, table: List[int]) -> int:
    for i, entry in enumerate(table):
        if value < entry:
            return i
    return len(table)


def _fmult(an: int, srn: int) -> int:
    """Multiplies a predictor coefficient by a value in the reference's 4-bit exp / 6-bit mantissa float format"""
    anmag = an if an > 0 else ((-an) & 0x1FFF)
    anexp = _quan(anmag, POWER2) - 6
    if anmag == 0:
        anmant = 32
    elif anexp >= 0:
        anmant = anmag >> anexp
    else:
        anmant = anmag << -anexp

    wanexp = anexp + ((srn >> 6) & 0xF) - 13
    wanmant = (anmant * (srn & 0x3F) + 0x30) >> 4
    retval = ((wanmant << wanexp) & 0x7FFF) if wanexp >= 0 else (wanmant >> -wanexp)

    return -retval if (an ^ srn) < 0 else retval


def _to_float(value: int) -> int:
    """Converts a signed magnitude to the reference's 4-bit exp / 6-bit mantissa float format"""
    if value == 0:
        return 0x20

    magnitude = abs(value)
    exponent = _quan(magnitude, POWER2)
    result = (exponent << 6) + ((magnitude << 6) >> exponent)
    return result if value > 0 else result - 0x400


class G721Encoder:
    """Stateful G.721 (32 kbit/s, 4-bit) ADPCM encoder for 8 kHz 16-bit linear PCM"""

    def __init__(self):
        self.yl = 34816
        self.yu = 544
        self.dms = 0
        self.dml = 0
        self.ap = 0
        self.a = [0, 0]
        self.pk = [0, 0]
        self.sr = [32, 32]
        self.b = [0] * 6
        self.dq = [32] * 6
        self.td = 0

    def _predictor_zero(self) -> int:
        return sum(_fmult(self.b[i] >> 2, self.dq[i]) for i in range(6))

    def _predictor_pole(self) -> int:
        return _fmult(self.a[1] >> 2, self.sr[1]) + _fmult(self.a[0] >> 2, self.sr[0])

    def _step_size(self) -> int:
        if self.ap >= 256:
            return self.yu

        y = self.yl >> 6
        dif = self.yu - y
        al = self.ap >> 2
        if dif > 0:
            y += (dif * al) >> 6
        elif dif < 0:
            y += (dif * al + 0x3F) >> 6
        return y

    @staticmethod
    def _quantize(d: int, y: int) -> int:
        dqm = abs(d)
        exponent = _quan(dqm >> 1, POWER2)
        mantissa = ((dqm << 7) >> exponent) & 0x7F
        dl = (exponent << 7) + mantissa
        dln = dl - (y >> 2)

        size = len(QUANTIZER_TABLE)
        i = _quan(dln, QUANTIZER_TABLE)
        if d < 0:
            return (size << 1) + 1 - i
        if i == 0:
            return (size << 1) + 1
        return i

    @staticmethod
    def _reconstruct(bSign: bool, dqln: int, y: int) -> int:
        dql = dqln + (y >> 2)
        if dql < 0:
            return -0x8000 if bSign else 0

        dex = (dql >> 7) & 15
        dqt = 128 + (dql & 127)
        dq = (dqt << 7) >> (14 - dex)
        return dq - 0x8000 if bSign else dq

    def _update(self, y: int, wi: int, fi: int, dq: int, sr: int, dqsez: int):
        pk0 = 1 if dqsez < 0 else 0
        magnitude = dq & 0x7FFF

        # TRANS: transition detector
        ylint = self.yl >> 15
        ylfrac = (self.yl >> 10) & 0x1F
        thr1 = (32 + ylfrac) << ylint
        thr2 = (31 << 10) if ylint > 9 else thr1
        dqthr = (thr2 + (thr2 >> 1)) >> 1
        bTransition = self.td != 0 and magnitude > dqthr

        # Quantizer scale factor adaptation
        self.yu = min(max(y + ((wi - y) >> 5), 544), 5120)
        self.yl += self.yu + ((-self.yl) >> 6)

        # Adaptive predictor coefficients
        a2p = 0
        if bTransition:
            self.a = [0, 0]
            self.b = [0] * 6
        else:
            pks1 = pk0 ^ self.pk[0]

            a2p = self.a[1] - (self.a[1] >> 7)
            if dqsez != 0:
                fa1 = self.a[0] if pks1 else -self.a[0]
                if fa1 < -8191:
                    a2p -= 0x100
                elif fa1 > 8191:
                    a2p += 0xFF
                else:
                    a2p += fa1 >> 5

                if pk0 ^ self.pk[1]:
                    if a2p <= -12160:
                        a2p = -12288
                    elif a2p >= 12416:
                        a2p = 12288
                    else:
                        a2p -= 0x80
                elif a2p <= -12416:
                    a2p = -12288
                elif a2p >= 12160:
                    a2p = 12288
                else:
                    a2p += 0x80

            self.a[1] = a2p

            self.a[0] -= self.a[0] >> 8
            if dqsez != 0:
                self.a[0] += 192 if pks1 == 0 else -192

            a1ul = 15360 - a2p
            self.a[0] = min(max(self.a[0], -a1ul), a1ul)

            for i in range(6):
                self.b[i] -= self.b[i] >> 8
                if dq & 0x7FFF:
                    self.b[i] += 128 if (dq ^ self.dq[i]) >= 0 else -128

        self.dq = [0] + self.dq[:5]
        if magnitude == 0:
            self.dq[0] = 0x20 if dq >= 0 else NEGATIVE_ZERO_FLOAT
        else:
            exponent = _quan(magnitude, POWER2)
            self.dq[0] = (exponent << 6) + ((magnitude << 6) >> exponent)
            if dq < 0:
                self.dq[0] -= 0x400

        self.sr[1] = self.sr[0]
        self.sr[0] = _to_float(sr) if sr > -32768 else NEGATIVE_ZERO_FLOAT

        self.pk[1] = self.pk[0]
        self.pk[0] = pk0

        # TONE: tone detector
        if bTransition:
            self.td = 0
        else:
            self.td = 1 if a2p < -11776 else 0

        # Adaptation speed control
        self.dms += (fi - self.dms) >> 5
        self.dml += ((fi << 2) - self.dml) >> 7

        if bTransition:
            self.ap = 256
        elif (
            y < 1536
            or self.td == 1
            or abs((self.dms << 2) - self.dml) >= (self.dml >> 3)
        ):
            self.ap += (0x200 - self.ap) >> 4
        else:
            self.ap += (-self.ap) >> 4

    def encode_sample(self, sample: int) -> int:
        """Encodes one signed 16-bit sample into a 4-bit code"""
        sl = sample >> 2  # 14-bit dynamic range

        sezi = self._predictor_zero()
        sez = sezi >> 1
        se = (sezi + self._predictor_pole()) >> 1

        d = sl - se

        y = self._step_size()
        code = G721Encoder._quantize(d, y)

        dq = G721Encoder._reconstruct(bool(code & 8), DQLN_TABLE[code], y)
        sr = se - (dq & 0x3FFF) if dq < 0 else se + dq
        dqsez = sr + sez - se

        self._update(y, WI_TABLE[code] << 5, FI_TABLE[code], dq, sr, dqsez)

        return code

    def encode(self, pcm: bytes) -> bytes:
        """
        Encodes signed 16-bit little-endian mono PCM into packed G.721 codes.
        Each output byte holds two samples, the first in the low nibble.
        """
        samples = array.array("h", pcm)
        if len(samples) % 2:
            samples.append(0)

        output = bytearray()
        for i in range(0, len(samples), 2):
            low = self.encode_sample(samples[i])
            high = self.encode_sample(samples[i + 1])
            output.append(low | (high << 4))

        return bytes(output)
