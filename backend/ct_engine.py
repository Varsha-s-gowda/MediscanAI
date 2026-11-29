import os
import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image
import numpy as np
from typing import Dict, Any, Optional

from gradcam import GradCAM, overlay_heatmap, MIN_EXPLANATION_CONFIDENCE
from logger import get_logger

logger = get_logger("ct_engine")

class CTInferenceEngine:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(CTInferenceEngine, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, model_path: Optional[str] = None):
        if getattr(self, "_initialized", False):
            return

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model_path = model_path
        self.classes = ["Normal / No Stone Detected", "Kidney Stone Detected"]
        self.model: Optional[nn.Module] = None
        self.grad_cam: Optional[GradCAM] = None
        self.target_layer = None

        # Preprocessing matching ct-scan-classifier exactly
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        self._initialized = True

    def _get_candidate_model_paths(self):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.abspath(os.path.join(script_dir, ".."))
        candidates = []
        if self.model_path:
            candidates.append(self.model_path)
        candidates.extend([
            os.path.join(project_root, "ct-scan-classifier", "src", "kidney_stone_model.pth"),
            os.path.join(script_dir, "kidney_stone_model.pth"),
            os.path.join(script_dir, "models", "kidney_stone_model.pth"),
            os.path.join(project_root, "src", "kidney_stone_model.pth"),
            os.path.join(os.getcwd(), "ct-scan-classifier", "src", "kidney_stone_model.pth"),
            os.path.join(os.getcwd(), "src", "kidney_stone_model.pth"),
            os.path.join(os.getcwd(), "kidney_stone_model.pth")
        ])
        return candidates

    def _load_model(self):
        if self.model is not None:
            return

        logger.info("Initializing CT Scan Kidney Stone Model (MobileNetV2)...")
        # MobileNetV2 architecture matching training.py and test_model.py
        model = models.mobilenet_v2(weights=None)
        model.classifier[1] = nn.Linear(model.last_channel, 1)

        candidate_paths = self._get_candidate_model_paths()
        loaded = False
        for path in candidate_paths:
            if os.path.exists(path):
                try:
                    state_dict = torch.load(path, map_location=self.device)
                    model.load_state_dict(state_dict)
                    logger.info(f"Loaded trained kidney stone model weights from: {path}")
                    loaded = True
                    break
                except Exception as e:
                    logger.error(f"Failed to load weights from {path}: {e}")

        if not loaded:
            logger.warning(f"No trained kidney_stone_model.pth found in candidates: {candidate_paths[:3]}")

        model = model.to(self.device)
        model.eval()
        self.model = model

        # Hook Grad-CAM on the last feature layer of MobileNetV2
        try:
            self.target_layer = self.model.features[-1]
            self.grad_cam = GradCAM(self.model, self.target_layer)
        except Exception as e:
            logger.warning(f"Could not hook Grad-CAM for CT scan model: {e}")
            self.grad_cam = None

    def predict(self, image: Image.Image) -> Dict[str, Any]:
        """Runs inference on a CT scan slice to detect kidney stones."""
        self._load_model()

        if image.mode != "RGB":
            image = image.convert("RGB")

        input_tensor = self.transform(image).unsqueeze(0).to(self.device)

        with torch.no_grad():
            logits = self.model(input_tensor)
            stone_prob = torch.sigmoid(logits).item()

        is_stone = bool(stone_prob > 0.5)
        if is_stone:
            prediction_label = "Kidney Stone Detected"
            confidence = float(stone_prob) * 100.0
            # Single-logit binary model: index 1 is the positive (stone) class.
            pred_class_idx = 1
            severity = "High Priority" if confidence > 80.0 else "Moderate"
            recommendation = (
                "CT scan slice indicates radiographic evidence of renal calculi (kidney stone). "
                "Clinical correlation with non-contrast abdominal/pelvic CT, renal function tests, and urological consultation is recommended."
            )
        else:
            prediction_label = "Normal / No Stone Detected"
            confidence = float(1.0 - stone_prob) * 100.0
            # Single-logit binary model: index 0 is the negative (normal) class.
            pred_class_idx = 0
            severity = "Normal"
            recommendation = (
                "No prominent renal calculi or kidney stone opacities detected on the scanned slice. "
                "Maintain adequate hydration and routine metabolic evaluation if symptomatic."
            )

        # Class-aware Grad-CAM: only explain an abnormal prediction, and only
        # when the model's confidence is high enough for a spatial explanation
        # to be meaningful. Normal predictions intentionally get no heatmap.
        heatmap_base64 = None
        overlay_base64 = None
        gradcam_available = False
        gradcam_status = "not_generated"
        gradcam_label = None
        gradcam_explanation = None
        gradcam_class = None
        gradcam_confidence = None

        if self.grad_cam is None:
            gradcam_status = "unavailable"
            gradcam_label = "Grad-CAM unavailable"
            gradcam_explanation = "The Grad-CAM engine is not initialized for the CT model."
        elif not is_stone:
            if confidence < MIN_EXPLANATION_CONFIDENCE:
                gradcam_status = "withheld_low_confidence_normal"
                gradcam_label = "No Grad-CAM: NORMAL prediction is low-confidence"
                gradcam_explanation = (
                    f"The model classified this CT slice as NORMAL with {confidence:.1f}% confidence, "
                    f"below the {MIN_EXPLANATION_CONFIDENCE:.0f}% threshold required for a reliable spatial explanation. "
                    "The result is inconclusive; clinical correlation is recommended."
                )
            else:
                gradcam_status = "not_applicable_normal"
                gradcam_label = "No Grad-CAM heatmap for a NORMAL prediction"
                gradcam_explanation = (
                    "The model classified this CT slice as NORMAL (no stone detected). "
                    "A disease-localization heatmap is intentionally not shown because there is no predicted stone to localize."
                )
        elif confidence < MIN_EXPLANATION_CONFIDENCE:
            gradcam_status = "withheld_low_confidence"
            gradcam_label = "Grad-CAM withheld: prediction confidence below explanation threshold"
            gradcam_explanation = (
                f"The model predicted a kidney stone with {confidence:.1f}% confidence, below the "
                f"{MIN_EXPLANATION_CONFIDENCE:.0f}% threshold required for a reliable spatial explanation. "
                "The finding is inconclusive; interpret with caution."
            )
        else:
            try:
                cam_tensor = input_tensor.clone().requires_grad_(True)
                heatmap = self.grad_cam.generate_heatmap(cam_tensor, class_idx=pred_class_idx)
                if heatmap is None or float(heatmap.max()) <= 1e-8:
                    gradcam_status = "unavailable"
                    gradcam_label = "Grad-CAM unavailable"
                    gradcam_explanation = (
                        "The model produced no class-discriminative spatial signal for this image, so no reliable "
                        "heatmap could be generated."
                    )
                else:
                    heatmap_base64, overlay_base64 = overlay_heatmap(heatmap, image, alpha=0.45)
                    if heatmap_base64 and overlay_base64:
                        gradcam_available = True
                        gradcam_status = "generated"
                        gradcam_class = prediction_label
                        gradcam_confidence = round(confidence, 1)
                        gradcam_label = f"Grad-CAM: regions contributing to '{prediction_label}'"
                        gradcam_explanation = (
                            f"The heatmap highlights the regions of this CT slice that most influenced the model's "
                            f"'{prediction_label}' prediction (confidence {confidence:.1f}%)."
                        )
                    else:
                        gradcam_status = "unavailable"
                        gradcam_label = "Grad-CAM unavailable"
                        gradcam_explanation = "The Grad-CAM engine returned an empty heatmap for this image."
            except Exception as e:
                logger.warning(f"Failed generating Grad-CAM for CT scan: {e}")
                gradcam_status = "error"
                gradcam_label = "Grad-CAM generation failed"
                gradcam_explanation = f"Grad-CAM could not be generated: {e}"

        return {
            "success": True,
            "prediction": prediction_label,
            "confidence": round(confidence, 1),
            "is_stone": is_stone,
            "severity": severity,
            "recommendation": recommendation,
            "stone_probability": round(float(stone_prob) * 100.0, 1),
            "class_probabilities": {
                "Normal": round(float(1.0 - stone_prob) * 100.0, 1),
                "Stone": round(float(stone_prob) * 100.0, 1)
            },
            "heatmap": overlay_base64,
            "heatmap_only": heatmap_base64,
            "gradcam_available": gradcam_available,
            "gradcam_status": gradcam_status,
            "gradcam_label": gradcam_label,
            "gradcam_explanation": gradcam_explanation,
            "gradcam_class": gradcam_class,
            "gradcam_confidence": gradcam_confidence,
        }
