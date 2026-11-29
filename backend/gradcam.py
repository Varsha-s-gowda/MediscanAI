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

            # Channel weights: spatially averaged gradient for each channel.
            weights = gradients.mean(dim=(1, 2), keepdim=True)  # [C, 1, 1]

            # Weighted combination of the corresponding feature maps.
            cam = (weights * activations).sum(dim=0)            # [H, W]
            cam = torch.relu(cam)

            cam_np = cam.detach().cpu().numpy().astype(np.float32)
            cam_np = np.nan_to_num(cam_np, nan=0.0, posinf=0.0, neginf=0.0)

            max_val = float(cam_np.max())
            if max_val <= 1e-8:
                return blank_heatmap

            # Standard Grad-CAM normalisation: scale the rectified map by its
            # maximum. No power curve or artificial background cutoff is applied,
            # because those operations change where the map says the model looked.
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


def overlay_heatmap(
    heatmap: np.ndarray,
    original_img: Image.Image,
    alpha: float = 0.55
) -> Tuple[str, str]:
    """
    Overlays a smooth, clinically localized heatmap onto the original image using 
    adaptive intensity-weighted alpha blending so non-pathological areas remain sharp.
    
    Returns:
        Tuple of (heatmap_base64, overlay_base64) data URLs.
    """
    orig_np = np.array(original_img)
    if len(orig_np.shape) == 2:
        orig_np = cv2.cvtColor(orig_np, cv2.COLOR_GRAY2BGR)
    elif orig_np.shape[2] == 4:
        orig_np = cv2.cvtColor(orig_np, cv2.COLOR_RGBA2BGR)
    else:
        orig_np = cv2.cvtColor(orig_np, cv2.COLOR_RGB2BGR)

    h_target, w_target = orig_np.shape[0], orig_np.shape[1]

    # Resize heatmap with bicubic interpolation for smooth medical gradients
    heatmap_resized = cv2.resize(heatmap, (w_target, h_target), interpolation=cv2.INTER_CUBIC)
    heatmap_resized = np.clip(heatmap_resized, 0.0, 1.0)

    # Optional gentle spatial Gaussian smoothing to eliminate blocky pixel edges
    if heatmap_resized.max() > 0:
        kernel_size = max(5, int(min(h_target, w_target) * 0.03))
        if kernel_size % 2 == 0:
            kernel_size += 1
        heatmap_resized = cv2.GaussianBlur(heatmap_resized, (kernel_size, kernel_size), 0)
        heatmap_resized = np.clip(heatmap_resized, 0.0, 1.0)

    # Convert to 8-bit color map
    heatmap_uint8 = np.uint8(255 * heatmap_resized)
    heatmap_color = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_JET)

    # Adaptive intensity-weighted overlay:
    # Where heatmap activation is near 0, alpha is 0 (original image has 100% clarity).
    # Where heatmap reaches peak hotspot, alpha smoothly rises to ~0.60.
    alpha_mask = np.clip(heatmap_resized[:, :, np.newaxis] * alpha * 1.3, 0.0, 0.65)
    overlay = (heatmap_color.astype(np.float32) * alpha_mask + orig_np.astype(np.float32) * (1.0 - alpha_mask))
    overlay = np.clip(overlay, 0, 255).astype(np.uint8)

    # Encode to Base64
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
    alpha: float = 0.55
) -> Tuple[str, str]:
    """
    Saves high-fidelity heatmap and overlay files to disk, returning their relative filenames.
    """
    os.makedirs(output_dir, exist_ok=True)

    orig_np = np.array(original_img)
    if len(orig_np.shape) == 2:
        orig_np = cv2.cvtColor(orig_np, cv2.COLOR_GRAY2BGR)
    elif orig_np.shape[2] == 4:
        orig_np = cv2.cvtColor(orig_np, cv2.COLOR_RGBA2BGR)
    else:
        orig_np = cv2.cvtColor(orig_np, cv2.COLOR_RGB2BGR)

    h_target, w_target = orig_np.shape[0], orig_np.shape[1]

    # Resize and smooth
    heatmap_resized = cv2.resize(heatmap, (w_target, h_target), interpolation=cv2.INTER_CUBIC)
    heatmap_resized = np.clip(heatmap_resized, 0.0, 1.0)

    if heatmap_resized.max() > 0:
        kernel_size = max(5, int(min(h_target, w_target) * 0.03))
        if kernel_size % 2 == 0:
            kernel_size += 1
        heatmap_resized = cv2.GaussianBlur(heatmap_resized, (kernel_size, kernel_size), 0)
        heatmap_resized = np.clip(heatmap_resized, 0.0, 1.0)

    heatmap_uint8 = np.uint8(255 * heatmap_resized)
    heatmap_color = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_JET)

    alpha_mask = np.clip(heatmap_resized[:, :, np.newaxis] * alpha * 1.3, 0.0, 0.65)
    overlay = (heatmap_color.astype(np.float32) * alpha_mask + orig_np.astype(np.float32) * (1.0 - alpha_mask))
    overlay = np.clip(overlay, 0, 255).astype(np.uint8)

    timestamp = int(time.time() * 1000)
    heatmap_filename = f"{prefix}_{timestamp}_heatmap.png"
    overlay_filename = f"{prefix}_{timestamp}_overlay.png"

    heatmap_path = os.path.join(output_dir, heatmap_filename)
    overlay_path = os.path.join(output_dir, overlay_filename)

    cv2.imwrite(heatmap_path, heatmap_color)
    cv2.imwrite(overlay_path, overlay)

    return heatmap_filename, overlay_filename
