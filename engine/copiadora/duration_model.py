"""Learned duration for filled noteheads (quarter, eighth, sixteenth).

Beams and flags are hard to read from ink with fixed rules. This small network
looks at a window around each notehead, normalised by staff spacing so it works
at any scan resolution. It is trained on labels that the vector reader gives
for digital MuseScore pages, rendered at several resolutions and degraded.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np

CLASSES = {0: 1.0, 1: 0.5, 2: 0.25, 3: 2.0, 4: 4.0}
CLASS_OF = {value: key for key, value in CLASSES.items()}
WIDTH, HEIGHT = 24, 40
MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "duration_mlp.npz"

_model: Optional[dict] = None


def window(gray: np.ndarray, cx: float, cy: float, space: float) -> np.ndarray:
    """Ink image (1 = dark) of a window around a notehead, in staff-space units."""
    import cv2

    left, right = cx - 2.0 * space, cx + 2.0 * space
    top, bottom = cy - 5.0 * space, cy + 5.0 * space
    pad = int(max(1, 6 * space))
    padded = np.pad(gray, pad, constant_values=255)
    x0, x1 = int(left) + pad, int(right) + pad
    y0, y1 = int(top) + pad, int(bottom) + pad
    crop = padded[max(0, y0) : max(0, y1), max(0, x0) : max(0, x1)]
    if crop.size == 0:
        return np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    resized = cv2.resize(crop, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
    return (255.0 - resized.astype(np.float32)) / 255.0


def features(gray: np.ndarray, cx: float, cy: float, space: float) -> np.ndarray:
    return window(gray, cx, cy, space).reshape(-1)


def _init(rng: np.random.Generator, sizes: Sequence[int]) -> dict:
    params = {}
    for i, (fan_in, fan_out) in enumerate(zip(sizes[:-1], sizes[1:])):
        params["W%d" % i] = rng.normal(0, np.sqrt(2.0 / fan_in), (fan_in, fan_out)).astype(np.float32)
        params["b%d" % i] = np.zeros(fan_out, dtype=np.float32)
    return params


def _forward(params: dict, x: np.ndarray):
    h1 = np.maximum(0, x @ params["W0"] + params["b0"])
    logits = h1 @ params["W1"] + params["b1"]
    return h1, logits


def train(X: np.ndarray, y: np.ndarray, hidden: int = 64, epochs: int = 40, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    params = _init(rng, [X.shape[1], hidden, len(CLASSES)])
    moments = {k: [np.zeros_like(v), np.zeros_like(v)] for k, v in params.items()}
    lr, beta1, beta2, eps = 1e-3, 0.9, 0.999, 1e-8
    step = 0
    n = len(X)
    for _ in range(epochs):
        order = rng.permutation(n)
        for start in range(0, n, 128):
            idx = order[start : start + 128]
            xb, yb = X[idx], y[idx]
            h1, logits = _forward(params, xb)
            probs = np.exp(logits - logits.max(axis=1, keepdims=True))
            probs /= probs.sum(axis=1, keepdims=True)
            grad_logits = probs
            grad_logits[np.arange(len(yb)), yb] -= 1
            grad_logits /= len(yb)
            grads = {"W1": h1.T @ grad_logits, "b1": grad_logits.sum(0)}
            grad_h1 = grad_logits @ params["W1"].T
            grad_h1[h1 <= 0] = 0
            grads["W0"] = xb.T @ grad_h1
            grads["b0"] = grad_h1.sum(0)
            step += 1
            for key in params:
                m, v = moments[key]
                m[:] = beta1 * m + (1 - beta1) * grads[key]
                v[:] = beta2 * v + (1 - beta2) * grads[key] ** 2
                m_hat = m / (1 - beta1**step)
                v_hat = v / (1 - beta2**step)
                params[key] -= lr * m_hat / (np.sqrt(v_hat) + eps)
    return params


CONFIDENCE = 0.9


def predict(params: dict, X: np.ndarray) -> np.ndarray:
    _, logits = _forward(params, X)
    return logits.argmax(axis=1)


def predict_confident(params: dict, X: np.ndarray):
    """Class per row, or -1 where the network is not at least CONFIDENCE sure."""
    _, logits = _forward(params, X)
    shifted = np.exp(logits - logits.max(axis=1, keepdims=True))
    probs = shifted / shifted.sum(axis=1, keepdims=True)
    labels = probs.argmax(axis=1)
    return np.where(probs.max(axis=1) >= CONFIDENCE, labels, -1)


def save(params: dict, path: Path = MODEL_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, **params)


def load(path: Path = MODEL_PATH) -> Optional[dict]:
    global _model
    if _model is None and path.exists():
        with np.load(path) as data:
            _model = {key: data[key] for key in data.files}
    return _model


def duration_for(gray: np.ndarray, cx: float, cy: float, space: float) -> Optional[float]:
    """Predicted quarters for a filled notehead, or None when no model is installed."""
    model = load()
    if model is None:
        return None
    x = features(gray, cx, cy, space)[None, :]
    label = int(predict_confident(model, x)[0])
    return None if label < 0 else CLASSES[label]


TYPE_OF = {1.0: "quarter", 0.5: "eighth", 0.25: "16th", 2.0: "half", 4.0: "whole"}
