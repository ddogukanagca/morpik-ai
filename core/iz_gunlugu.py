"""İz (trace) günlüğü: her model çağrısının süresini ve token harcamasını dosyaya yazar.

Dosya biçimi JSON Lines: her satır bir kayıt. Yeni alan eklemek eski satırları bozmaz.
Mesaj METNİ yazılmaz (gizlilik); yalnızca ölçümler yazılır. Ekranı bilmez.
"""
import json
import threading
import time
from pathlib import Path

_kilit = threading.Lock()   # cevap iş parçacığı yazarken ekran tarafı yarım satır okumasın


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
    satir = json.dumps(kayit, ensure_ascii=False) + "\n"
    try:
        with _kilit:
            dosya.parent.mkdir(parents=True, exist_ok=True)
            with dosya.open("a+b") as f:
                # Önceki yazma yarıda kaldıysa (elektrik kesintisi) yeni kayıt o satıra yapışmasın.
                if f.tell():
                    f.seek(-1, 2)
                    if f.read(1) != b"\n":
                        satir = "\n" + satir
                f.write(satir.encode("utf-8"))
    except OSError:
        pass   # günlük yazılamadı diye cevap kaybolmasın
    return kayit


def _gecerli(kayit):
    """Elle düzenlenmiş ya da bozulmuş ama yine de JSON olan satırları eler."""
    if not isinstance(kayit, dict):
        return False
    try:
        time.strptime(kayit["zaman"], "%Y-%m-%d %H:%M:%S")
    except (KeyError, TypeError, ValueError):
        return False
    return all(isinstance(kayit.get(a) or 0, int) for a in ("giris_token", "cikis_token"))


def oku(dosya):
    """Sağlam kayıtları liste olarak döner; bozuk satırları atlar. Dosya yoksa boş liste."""
    try:
        with _kilit:
            metin = Path(dosya).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    kayitlar = []
    for satir in metin.splitlines():
        try:
            kayit = json.loads(satir)
        except ValueError:
            continue
        if _gecerli(kayit):
            kayitlar.append(kayit)
    return kayitlar
