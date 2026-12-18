import numpy as np
import onnxruntime as ort
from PIL import Image

from download_model import MODEL_PATH
from labels import LABELS

MIN_SCORE = 0.4
OUTPUTS = ["num_detections", "detection_boxes", "detection_scores", "detection_classes"]


class Detector:
    def __init__(self) -> None:
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(MODEL_PATH), sess_options=options, providers=["CPUExecutionProvider"]
        )

    def detect(self, image: Image.Image) -> list[dict]:
        tensor = np.asarray(image, dtype=np.uint8)[None, ...]
        count, boxes, scores, classes = self.session.run(OUTPUTS, {"inputs": tensor})
        detections = []
        limit = int(count[0])
        for box, score, class_id in zip(boxes[0][:limit], scores[0][:limit], classes[0][:limit]):
            label = LABELS.get(int(class_id))
            if not label or not MIN_SCORE <= float(score) <= 1:
                continue
            y1, x1, y2, x2 = np.clip(box, 0, 1)
            if not (x2 > x1 and y2 > y1):
                continue
            detections.append({
                "class_id": int(class_id),
                "label": label,
                "score": round(float(score), 4),
                "box": {
                    "x": round(float(x1), 5),
                    "y": round(float(y1), 5),
                    "width": round(float(x2 - x1), 5),
                    "height": round(float(y2 - y1), 5),
                },
            })
        return sorted(detections, key=lambda row: row["score"], reverse=True)
