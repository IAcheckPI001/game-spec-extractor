"""Điểm vào cho uvicorn: `uvicorn specsnap.main:app`."""

from specsnap.api.app import create_app

app = create_app()
