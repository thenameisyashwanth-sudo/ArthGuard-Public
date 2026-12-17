import numpy as np
from numpy.typing import NDArray


def normalize_rows(vectors: NDArray[np.float64]) -> NDArray[np.float64]:
    """Normalize finite nonzero rows without overflowing on large values."""
    if not np.isfinite(vectors).all():
        raise ValueError("Vectors must be finite.")
    if vectors.shape[0] == 0:
        return vectors.copy()
    if vectors.shape[1] == 0:
        raise ValueError("Vectors must be nonzero.")
    scale = np.max(np.abs(vectors), axis=1, keepdims=True)
    if np.any(scale == 0):
        raise ValueError("Vectors must be nonzero.")
    scaled = vectors / scale
    return scaled / np.linalg.norm(scaled, axis=1, keepdims=True)
