import zoneinfo
from typing import Optional

LEGACY_TIMEZONE_ALIASES: dict[str, str] = {
    "Asia/Calcutta": "Asia/Kolkata",
}


def normalize_iana_timezone(tz_name: Optional[str]) -> str:
    """Strip whitespace, default empty to UTC, and map legacy IANA aliases."""
    tz_str = tz_name.strip() if tz_name else "UTC"
    if not tz_str:
        return "UTC"
    return LEGACY_TIMEZONE_ALIASES.get(tz_str, tz_str)


def parse_iana_timezone(tz_name: Optional[str]) -> tuple[str, zoneinfo.ZoneInfo]:
    """Normalize and validate an IANA timezone identifier, returning (canonical_name, ZoneInfo)."""
    canonical = normalize_iana_timezone(tz_name)
    return canonical, zoneinfo.ZoneInfo(canonical)
