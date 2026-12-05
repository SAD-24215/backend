"""Автоматическое подключение маршрутов приложения."""

import importlib
import pkgutil
from fastapi import FastAPI


def auto_register_routers(app: FastAPI):
    """Подключает роутеры из модулей route пакетов в app.features.

    Args:
        app: Приложение FastAPI, к которому добавляются маршруты.
    """
    for _, feature_name, is_pkg in pkgutil.iter_modules(__path__):
        if is_pkg:
            try:
                module = importlib.import_module(f"{__name__}.{feature_name}.route")
            except ModuleNotFoundError:
                continue

            if hasattr(module, "router"):
                app.include_router(module.router)
