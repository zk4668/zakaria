"""تصنيف العلامات الحيوية والتحاليل."""
from __future__ import annotations

import re

from app.constants import LabFlag, VitalFlag


# ============================================================== التصنيف التلقائي (flags)
def classify_vitals(bp: str | None, hr: int | None, temp: float | None, spo2: int | None) -> str:
    sys_ = dia = None
    if bp:
        sys_, dia = (int(x) for x in bp.split("/"))
    critical = ((sys_ is not None and (sys_ >= 180 or sys_ < 80)) or (dia is not None and dia >= 120)
                or (hr is not None and (hr >= 130 or hr <= 40)) or (spo2 is not None and spo2 < 90)
                or (temp is not None and (temp >= 39.5 or temp <= 35)))
    if critical:
        return VitalFlag.CRITICAL
    abnormal = ((sys_ is not None and (sys_ >= 140 or sys_ < 90)) or (dia is not None and (dia >= 90 or dia < 60))
                or (hr is not None and (hr > 100 or hr < 50)) or (spo2 is not None and spo2 < 95)
                or (temp is not None and (temp >= 38 or temp < 36)))
    return VitalFlag.ABNORMAL if abnormal else VitalFlag.NORMAL


def classify_lab(value_num: float | None, ref_range: str | None) -> str:
    if value_num is None or not ref_range:
        return LabFlag.NORMAL
    rng = ref_range.replace(" ", "")
    if m := re.fullmatch(r"<=?([0-9.]+)", rng):
        hi = float(m[1])
        return LabFlag.CRITICAL if value_num > hi * 2 else LabFlag.HIGH if value_num > hi else LabFlag.NORMAL
    if m := re.fullmatch(r">=?([0-9.]+)", rng):
        lo = float(m[1])
        return LabFlag.CRITICAL if value_num < lo * 0.5 else LabFlag.LOW if value_num < lo else LabFlag.NORMAL
    if m := re.fullmatch(r"([0-9.]+)-([0-9.]+)", rng):
        lo, hi = float(m[1]), float(m[2])
        if value_num > hi * 1.5 or value_num < lo * 0.5:
            return LabFlag.CRITICAL
        return LabFlag.HIGH if value_num > hi else LabFlag.LOW if value_num < lo else LabFlag.NORMAL
    return LabFlag.NORMAL
