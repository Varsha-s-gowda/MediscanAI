import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image
import base64
from io import BytesIO
from typing import Tuple, Optional, Union, Callable
import os
import time
import logging
import threading

logger = logging.getLogger(__name__)

# A Grad-CAM map is a spatial explanation. It should only be shown when the
# model's decision is clear enough for that explanation to be meaningful.
# Below this confidence the class scores are close and a saliency map would
# imply spatial certainty that the model does not have.
MIN_EXPLANATION_CONFIDENCE = 60.0


def _last_conv2d(module: nn.Module) -> Optional[nn.Module]:
    """Returns the last Conv2d module inside ``module`` (searching backwards)."""
    for submodule in reversed(list(module.modules())):
        if isinstance(submodule, nn.Conv2d):
            return submodule
    return None


def find_target_layer(model: nn.Module) -> nn.Module:
    """
    Automatically discovers the most appropriate final spatial feature layer in
    a PyTorch vision model.

    The target is the feature map that is actually consumed by the classifier,
    not an arbitrary earlier convolution:

    * DenseNet-121: ``features.norm5`` (the terminal feature-normalisation layer
      whose output is passed to the classifier).
    * EfficientNet / MobileNet / VGG: the final ``features`` block (conv + norm +
      activation), so the captured map is the complete final feature map.
    * ResNet: the final residual block in ``layer4``.
    """
    if model is None:
        raise ValueError("Model is None; cannot locate target layer.")

    # 1. DenseNet / EfficientNet / MobileNet wrappers that expose a backbone.
    backbone = getattr(model, "backbone", None)
    if backbone is not None:
        features = getattr(backbone, "features", None)
        if features is not None:
            # DenseNet-121: the classifier consumes the output of norm5.
            norm5 = getattr(features, "norm5", None)
            if norm5 is not None:
                return norm5

            # DenseNet fallback: final dense block.
            denseblock4 = getattr(features, "denseblock4", None)
            if denseblock4 is not None:
                return _last_conv2d(denseblock4) or denseblock4

            # EfficientNet / MobileNet / VGG: final feature block.
            if isinstance(features, nn.Sequential) and len(features) > 0:
                return features[-1]
            return features

    # 2. ResNet architectures (ResNet-18, ResNet-50, etc.).
    layer4 = getattr(model, "layer4", None)
    if layer4 is not None and len(layer4) > 0:
        return layer4[-1]

    # 3. MobileNet / VGG features exposed directly on the model.
    features = getattr(model, "features", None)
    if features is not None:
        if isinstance(features, nn.Sequential) and len(features) > 0:
            return features[-1]
        return features

    # 4. Last resort: the final convolution in the model.
    last_conv = _last_conv2d(model)
    if last_conv is not None:
        return last_conv

    raise ValueError("Could not automatically locate a convolutional target layer in the model.")


def compute_lung_field_mask(image: Image.Image, size: Optional[Tuple[int, int]] = None) -> np.ndarray:
    """
    Builds a soft lung-field mask for a frontal chest radiograph.

    Grad-CAM explains where the network looked, but a model trained on a biased
    chest X-ray dataset can lock onto extra-pulmonary shortcuts (shoulders,
    arms, patient markers, table edges). For a chest study the explanation is
    only clinically meaningful inside the lung fields, so the activation map is
    constrained to that anatomy before it is displayed.

    The mask combines:

    * an image-derived body/lung segmentation (dark, air-filled regions inside
      the body silhouette), and
    * a soft anatomical prior (two lung ellipses) that removes the neck,
      shoulders, mediastinum and abdomen.

    Returns a float32 array in ``[0, 1]`` at the image size, or at ``size``
    (``(height, width)``) when provided. If segmentation fails, the anatomical
    prior is used on its own.
    """
    arr = np.array(image.convert("RGB"))
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape

    scale = 384.0 / float(max(h, w))
    if scale < 1.0:
        gh, gw = max(1, int(h * scale)), max(1, int(w * scale))
        gs = cv2.resize(gray, (gw, gh), interpolation=cv2.INTER_AREA)
    else:
        gs = gray.copy()
        gh, gw = h, w

    blurred = cv2.GaussianBlur(gs, (5, 5), 0)

    # Body silhouette: bright soft tissue/bone, closed and hole-filled.
    body_threshold = max(18, int(np.percentile(blurred, 35)))
    body = (blurred > body_threshold).astype(np.uint8) * 255
    body = cv2.morphologyEx(
        body, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))
    )
    inv = cv2.bitwise_not(body)
    flood = inv.copy()
    flood_mask = np.zeros((gh + 2, gw + 2), np.uint8)
    cv2.floodFill(flood, flood_mask, (0, 0), 255)
    body = cv2.bitwise_or(body, cv2.bitwise_not(flood))
    contours, _ = cv2.findContours(body, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        body = np.zeros_like(body)
        cv2.drawContours(body, [largest], -1, 255, -1)

    # Dark, air-filled lung tissue inside the body.
    body_values = blurred[body > 0]
    median_value = float(np.median(body_values)) if body_values.size else 128.0
    dark = ((blurred < median_value * 0.90) & (body > 0)).astype(np.uint8) * 255
    dark = cv2.morphologyEx(
        dark, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    )
    dark = cv2.morphologyEx(
        dark, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
    )

    num, labels, stats, centroids = cv2.connectedComponentsWithStats(dark, 8)
    segmented = np.zeros_like(dark)
    image_area = float(gh * gw)
    for i in range(1, num):
        _, _, _, _, area = stats[i]
        cx, cy = centroids[i]
        if area < 0.01 * image_area:
            continue
        if cy > 0.80 * gh:          # abdomen / diaphragm
            continue
        if 0.40 < (cx / gw) < 0.60:  # mediastinum / spine
            continue
        segmented[labels == i] = 255

    # Anatomical prior: two lung ellipses. Removes shoulders/neck/arms.
    prior = np.zeros_like(segmented)
    cv2.ellipse(
        prior,
        (int(0.29 * gw), int(0.43 * gh)),
        (int(0.21 * gw), int(0.25 * gh)),
        0, 0, 360, 255, -1,
    )
    cv2.ellipse(
        prior,
        (int(0.71 * gw), int(0.43 * gh)),
        (int(0.21 * gw), int(0.25 * gh)),
        0, 0, 360, 255, -1,
    )
    prior_blur = max(9, int(0.05 * min(gh, gw)) // 2 * 2 + 1)
    prior = cv2.GaussianBlur(prior, (prior_blur, prior_blur), 0)

    segmented_area = float(segmented.sum()) / 255.0
    if segmented_area < 0.02 * image_area or segmented_area > 0.60 * image_area:
        # Segmentation is unreliable: trust the anatomical prior alone.
        mask = prior.astype(np.float32) / 255.0
    else:
        mask = (segmented.astype(np.float32) / 255.0) * (prior.astype(np.float32) / 255.0)

    # Hard anatomical limits.
    mask[: int(0.16 * gh)] = 0.0
    mask[int(0.80 * gh):] = 0.0
    mask[:, int(0.47 * gw): int(0.53 * gw)] = 0.0

    smooth = max(9, int(0.05 * min(gh, gw)) // 2 * 2 + 1)
    mask = cv2.GaussianBlur(mask, (smooth, smooth), 0)

    if (gh, gw) != (h, w):
        mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)

    if size is not None:
        target_h, target_w = int(size[0]), int(size[1])
        mask = cv2.resize(mask, (target_w, target_h), interpolation=cv2.INTER_LINEAR)

    return np.clip(mask, 0.0, 1.0).astype(np.float32)


class GradCAM:
    """
    Grad-CAM implementation for the final spatial feature layer of a vision model.

    The implementation follows the original Grad-CAM formulation:

        alpha_c = (1 / Z) * sum_{i,j} dY^c / dA^k_{ij}
        L^c     = ReLU( sum_k alpha_c * A^k )

    where ``Y^c`` is the model's score for the requested class. Activations are
    captured from the exact forward pass that produced the prediction and
    gradients are captured from the same graph, so the map always belongs to the
    correct model instance and input image.

    Class-index convention for single-logit binary models: index ``0`` is the
    negative class and index ``1`` is the positive class. The score for the
    negative class is ``-logit`` (equivalently the gradient direction that
    increases the negative-class probability).
    """

    def __init__(
        self,
        model: nn.Module,
        target_layer: Optional[nn.Module] = None,
        activation: Optional[Callable[[torch.Tensor], torch.Tensor]] = None,
    ):
        self.model = model
        self.target_layer = target_layer if target_layer is not None else find_target_layer(model)
        # Some architectures (notably DenseNet) apply their final ReLU as a
        # functional operation *outside* the hooked module. Passing ``torch.relu``
        # here makes the captured activations match the feature map the
        # classifier actually receives.
        self.activation = activation
        self.gradients = None
        self.activations = None
        self._forward_handle = None
        self._backward_handle = None
        # The engine is shared across requests. Serialising generation prevents
        # one request's hooks/activations from being overwritten mid-pass by
        # another, which would attach the wrong map to an image.
        self._lock = threading.Lock()

    def _save_activation(self, module, inputs, output):
        """Captures the feature map produced by the target layer."""
        if isinstance(output, (tuple, list)):
            output = output[0]
        if not isinstance(output, torch.Tensor):
            return

        # Clone so later in-place operations (e.g. DenseNet's final ReLU) cannot
        # mutate the map after it has been captured.
        self.activations = output.detach().clone()

        # Register the gradient hook on the tensor produced by this exact
        # forward pass. Tensor hooks are more reliable than module backward
        # hooks for models that use in-place activations.
        self._backward_handle = output.register_hook(self._save_gradient)

    def _save_gradient(self, grad):
        if grad is not None:
            self.gradients = grad.detach().clone()

    @staticmethod
    def _class_score(output: torch.Tensor, class_idx: int) -> torch.Tensor:
        """
        Returns the scalar model score whose gradient defines the target class.

        For multi-class / multi-label outputs this is the requested logit. For a
        single-logit binary output, class 0 targets the negative class and class
        1 targets the positive class.
        """
        if output.dim() == 1:
            if output.numel() == 1:
                return output[0] if class_idx > 0 else -output[0]
            safe_idx = min(max(0, class_idx), output.numel() - 1)
            return output[safe_idx]

        if output.dim() == 2:
            if output.shape[1] == 1:
                return output[0, 0] if class_idx > 0 else -output[0, 0]
            safe_idx = min(max(0, class_idx), output.shape[1] - 1)
            return output[0, safe_idx]

        flat = output.reshape(output.shape[0], -1)[0]
        safe_idx = min(max(0, class_idx), flat.numel() - 1)
        return flat[safe_idx]

    @staticmethod
    def _compute_cam_numpy(gradients: torch.Tensor, activations: torch.Tensor, method: str = "gradcam++") -> np.ndarray:
        """
        Builds a single-channel class activation map from ``[C, H, W]``
        gradients and activations.

        ``gradcam++`` uses the second-order Grad-CAM++ weights, which produce
        tighter, better-localised hotspots than the plain spatially-averaged
        Grad-CAM weights. ``hires`` is the element-wise gradient x activation
        formulation used as a fallback when all rectified maps are empty.
        """
        if method == "hires":
            cam = (gradients * activations).sum(dim=0)
        elif method == "gradcam":
            weights = gradients.mean(dim=(1, 2), keepdim=True)
            cam = (weights * activations).sum(dim=0)
        else:  # gradcam++
            g2 = gradients * gradients
            g3 = g2 * gradients
            denom = 2.0 * g2 + activations.sum(dim=(1, 2), keepdim=True) * g3
            # Avoid division by zero / exploding alpha on flat gradient cells.
            denom = torch.where(
                denom.abs() > 1e-8, denom, torch.full_like(denom, 1e-8)
            )
            alpha = g2 / denom
            alpha = torch.nan_to_num(alpha, nan=0.0, posinf=0.0, neginf=0.0)
            weights = (alpha * torch.relu(gradients)).sum(dim=(1, 2), keepdim=True)
            cam = (weights * activations).sum(dim=0)

        cam = torch.relu(cam)
        cam_np = cam.detach().cpu().numpy().astype(np.float32)
        return np.nan_to_num(cam_np, nan=0.0, posinf=0.0, neginf=0.0)

    def generate_heatmap(self, input_tensor: torch.Tensor, class_idx: int = 0) -> np.ndarray:
        """Thread-safe entry point for Grad-CAM generation."""
        with self._lock:
            return self._generate_heatmap_locked(input_tensor, class_idx)

    def _generate_heatmap_locked(self, input_tensor: torch.Tensor, class_idx: int = 0) -> np.ndarray:
        """
        Generates a Grad-CAM heatmap for ``class_idx`` on ``input_tensor``.

        The model is placed in evaluation mode, but gradients are explicitly
        enabled so callers that happen to be inside ``torch.no_grad()`` still get
        a valid explanation. The returned array is a normalised ``[0, 1]`` map at
        the target layer's spatial resolution.
        """
        if input_tensor is None or input_tensor.dim() != 4:
            raise ValueError("Grad-CAM expects a 4-D input tensor [batch, channels, height, width].")

        if self.target_layer is None:
            self.target_layer = find_target_layer(self.model)

        # Empty maps use a minimal shape; consumers resize the map to the image
        # size, so the exact blank resolution is not meaningful.
        blank_heatmap = np.zeros((1, 1), dtype=np.float32)
        was_training = self.model.training
        self.model.eval()
        self.gradients = None
        self.activations = None

        # Remove any stale hooks from a previous interrupted call.
        self._remove_hooks()
        self._forward_handle = self.target_layer.register_forward_hook(self._save_activation)

        try:
            # Build a fresh leaf tensor so autograd always records the graph,
            # even if the caller passed a no-grad/inference-mode tensor.
            with torch.inference_mode(False), torch.enable_grad():
                cam_input = input_tensor.detach().clone().requires_grad_(True)
                self.model.zero_grad(set_to_none=True)
                output = self.model(cam_input)
                score = self._class_score(output, class_idx)
                score.backward()

            if self.gradients is None or self.activations is None:
                logger.warning(
                    "Grad-CAM hooks did not capture gradients or activations; returning blank heatmap."
                )
                return blank_heatmap

            gradients = self.gradients
            activations = self.activations
            if gradients.dim() == 4:
                gradients = gradients[0]
            if activations.dim() == 4:
                activations = activations[0]

            if gradients.shape != activations.shape:
                logger.warning(
                    "Grad-CAM gradient/activation shape mismatch (%s vs %s); returning blank heatmap.",
                    tuple(gradients.shape), tuple(activations.shape)
                )
                return blank_heatmap

            # Match the feature map that the classifier actually consumes when
            # the model applies its final activation outside the hooked module.
            if self.activation is not None:
                activations = self.activation(activations)

            cam_np = self._compute_cam_numpy(gradients, activations)

            # The weighted maps are rectified (ReLU), so an all-zero result means
            # there is genuinely no positive evidence for this class. In that
            # case fall back to HiResCAM (element-wise gradient x activation),
            # which still carries usable spatial information for the class.
            if float(cam_np.max()) <= 1e-8:
                cam_np = self._compute_cam_numpy(gradients, activations, method="hires")

            max_val = float(cam_np.max())
            if max_val <= 1e-8:
                return blank_heatmap

            # Scale to [0, 1]. The visual contrast/sharpening happens once the
            # low-resolution map is upsampled to the display image, where there
            # are enough pixels for a percentile-based background cut.
            cam_np = cam_np / max_val
            return np.clip(cam_np, 0.0, 1.0).astype(np.float32)

        except Exception as e:
            logger.error(f"Grad-CAM generation error: {e}")
            return blank_heatmap
        finally:
            self._remove_hooks()
            if was_training:
                self.model.train(was_training)

    def _remove_hooks(self):
        if self._forward_handle is not None:
            self._forward_handle.remove()
            self._forward_handle = None
        if self._backward_handle is not None:
            self._backward_handle.remove()
            self._backward_handle = None


def _prepare_overlay_arrays(
    heatmap: np.ndarray,
    original_img: Image.Image,
    alpha: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Prepares a colorised heatmap and an overlay at the original image size.

    The generated CAM lives on a very coarse grid (for example 7x7 for
    DenseNet-121 and MobileNetV2). Resizing that directly to a 1000px image
    produces a soft, image-wide wash. To keep the explanation localised:

    * upsample with bicubic interpolation;
    * subtract a low-activity percentile so the diffuse background floor is
      removed and only genuine hotspots survive;
    * apply a mild gamma curve to sharpen the peak;
    * apply only a light Gaussian blur (fixed small kernel, not 3% of the
      image size) to remove interpolation banding;
    * blend with an alpha ramp that is fully transparent outside the hotspot.
    """
    orig_np = np.array(original_img.convert("RGB"))
    orig_bgr = cv2.cvtColor(orig_np, cv2.COLOR_RGB2BGR)

    h_target, w_target = orig_bgr.shape[0], orig_bgr.shape[1]

    hm = np.asarray(heatmap, dtype=np.float32)
    hm = np.nan_to_num(hm, nan=0.0, posinf=0.0, neginf=0.0)

    if hm.size <= 1 or float(hm.max()) <= 1e-8:
        # No spatial signal: keep the original image untouched.
        blank = np.zeros((h_target, w_target), dtype=np.float32)
        return cv2.applyColorMap(np.uint8(255 * blank), cv2.COLORMAP_JET), orig_bgr.copy()

    hm = np.clip(hm, 0.0, 1.0)
    resized = cv2.resize(hm, (w_target, h_target), interpolation=cv2.INTER_CUBIC)
    resized = np.clip(resized, 0.0, 1.0)
    raw_resized = resized.copy()

    # Remove the diffuse low-activation floor. The percentile is kept moderate
    # so a broad, genuine finding (e.g. diffuse pneumonia) is not erased.
    floor = float(np.percentile(resized, 60.0))
    if 0.0 < floor < float(resized.max()):
        resized = np.clip(resized - floor, 0.0, None)

    peak = float(resized.max())
    if peak <= 1e-8:
        # The floor removed everything (very flat map). Keep the original
        # (normalised) map instead of presenting a blank overlay.
        resized = raw_resized

    peak = float(resized.max())
    if peak <= 1e-8:
        blank = np.zeros((h_target, w_target), dtype=np.float32)
        return cv2.applyColorMap(np.uint8(255 * blank), cv2.COLORMAP_JET), orig_bgr.copy()

    resized = resized / peak
    resized = np.power(resized, 1.45)

    # Light, size-aware blur: small fixed fraction capped so large images are
    # not turned into one giant blob.
    kernel_size = int(round(min(h_target, w_target) * 0.01))
    kernel_size = min(max(3, kernel_size), 15)
    if kernel_size % 2 == 0:
        kernel_size += 1
    resized = cv2.GaussianBlur(resized, (kernel_size, kernel_size), 0)
    resized = np.clip(resized, 0.0, 1.0)
    peak = float(resized.max())
    if peak > 1e-8:
        resized = resized / peak

    heatmap_color = cv2.applyColorMap(np.uint8(255 * resized), cv2.COLORMAP_JET)

    # Alpha ramp: fully clear outside the hotspot, increasing smoothly to the
    # requested opacity at the peak. This keeps normal tissue readable.
    ramp = np.clip((resized - 0.05) / 0.95, 0.0, 1.0) ** 0.75
    alpha_mask = (ramp * float(alpha))[:, :, np.newaxis]
    overlay = (
        heatmap_color.astype(np.float32) * alpha_mask
        + orig_bgr.astype(np.float32) * (1.0 - alpha_mask)
    )
    overlay = np.clip(overlay, 0, 255).astype(np.uint8)

    return heatmap_color, overlay


def overlay_heatmap(
    heatmap: np.ndarray,
    original_img: Image.Image,
    alpha: float = 0.6
) -> Tuple[str, str]:
    """
    Overlays a sharp, localized Grad-CAM heatmap onto the original image.

    Returns:
        Tuple of (heatmap_base64, overlay_base64) data URLs.
    """
    heatmap_color, overlay = _prepare_overlay_arrays(heatmap, original_img, alpha)

    _, overlay_buffer = cv2.imencode('.png', overlay)
    overlay_base64 = base64.b64encode(overlay_buffer).decode('utf-8')

    _, heatmap_buffer = cv2.imencode('.png', heatmap_color)
    heatmap_base64 = base64.b64encode(heatmap_buffer).decode('utf-8')

    return f"data:image/png;base64,{heatmap_base64}", f"data:image/png;base64,{overlay_base64}"


def save_gradcam_images(
    heatmap: np.ndarray,
    original_img: Image.Image,
    output_dir: str,
    prefix: str,
    alpha: float = 0.6
) -> Tuple[str, str]:
    """
    Saves high-fidelity heatmap and overlay files to disk, returning their relative filenames.
    """
    os.makedirs(output_dir, exist_ok=True)

    heatmap_color, overlay = _prepare_overlay_arrays(heatmap, original_img, alpha)

    timestamp = int(time.time() * 1000)
    heatmap_filename = f"{prefix}_{timestamp}_heatmap.png"
    overlay_filename = f"{prefix}_{timestamp}_overlay.png"

    heatmap_path = os.path.join(output_dir, heatmap_filename)
    overlay_path = os.path.join(output_dir, overlay_filename)

    cv2.imwrite(heatmap_path, heatmap_color)
    cv2.imwrite(overlay_path, overlay)

    return heatmap_filename, overlay_filename
