"""Symbol detections from Copista ONNX weights.

Python port of the two-graph detector described in MusicOCR's
``src/pipeline/copisteria/detect.js`` (Apache-2.0, Copyright 2026 KobiMusic).
The weights are the Apache-2.0 ONNX exports by pauldubois98; their provenance,
licence and NOTICE are recorded in ``DEPENDENCIES.md`` and shipped in
``models/``.

This module returns *detections*, not musical meaning. It is an alternative
input to the interpretation layer, not a replacement for it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from PIL import Image

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
TARGET_SP = 10.6
CONF = 0.05
NMS_IOU = 0.7
STRIDE = 4
K_INFER = 4000


@dataclass
class Detection:
    cls: str
    conf: float
    xyxy: List[float]
    attrs: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "cls": self.cls,
            "conf": round(float(self.conf), 3),
            "xyxy": [round(float(v), 1) for v in self.xyxy],
            "attrs": self.attrs,
        }


class Detector:
    def __init__(self, model_dir: Optional[Path] = None, providers=None):
        import onnxruntime as ort

        model_dir = Path(model_dir) if model_dir else MODEL_DIR
        self.meta = json.loads((model_dir / "copista-meta.json").read_text())
        options = ort.SessionOptions()
        self.trunk = ort.InferenceSession(
            str(model_dir / "copista-2m-trunk.onnx"), options, providers=providers or ["CPUExecutionProvider"]
        )
        self.verifier = ort.InferenceSession(
            str(model_dir / "copista-2m-verifier.onnx"), options, providers=providers or ["CPUExecutionProvider"]
        )
        self.classes = self.meta["classes"]
        self.attrs = self.meta["attrs"]

    def prepare(self, gray: np.ndarray, imgsz: int):
        """Scale the page so the staff space is ~10.6 px, pad to a multiple of 32."""
        long_side = max(gray.shape[1], gray.shape[0])
        scale = imgsz / long_side
        w2 = max(32, int(np.floor(gray.shape[1] * scale + 0.5)))
        h2 = max(32, int(np.floor(gray.shape[0] * scale + 0.5)))
        pil = Image.fromarray(gray).resize((w2, h2), Image.Resampling.LANCZOS)
        height = int(np.ceil(h2 / 32) * 32)
        width = int(np.ceil(w2 / 32) * 32)
        data = np.ones((height, width), dtype=np.float32)
        data[:h2, :w2] = np.asarray(pil, dtype=np.float32) / 255.0
        return data, [1, 1, height, width], scale

    def _peaks(self, obj: np.ndarray, threshold: float) -> List[tuple]:
        heatmap = 1.0 / (1.0 + np.exp(-obj[0, 0]))
        padded = np.pad(heatmap, 1, mode="constant", constant_values=-1.0)
        neighbourhood = np.stack(
            [padded[dy : dy + heatmap.shape[0], dx : dx + heatmap.shape[1]]
             for dy in range(3) for dx in range(3)]
        )
        is_peak = (heatmap >= neighbourhood).all(axis=0) & (heatmap > threshold)
        ys, xs = np.nonzero(is_peak)
        scores = heatmap[ys, xs]
        order = np.lexsort((ys, -scores))[:K_INFER]
        return [(int(ys[i]), int(xs[i]), float(scores[i])) for i in order]

    @staticmethod
    def _softmax(values: np.ndarray) -> np.ndarray:
        shifted = values - values.max()
        exps = np.exp(shifted)
        return exps / exps.sum()

    @staticmethod
    def _nms(boxes: np.ndarray, scores: np.ndarray, classes: np.ndarray) -> List[int]:
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        keep: List[int] = []
        removed = set()
        x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
        areas = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)
        for position, i in enumerate(order):
            if i in removed:
                continue
            keep.append(i)
            for j in order[position + 1 :]:
                if j in removed or classes[j] != classes[i]:
                    continue
                iw = max(0.0, min(x2[i], x2[j]) - max(x1[i], x1[j]))
                ih = max(0.0, min(y2[i], y2[j]) - max(y1[i], y1[j]))
                inter = iw * ih
                union = areas[i] + areas[j] - inter
                if union > 0 and inter / union > NMS_IOU:
                    removed.add(j)
        return keep

    def run(self, gray: np.ndarray, imgsz: int = 2048, conf: float = CONF) -> List[Detection]:
        data, dims, scale = self.prepare(gray, imgsz)
        f, obj, reg = self.trunk.run(None, {"image": data[None, None, :, :]})
        peaks = self._peaks(obj, conf * 0.5)
        if not peaks:
            return []
        cy = np.array([[p[0] for p in peaks]], dtype=np.int64)
        cx = np.array([[p[1] for p in peaks]], dtype=np.int64)
        cls, refine, attr, r = self.verifier.run(
            None, {"f": f, "reg": reg, "cy": cy, "cx": cx}
        )
        boxes, scores, classes, rows = [], [], [], []
        n_cls = len(self.classes)
        for i, (_, _, peak_score) in enumerate(peaks):
            # Channels 0..n-1 follow ``classes``; the last one is not a class.
            probs = self._softmax(cls[0, i, : n_cls + 1])
            best = int(np.argmax(probs[:n_cls]))
            score = peak_score * float(probs[best])
            if score <= conf:
                continue
            r0 = float(r[0, i, 0]) + float(refine[0, i, 2])
            r1 = float(r[0, i, 1]) + float(refine[0, i, 3])
            r2 = float(r[0, i, 2]) + float(refine[0, i, 0])
            r3 = float(r[0, i, 3]) + float(refine[0, i, 1])
            bw, bh = np.exp(r0) * STRIDE, np.exp(r1) * STRIDE
            x, y = (float(cx[0, i]) + r2) * STRIDE, (float(cy[0, i]) + r3) * STRIDE
            boxes.append([x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2])
            scores.append(score)
            classes.append(best)
            rows.append(i)

        if not boxes:
            return []
        kept = self._nms(np.asarray(boxes), np.asarray(scores), np.asarray(classes))
        results = []
        for index in kept:
            record = Detection(
                cls=self.classes[classes[index]],
                conf=scores[index],
                xyxy=[value / scale for value in boxes[index]],
            )
            prefix = record.cls.split("_")[0]
            if prefix in self.meta["attrClassPrefixes"]:
                for attribute in self.attrs:
                    probs = self._softmax(attr[0, rows[index], attribute["offset"] : attribute["offset"] + attribute["size"]])
                    record.attrs[attribute["name"]] = attribute["vocab"][int(np.argmax(probs))]
            results.append(record)
        return results

    def detect_page(self, gray: np.ndarray, staff_space: Optional[float] = None) -> List[Detection]:
        first = self.run(gray, imgsz=2048)
        if staff_space is None:
            heights = sorted(d.xyxy[3] - d.xyxy[1] for d in first if d.cls == "measure" and d.conf >= 0.5)
            staff_space = heights[len(heights) // 2] / 4.0 if heights else 0.0
        if staff_space <= 0:
            return first
        long_side = max(gray.shape[1], gray.shape[0])
        imgsz = int(np.floor(long_side * TARGET_SP / staff_space / 32 + 0.5) * 32)
        imgsz = int(np.clip(imgsz, 640, 4096))
        if imgsz == 2048:
            return first
        return self.run(gray, imgsz=imgsz)
