"""Mini-batch training with validation-based selection and early stopping."""

from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import Callable
from time import perf_counter

import numpy as np

from .checkpoint import save_checkpoint
from .losses import mean_squared_error
from .mlp import MLPRegressor


@dataclass(frozen=True)
class EpochMetrics:
    epoch: int
    train_loss: float
    validation_loss: float
    duration_seconds: float = field(default=0.0, compare=False)
    gradient_norm: float = 0.0
    batch_count: int = 0


@dataclass(frozen=True)
class TrainingResult:
    history: tuple[EpochMetrics, ...]
    best_epoch: int
    best_validation_loss: float
    stopped_early: bool
    cancelled: bool = False


class MLPTrainer:
    """Train with Adam, L2 regularization, clipped gradients and early stopping."""

    def __init__(
        self,
        learning_rate: float = 1e-3,
        batch_size: int = 32,
        epochs: int = 200,
        patience: int = 20,
        min_delta: float = 0.0,
        weight_decay: float = 1e-4,
        gradient_clip_norm: float = 1.0,
        seed: int = 42,
        checkpoint_path: str | Path | None = None,
    ) -> None:
        if not np.isfinite(learning_rate) or learning_rate <= 0:
            raise ValueError("learning_rate must be finite and positive.")
        if batch_size <= 0 or epochs <= 0 or patience <= 0:
            raise ValueError("batch_size, epochs, and patience must be positive.")
        if not np.isfinite(min_delta) or min_delta < 0:
            raise ValueError("min_delta must be finite and non-negative.")
        if not np.isfinite(weight_decay) or weight_decay < 0:
            raise ValueError("weight_decay must be finite and non-negative.")
        if not np.isfinite(gradient_clip_norm) or gradient_clip_norm <= 0:
            raise ValueError("gradient_clip_norm must be finite and positive.")
        self.learning_rate = float(learning_rate)
        self.batch_size = int(batch_size)
        self.epochs = int(epochs)
        self.patience = int(patience)
        self.min_delta = float(min_delta)
        self.weight_decay = float(weight_decay)
        self.gradient_clip_norm = float(gradient_clip_norm)
        self.seed = int(seed)
        self.checkpoint_path = Path(checkpoint_path) if checkpoint_path is not None else None

    def fit(
        self,
        model: MLPRegressor,
        x_train: np.ndarray,
        y_train: np.ndarray,
        x_validation: np.ndarray,
        y_validation: np.ndarray,
        should_cancel: Callable[[], bool] | None = None,
        on_epoch: Callable[[EpochMetrics], None] | None = None,
    ) -> TrainingResult:
        train_x = model._features(x_train)
        train_y = model._targets(y_train, train_x.shape[0])
        validation_x = model._features(x_validation)
        validation_y = model._targets(y_validation, validation_x.shape[0])
        rng = np.random.default_rng(self.seed)
        best_state = None
        best_loss = float("inf")
        best_epoch = 0
        stale_epochs = 0
        history = []
        stopped_early = False
        cancelled = False
        first_moments = {name: np.zeros_like(value) for name, value in model.parameters.items()}
        second_moments = {name: np.zeros_like(value) for name, value in model.parameters.items()}
        optimizer_step = 0

        for epoch in range(1, self.epochs + 1):
            epoch_started = perf_counter()
            indices = rng.permutation(train_x.shape[0])
            weighted_loss = 0.0
            gradient_norm_sum = 0.0
            batch_count = 0
            for start in range(0, len(indices), self.batch_size):
                batch_indices = indices[start : start + self.batch_size]
                batch_loss, gradients = model.loss_and_gradients(train_x[batch_indices], train_y[batch_indices])
                for name, gradient in gradients.items():
                    if name.startswith("W") and self.weight_decay:
                        gradient += self.weight_decay * model.parameters[name]
                gradient_norm = float(np.sqrt(sum(np.sum(np.square(gradient)) for gradient in gradients.values())))
                gradient_norm_sum += gradient_norm
                clipping_scale = min(1.0, self.gradient_clip_norm / max(gradient_norm, 1e-12))
                optimizer_step += 1
                for name, gradient in gradients.items():
                    clipped = gradient * clipping_scale
                    first_moments[name] = 0.9 * first_moments[name] + 0.1 * clipped
                    second_moments[name] = 0.999 * second_moments[name] + 0.001 * np.square(clipped)
                    corrected_first = first_moments[name] / (1 - 0.9 ** optimizer_step)
                    corrected_second = second_moments[name] / (1 - 0.999 ** optimizer_step)
                    model.parameters[name] -= self.learning_rate * corrected_first / (np.sqrt(corrected_second) + 1e-8)
                batch_count += 1
                weighted_loss += batch_loss * len(batch_indices)

            train_loss = weighted_loss / train_x.shape[0]
            validation_loss = mean_squared_error(model.predict(validation_x), validation_y)
            metrics = EpochMetrics(
                epoch=epoch,
                train_loss=train_loss,
                validation_loss=validation_loss,
                duration_seconds=perf_counter() - epoch_started,
                gradient_norm=gradient_norm_sum / max(batch_count, 1),
                batch_count=batch_count,
            )
            history.append(metrics)
            if on_epoch is not None:
                on_epoch(metrics)
            if validation_loss < best_loss - self.min_delta:
                best_loss = validation_loss
                best_epoch = epoch
                best_state = model.state_dict()
                stale_epochs = 0
                if self.checkpoint_path is not None:
                    save_checkpoint(model, self.checkpoint_path)
            else:
                stale_epochs += 1
                if stale_epochs >= self.patience:
                    stopped_early = epoch < self.epochs
                    break
            if should_cancel is not None and should_cancel():
                cancelled = True
                break

        # A finite validation score must be observed before a best model exists.
        if best_state is None:
            raise ValueError("Training did not produce a finite validation loss.")
        model.load_state_dict(best_state)
        return TrainingResult(tuple(history), best_epoch, best_loss, stopped_early, cancelled)
