"""Eski testler eski modeli sınar; test_kutudan.py kendi modelini seçer (KUTUDAN_KUTUYA.md M1)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def model(request, monkeypatch):
    import cuzdan
    import panel
    import sade
    eski = (sade.KURGU, sade.KURGULAR, sade.YER, cuzdan.KURAL, dict(panel.GIRIS), sade.K_OLCEK, cuzdan.YER)
    monkeypatch.setenv("MODEL", "kutudan" if "kutudan" in request.node.path.name else "kutu_13")
    sade.model_kur()
    yield
    sade.KURGU, sade.KURGULAR, sade.YER, cuzdan.KURAL = eski[:4]
    sade.K_OLCEK, cuzdan.YER = eski[5:]
    panel.GIRIS.clear()
    panel.GIRIS.update(eski[4])
