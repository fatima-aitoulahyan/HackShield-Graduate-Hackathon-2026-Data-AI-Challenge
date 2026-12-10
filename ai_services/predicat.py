from pathlib import Path
import cv2
from ultralytics import YOLO

# 1. Charger le modèle entraîné (chemin relatif au fichier courant)
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "best.pt"
IMAGE_PATH = BASE_DIR / "test1.jpg"

model = YOLO(str(MODEL_PATH))

# 2. Effectuer la prédiction
results = model.predict(
    source=str(IMAGE_PATH),
    conf=0.25,
    imgsz=640,
    save=True,
    show=False,
)

# 3. Afficher les résultats
for result in results:
    boxes = result.boxes
    num_objects = len(boxes) if boxes is not None else 0
    print(f"Nombre d'objets détectés : {num_objects}")

    if boxes is not None:
        for box in boxes:
            class_id = int(box.cls[0])
            confidence = float(box.conf[0])
            class_name = result.names.get(class_id, class_id)
            print(f"Classe : {class_name} | Confiance : {confidence:.2f}")

    # Afficher l'image annotée (nécessite un environnement graphique)
    annotated_image = result.plot()
    cv2.imshow("YOLOv8 - Prediction", annotated_image)
    cv2.waitKey(0)

cv2.destroyAllWindows()