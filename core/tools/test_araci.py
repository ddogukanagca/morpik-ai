"""test_calistir aracı: klasörün unittest testlerini ayrı bir süreçte, süre sınırıyla çalıştırır.

Serbest komut yoktur: çalışan tek şey `python -m unittest discover`. Ekranı bilmez.
"""
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import ayarlar

_PENCERESIZ = getattr(subprocess, "CREATE_NO_WINDOW", 0)
GIZLI_ORTAM = ("KEY", "TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL", "SIFRE", "PAROLA")


@dataclass
class TestSonucu:
    durum: str       # "gecti", "kaldi", "yok", "zaman", "durduruldu"
    cikti: str = ""


def _python():
    """Morpik penceresiz (pythonw) açılır; testler için yazı basabilen python.exe gerekir."""
    yol = Path(sys.executable)
    if yol.name.lower() == "pythonw.exe" and yol.with_name("python.exe").exists():
        return str(yol.with_name("python.exe"))
    return str(yol)


def _oldur(surec):
    """Testin başlattığı alt süreçlerle birlikte kapatır."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(surec.pid)], capture_output=True,
                       creationflags=_PENCERESIZ)
    surec.kill()
    surec.wait()


def calistir(klasor, sure_sn=None, dur=None):
    """dur: True döndürürse testler yarıda kesilir (kullanıcı durdurdu)."""
    sure_sn = sure_sn or ayarlar.AJAN_TEST_SURE_SN
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        # Şifre/anahtar/token taşıyan ortam değişkenleri, çalışan koda verilmez.
        ortam = {ad: d for ad, d in os.environ.items()
                 if not any(k in ad.upper() for k in GIZLI_ORTAM)}
        ortam.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
                     # Klasördeki eski .pyc dosyaları okunmasın; yenisi de klasöre yazılmasın.
                     PYTHONPYCACHEPREFIX=os.path.join(gecici, "pyc"))
        ortam.pop("PYTHONPATH", None)
        # Çıktı boru yerine dosyaya: testten arta kalan bir süreç boruyu açık tutup bizi kilitleyemez.
        with open(os.path.join(gecici, "cikti.txt"), "w+b") as dosya:
            surec = subprocess.Popen([_python(), "-m", "unittest", "discover"], cwd=klasor, env=ortam,
                                     stdin=subprocess.DEVNULL, stdout=dosya, stderr=subprocess.STDOUT,
                                     creationflags=_PENCERESIZ)
            son, kesildi = time.monotonic() + sure_sn, None
            while surec.poll() is None:
                if dur and dur():
                    kesildi = "durduruldu"
                elif time.monotonic() > son:
                    kesildi = "zaman"
                if kesildi:
                    _oldur(surec)
                    break
                time.sleep(0.1)
            dosya.seek(0, os.SEEK_END)
            dosya.seek(max(0, dosya.tell() - ayarlar.AJAN_CIKTI_KARAKTER * 4))
            cikti = dosya.read().decode("utf-8", errors="replace")
    # Uzun klasör yolu modele boşuna gitmesin.
    cikti = cikti.replace("\r\n", "\n").replace(str(klasor) + os.sep, "")[-ayarlar.AJAN_CIKTI_KARAKTER:].strip()
    if kesildi:
        return TestSonucu(kesildi, cikti)
    kod = surec.returncode
    if kod == 5 or (kod == 0 and "Ran 0 tests" in cikti):
        return TestSonucu("yok", cikti)
    # "Geçti" için çıkış kodu yetmez: unittest her başarıda sonda "OK" yazar. Kod testin ortasında
    # sessizce çıkıp (ör. os._exit(0)) hiç test çalıştırmadan 0 döndürürse buna güvenilmez.
    basarili = kod == 0 and re.search(r"^OK\b", cikti, re.MULTILINE) is not None
    return TestSonucu("gecti" if basarili else "kaldi", cikti)


def modele_anlat(sonuc):
    """Sonucu modelin okuyacağı yazıya çevirir."""
    baslik = {"gecti": "BAŞARILI: bütün testler geçti.",
              "kaldi": "BAŞARISIZ: testler kaldı.",
              "yok": "Klasörde test bulunamadı (test*.py dosyaları).",
              "zaman": f"Testler {ayarlar.AJAN_TEST_SURE_SN} saniyede bitmedi (sonsuz döngü olabilir).",
              "durduruldu": "Test durduruldu."}[sonuc.durum]
    return f"{baslik}\n{sonuc.cikti}" if sonuc.cikti and sonuc.durum != "yok" else baslik
