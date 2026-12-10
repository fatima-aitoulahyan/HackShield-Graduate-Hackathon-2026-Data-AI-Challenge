"""Détection de dégâts avec YOLOv8.

- Le modèle est chargé UNE fois par processus (chargement paresseux, thread-safe).
- Le modèle VehiDE ne détecte que le TYPE de dégât (dent, scratch...), pas la
  partie du véhicule. `vehicle_part` reste donc None, sauf si un `part_locator`
  est fourni (modèle de segmentation des pièces, par exemple). Le service Fraud
  Detection sait que cette information est absente et n'invente pas de comparaison.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Callable, Optional

DEFAULT_WEIGHTS = Path(__file__).resolve().parents[1] / "best.pt"
DEFAULT_CONF = float(os.getenv("HACKSHIELD_YOLO_CONF", "0.25"))
DEFAULT_IMGSZ = int(os.getenv("HACKSHIELD_YOLO_IMGSZ", "640"))

_model = None
_model_lock = threading.Lock()

# (bbox_xyxy, (largeur, hauteur)) -> nom de zone ("left_door"...) ou None
PartLocator = Callable[[list, tuple], Optional[str]]


def _weights_path() -> Path:
    return Path(os.getenv("HACKSHIELD_YOLO_WEIGHTS", str(DEFAULT_WEIGHTS)))


def get_model():
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from ultralytics import YOLO  # import tardif : lourd

                path = _weights_path()
                if not path.exists():
                    raise FileNotFoundError(f"Poids YOLO introuvables : {path}")
                _model = YOLO(str(path))
    return _model


def get_model_info() -> dict:
    path = _weights_path()
    return {"weights": path.name, "exists": path.exists()}


def detect_damage(
    image_path,
    annotated_path=None,
    conf: float = DEFAULT_CONF,
    imgsz: int = DEFAULT_IMGSZ,
    part_locator: Optional[PartLocator] = None,
    model=None,
) -> dict:
    """Analyse UNE image. `model` permet d'injecter un faux modèle dans les tests."""
    model = model or get_model()
    results = model.predict(source=str(image_path), conf=conf, imgsz=imgsz, save=False, verbose=False)
    result = results[0]

    height, width = result.orig_shape[:2]
    names = result.names
    detections = []
    boxes = result.boxes
    if boxes is not None:
        for box in boxes:
            class_id = int(box.cls[0])
            bbox = [round(float(v), 1) for v in box.xyxy[0].tolist()]
            area = max(0.0, (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]))
            detections.append(
                {
                    "class_id": class_id,
                    "class_name": names.get(class_id, str(class_id)) if isinstance(names, dict) else names[class_id],
                    "confidence": round(float(box.conf[0]), 4),
                    "bbox": bbox,
                    "area_ratio": round(area / (width * height), 4) if width and height else None,
                    "vehicle_part": part_locator(bbox, (width, height)) if part_locator else None,
                }
            )

    saved = None
    if annotated_path and detections:
        from PIL import Image

        Path(annotated_path).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(result.plot()[..., ::-1]).save(annotated_path)  # BGR -> RGB
        saved = str(annotated_path)

    return {
        "detections": detections,
        "damage_detected": bool(detections),
        "image_size": [width, height],
        "annotated_image": saved,
    }


def analyze_images(
    image_paths,
    annotated_dir=None,
    conf: float = DEFAULT_CONF,
    part_locator: Optional[PartLocator] = None,
    model=None,
) -> dict:
    """Analyse toutes les photos d'un dossier et agrège le résultat."""
    per_image, all_dets, errors = [], [], []
    for index, path in enumerate(image_paths):
        annotated = None
        if annotated_dir:
            annotated = Path(annotated_dir) / f"{index}_{Path(path).stem}_annotated.jpg"
        try:
            res = detect_damage(path, annotated, conf=conf, part_locator=part_locator, model=model)
        except Exception as exc:  # une photo illisible ne doit pas bloquer les autres
            errors.append({"image": str(path), "error": str(exc)})
            per_image.append({"image": str(path), "error": str(exc), "detections": [], "damage_detected": False})
            continue
        res["image"] = str(path)
        per_image.append(res)
        all_dets.extend(res["detections"])

    parts = sorted({d["vehicle_part"] for d in all_dets if d["vehicle_part"]})
    return {
        "images_analyzed": len(per_image) - len(errors),
        "images_failed": len(errors),
        "damage_detected": bool(all_dets),
        "detection_count": len(all_dets),
        "classes": sorted({d["class_name"] for d in all_dets}),
        "max_confidence": max((d["confidence"] for d in all_dets), default=None),
        "vehicle_parts": parts,
        "vehicle_part_available": bool(parts),
        "per_image": per_image,
        "errors": errors,
    }
