"""Eski modellerin testleri: python -m pytest eski  (ortak modüller bir üst klasörde)."""
import sys
from pathlib import Path

K = Path(__file__).resolve().parent
sys.path[:0] = [str(K), str(K.parent)]
