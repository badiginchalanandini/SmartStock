# model_integration package
# Import registry here so models are loaded once when the package is first imported
from .model_loader import registry, FEATURE_COLS  # noqa: F401
