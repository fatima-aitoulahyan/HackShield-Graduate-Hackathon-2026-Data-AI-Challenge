"""Validation et normalisation des champs extraits.

Principe : on n'invente jamais une valeur. Un champ douteux est mis à None et un
avertissement est ajouté ; le module Fraud Detection pourra s'en servir.
"""
from datetime import date

from .constants import (ACCIDENT_TYPES, DAMAGE_ZONES, REQUIRED_FIELDS,
                        TYPES_WITHOUT_REQUIRED_DAMAGE)


def _to_date(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def validate_extraction(fields, today=None):
    today = today or date.today()
    warnings, clean = [], {}

    # date
    raw_date = fields.get("accident_date")
    parsed = _to_date(raw_date) if raw_date else None
    if raw_date and parsed is None:
        warnings.append(f"accident_date_invalid:{raw_date}")
    elif parsed and parsed > today:
        warnings.append(f"accident_date_in_future:{parsed.isoformat()}")
        parsed = None
    elif parsed and parsed.year < 2000:
        warnings.append(f"accident_date_implausible:{parsed.isoformat()}")
        parsed = None
    clean["accident_date"] = parsed.isoformat() if parsed else None

    # lieu
    location = (fields.get("location") or "").strip(" .;,")
    clean["location"] = location if 2 <= len(location) <= 120 else None

    # type d'accident
    acc_type = (fields.get("accident_type") or "").strip().lower() or None
    if acc_type and acc_type not in ACCIDENT_TYPES:
        warnings.append(f"accident_type_unknown:{acc_type}")
        acc_type = None
    clean["accident_type"] = acc_type

    # dégâts
    damages = list(fields.get("declared_damages") or [])
    if fields.get("declared_damage") and fields["declared_damage"] not in damages:
        damages.insert(0, fields["declared_damage"])
    valid_damages = []
    for zone in damages:
        if zone in DAMAGE_ZONES:
            if zone not in valid_damages:
                valid_damages.append(zone)
        else:
            warnings.append(f"damage_zone_unknown:{zone}")
    clean["declared_damage"] = valid_damages[0] if valid_damages else None
    clean["declared_damages"] = valid_damages

    # contrat / plaque
    policy = (fields.get("policy_number") or "").strip().upper()
    clean["policy_number"] = policy if 5 <= len(policy) <= 30 else None
    plate = (fields.get("vehicle_plate") or "").strip().upper()
    clean["vehicle_plate"] = plate or None

    # complétude
    required = list(REQUIRED_FIELDS)
    if acc_type in TYPES_WITHOUT_REQUIRED_DAMAGE:
        required.remove("declared_damage")
    missing = [name for name in required if not clean.get(name)]
    for name in missing:
        warnings.append(f"missing_field:{name}")
    completeness = round((len(required) - len(missing)) / len(required), 2)

    return {
        "data": clean,
        "warnings": warnings,
        "missing_fields": missing,
        "is_valid": not missing,
        "completeness": completeness,
    }
