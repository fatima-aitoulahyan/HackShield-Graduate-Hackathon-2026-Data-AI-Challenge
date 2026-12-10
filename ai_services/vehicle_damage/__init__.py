"""Service Vehicle Damage Detection (YOLOv8 + VehiDE).

    from ai_services.vehicle_damage import analyze_images
    result = analyze_images(["photo1.jpg", "photo2.jpg"], annotated_dir="out/")
    result["damage_detected"], result["classes"], result["per_image"]
"""
from .detector import analyze_images, detect_damage, get_model_info

__all__ = ["analyze_images", "detect_damage", "get_model_info"]
