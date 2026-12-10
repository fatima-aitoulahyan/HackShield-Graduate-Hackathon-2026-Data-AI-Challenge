"""Valeurs normalisées partagées par tous les fichiers du service."""

ACCIDENT_TYPES = {
    "collision",
    "theft",
    "fire",
    "glass_breakage",
    "natural_event",
    "vandalism",
}

# Types pour lesquels une zone endommagée n'est pas obligatoire dans la déclaration
TYPES_WITHOUT_REQUIRED_DAMAGE = {"theft"}


def _build_damage_zones():
    zones = {
        "front_bumper", "rear_bumper", "bumper", "hood", "trunk", "windshield",
        "rear_window", "window", "headlight", "taillight", "mirror", "roof", "wheel",
    }
    for side in ("left", "right"):
        for kind in ("door", "fender"):
            zones.add(f"{side}_{kind}")
            for pos in ("front", "rear"):
                zones.add(f"{side}_{pos}_{kind}")
    return zones


DAMAGE_ZONES = _build_damage_zones()

REQUIRED_FIELDS = ("accident_date", "location", "accident_type", "declared_damage")
