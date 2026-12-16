"""İz (trace) günlüğü: her model çağrısının süresini ve token harcamasını dosyaya yazar.

Dosya biçimi JSON Lines: her satır bir kayıt. Yeni alan eklemek eski satırları bozmaz.
Mesaj METNİ yazılmaz (gizlilik); yalnızca ölçümler yazılır. Ekranı bilmez.
"""
import json
import time
from pathlib import Path


def kaydet(dosya, saglayici, model, sure_sn, giris_token, cikis_token, hata=None, **ek):
    kayit = {
        "zaman": time.strftime("%Y-%m-%d %H:%M:%S"),
        "saglayici": saglayici,
        "model": model,
        "sure_sn": round(sure_sn, 3),
        "giris_token": giris_token,
        "cikis_token": cikis_token,
        "hata": hata,
        **ek,
    }
    dosya = Path(dosya)
    dosya.parent.mkdir(parents=True, exist_ok=True)
    with dosya.open("a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    return kayit


def oku(dosya):
    """Tüm kayıtları liste olarak döner. Dosya yoksa boş liste."""
    dosya = Path(dosya)
    if not dosya.exists():
        return []
    return [json.loads(s) for s in dosya.read_text(encoding="utf-8").splitlines() if s.strip()]
