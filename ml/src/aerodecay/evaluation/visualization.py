"""Small dependency-free SVG plots for training and test diagnostics."""

from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np


def _svg_scatter(x: np.ndarray, y: np.ndarray, title: str, x_label: str, y_label: str) -> list[str]:
    width, height = 640, 400
    left, right, top, bottom = 70, 20, 55, 55
    x_min, x_max = float(x.min()), float(x.max())
    y_min, y_max = float(y.min()), float(y.max())
    x_pad = max((x_max - x_min) * 0.05, 1e-9)
    y_pad = max((y_max - y_min) * 0.05, 1e-9)
    x_min, x_max = x_min - x_pad, x_max + x_pad
    y_min, y_max = y_min - y_pad, y_max + y_pad
    sx = lambda value: left + (value - x_min) * (width - left - right) / (x_max - x_min)
    sy = lambda value: height - bottom - (value - y_min) * (height - top - bottom) / (y_max - y_min)
    lines = [f'<text x="{width / 2}" y="27" text-anchor="middle" class="title">{escape(title)}</text>',
             f'<path d="M {left} {top} V {height-bottom} H {width-right}" class="axis"/>',
             f'<text x="{width/2}" y="{height-12}" text-anchor="middle">{escape(x_label)}</text>',
             f'<text transform="translate(18 {height/2}) rotate(-90)" text-anchor="middle">{escape(y_label)}</text>']
    for xv, yv in zip(x, y, strict=True):
        lines.append(f'<circle cx="{sx(float(xv)):.2f}" cy="{sy(float(yv)):.2f}" r="3"/>')
    return lines


def write_evaluation_svg(actual: np.ndarray, predicted: np.ndarray, path: str | Path) -> None:
    """Write actual-vs-predicted and residual scatter plots as one SVG."""
    actual = np.asarray(actual, dtype=np.float64).reshape(-1)
    predicted = np.asarray(predicted, dtype=np.float64).reshape(-1)
    if actual.size == 0 or actual.shape != predicted.shape or not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError("Actual and predicted values must be finite, non-empty, matching vectors.")
    residuals = predicted - actual
    # Two translated panels retain native SVG editability without plotting dependencies.
    first = _svg_scatter(actual, predicted, "Actual vs predicted", "Actual (km)", "Predicted (km)")
    second = _svg_scatter(actual, residuals, "Residuals by actual value", "Actual (km)", "Residual (km)")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="400" viewBox="0 0 1280 400">',
           '<style>text{font:14px sans-serif;fill:#263238}.title{font-size:18px;font-weight:bold}.axis{fill:none;stroke:#607d8b;stroke-width:1}circle{fill:#1565c0;fill-opacity:.65}</style>',
           f'<g>{"".join(first)}</g>', f'<g transform="translate(640 0)">{"".join(second)}</g>', '</svg>']
    Path(path).write_text("\n".join(svg), encoding="utf-8")


def write_training_svg(history: tuple, path: str | Path) -> None:
    """Plot epoch training and validation losses from ``TrainingResult.history``."""
    if not history:
        raise ValueError("Training history must not be empty.")
    epochs = np.asarray([item.epoch for item in history], dtype=np.float64)
    train = np.asarray([item.train_loss for item in history], dtype=np.float64)
    validation = np.asarray([item.validation_loss for item in history], dtype=np.float64)
    if not np.isfinite(train).all() or not np.isfinite(validation).all():
        raise ValueError("Training history losses must be finite.")
    low, high = float(min(train.min(), validation.min())), float(max(train.max(), validation.max()))
    if high == low:
        high = low + 1.0
    def points(values: np.ndarray) -> str:
        return " ".join(f"{50 + (epoch-1)*580/max(len(epochs)-1,1):.1f},{350-(value-low)*290/(high-low):.1f}" for epoch, value in zip(epochs, values, strict=True))
    content = f'''<svg xmlns="http://www.w3.org/2000/svg" width="680" height="410" viewBox="0 0 680 410">
<style>text{{font:14px sans-serif;fill:#263238}}.title{{font-size:18px;font-weight:bold}}.axis{{fill:none;stroke:#607d8b}}.train{{fill:none;stroke:#1565c0;stroke-width:2}}.val{{fill:none;stroke:#ef6c00;stroke-width:2}}</style>
<text x="340" y="28" text-anchor="middle" class="title">Training and validation loss</text><path d="M50 50V350H640" class="axis"/>
<polyline points="{points(train)}" class="train"/><polyline points="{points(validation)}" class="val"/>
<text x="335" y="395" text-anchor="middle">Epoch</text><text transform="translate(18 200) rotate(-90)" text-anchor="middle">MSE loss (km²)</text>
<line x1="440" y1="55" x2="465" y2="55" class="train"/><text x="470" y="60">Train</text><line x1="535" y1="55" x2="560" y2="55" class="val"/><text x="565" y="60">Validation</text></svg>'''
    Path(path).write_text(content, encoding="utf-8")
