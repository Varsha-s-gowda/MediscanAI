import os
import torch
import torch.nn as nn
from torchvision import transforms
from PIL import Image
import numpy as np
import base64
import io
import time
from typing import Dict, Any, Optional

from torchvision.models import efficientnet_b0, EfficientNet_B0_Weights
from gradcam import GradCAM, overlay_heatmap, MIN_EXPLANATION_CONFIDENCE
from logger import get_logger

logger = get_logger("cavity_engine")

class CavityClassifier(nn.Module):
    def __init__(self, num_classes: int = 2):
        super(CavityClassifier, self).__init__()
        self.backbone = efficientnet_b0(weights=EfficientNet_B0_Weights.DEFAULT)
        num_features = self.backbone.classifier[1].in_features
        self.backbone.classifier = nn.Sequential(
            nn.Dropout(0.3),
            nn.Linear(num_features, 256),
            nn.SiLU(),
            nn.Dropout(0.2),
            nn.Linear(256, num_classes)
        )

    def forward(self, x):
        return self.backbone(x)

class CavityInferenceEngine:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(CavityInferenceEngine, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, model_path: str = "backend/cavity_model.pth"):
        if getattr(self, "_initialized", False):
            return

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model_path = model_path
        self.classes = ["Normal / Healthy", "Cavity Detected"]
        self.model: Optional[CavityClassifier] = None
        self.grad_cam: Optional[GradCAM] = None
        self.target_layer = None

        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        self._initialized = True

    def _load_model(self):
        if self.model is not None:
            return

        logger.info("Initializing Cavity Detection Model (EfficientNet-B0)...")
        model = CavityClassifier(num_classes=2)
        
        # Check if custom trained weights exist
        weight_candidate = self.model_path
        if not os.path.exists(weight_candidate):
            # Check relative to backend directory or project root
            alt_path = os.path.join(os.path.dirname(__file__), "cavity_model.pth")
            if os.path.exists(alt_path):
                weight_candidate = alt_path

        if os.path.exists(weight_candidate):
            try:
                state_dict = torch.load(weight_candidate, map_location="cpu")
                model.load_state_dict(state_dict)
                logger.info(f"Loaded trained cavity model weights from: {weight_candidate}")
            except Exception as e:
                logger.error(f"Error loading cavity model weights: {e}. Running with pretrained EfficientNet-B0 features.")
        else:
            logger.info(f"No custom cavity weights at {weight_candidate}. Running with pretrained EfficientNet-B0 features.")

        model = model.to(self.device)
        model.eval()

        self.model = model
        # Target the complete final feature block of EfficientNet-B0
        # (Conv2d -> BatchNorm -> SiLU), not just its inner Conv2d. This is the
        # feature map that the classifier actually receives.
        self.target_layer = self.model.backbone.features[-1]
        try:
            self.grad_cam = GradCAM(self.model, self.target_layer)
        except Exception as e:
            logger.warning(f"Could not hook Grad-CAM for cavity model: {e}")
            self.grad_cam = None

    def predict(self, image: Image.Image) -> Dict[str, Any]:
        """Runs inference on a dental photo/X-ray to detect caries/cavities."""
        self._load_model()

        if image.mode != "RGB":
            image = image.convert("RGB")

        input_tensor = self.transform(image).unsqueeze(0).to(self.device)

        with torch.no_grad():
            logits = self.model(input_tensor)
            probs = torch.softmax(logits, dim=1).cpu().numpy()[0]

        raw_pred_idx = int(np.argmax(probs))
        pred_idx = raw_pred_idx
        confidence = float(probs[pred_idx]) * 100.0
        prediction_label = self.classes[pred_idx]

        # Apply confidence threshold: only report Cavity if model is confident (>55%)
        # This reduces false positives on normal teeth caused by mixed-label training data
        CAVITY_THRESHOLD = 55.0
        is_cavity = (pred_idx == 1) and (float(probs[1]) * 100.0 >= CAVITY_THRESHOLD)

        # If below threshold, treat as Normal regardless of argmax
        if pred_idx == 1 and not is_cavity:
            pred_idx = 0
            prediction_label = self.classes[0]
            confidence = float(probs[0]) * 100.0

        severity = "Moderate to High Risk" if (is_cavity and confidence > 75) else ("Mild / Incipient" if is_cavity else "Normal")
        recommendation = (
            "Dental caries lesion detected. Clinical evaluation, bitewing radiograph confirmation, and restorative filling/fluoride seal treatment are advised."
            if is_cavity else
            "Dentition appears sound without prominent carious cavitation. Maintain standard oral hygiene, twice-daily brushing, and 6-month routine prophylaxis."
        )

        # Class-aware Grad-CAM. Generate the explanation only for the class that
        # is actually reported, and only when the prediction is abnormal and
        # confident enough to support a spatial explanation.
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
            gradcam_explanation = "The Grad-CAM engine is not initialized for the dental model."
        elif not is_cavity:
            if confidence < MIN_EXPLANATION_CONFIDENCE:
                gradcam_status = "withheld_low_confidence_normal"
                gradcam_label = "No Grad-CAM: NORMAL prediction is low-confidence"
                if raw_pred_idx == 1:
                    gradcam_explanation = (
                        f"The model's raw cavity score was {float(probs[1]) * 100.0:.1f}%, which did not meet the "
                        f"{CAVITY_THRESHOLD:.0f}% reporting threshold. The reported NORMAL result "
                        f"(confidence {confidence:.1f}%) is inconclusive; clinical examination is recommended."
                    )
                else:
                    gradcam_explanation = (
                        f"The model classified this image as NORMAL with {confidence:.1f}% confidence, "
                        f"below the {MIN_EXPLANATION_CONFIDENCE:.0f}% threshold required for a reliable spatial explanation. "
                        "The result is inconclusive; clinical examination is recommended."
                    )
            else:
                gradcam_status = "not_applicable_normal"
                gradcam_label = "No Grad-CAM heatmap for a NORMAL prediction"
                gradcam_explanation = (
                    "The model classified this dental image as NORMAL / HEALTHY. "
                    "A disease-localization heatmap is intentionally not shown because there is no predicted cavity to localize."
                )
        elif confidence < MIN_EXPLANATION_CONFIDENCE:
            gradcam_status = "withheld_low_confidence"
            gradcam_label = "Grad-CAM withheld: prediction confidence below explanation threshold"
            gradcam_explanation = (
                f"The model predicted a cavity with {confidence:.1f}% confidence, below the "
                f"{MIN_EXPLANATION_CONFIDENCE:.0f}% threshold required for a reliable spatial explanation. "
                "The finding is inconclusive; interpret with caution."
            )
        else:
            try:
                cam_tensor = input_tensor.clone().requires_grad_(True)
                heatmap = self.grad_cam.generate_heatmap(cam_tensor, class_idx=pred_idx)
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
                            f"The heatmap highlights the regions of this dental image that most influenced the model's "
                            f"'{prediction_label}' prediction (confidence {confidence:.1f}%)."
                        )
                    else:
                        gradcam_status = "unavailable"
                        gradcam_label = "Grad-CAM unavailable"
                        gradcam_explanation = "The Grad-CAM engine returned an empty heatmap for this image."
            except Exception as e:
                logger.warning(f"Failed generating Grad-CAM for cavity: {e}")
                gradcam_status = "error"
                gradcam_label = "Grad-CAM generation failed"
                gradcam_explanation = f"Grad-CAM could not be generated: {e}"

        return {
            "success": True,
            "prediction": prediction_label,
            "confidence": round(confidence, 1),
            "is_cavity": is_cavity,
            "severity": severity,
            "recommendation": recommendation,
            "class_probabilities": {
                "Normal": round(float(probs[0]) * 100, 1),
                "Cavity": round(float(probs[1]) * 100, 1)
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
