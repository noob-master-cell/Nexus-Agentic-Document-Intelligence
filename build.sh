#!/bin/bash
source venv/bin/activate
pip install sqlmodel==0.0.22
killall uvicorn || true
uvicorn backend.main:app --reload &
