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
from core.tools.alan import _sade

_PENCERESIZ = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# unittest'in son satırları:  "Ran 3 tests in 0.002s" + boş satır + "OK" (ya da "FAILED (failures=1)")
_OZET = re.compile(r"^Ran (\d+) tests? in [\d.]+s[ \t]*\n\s*\n(OK|FAILED|NO TESTS RAN)\b", re.MULTILINE)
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
                 if not any(k in _sade(ad).upper() for k in GIZLI_ORTAM)}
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
    # "Geçti" için çıkış kodu yetmez: unittest sonda "Ran N tests in ...s" ve altında OK/FAILED yazar.
    # Kod testin ortasında sessizce çıkıp (os._exit(0)) ya da kendi çıktısına "OK" yazarak taklit
    # edemesin diye YALNIZ en sondaki özet okunur.
    ozet = _OZET.findall(cikti)
    sayi, durum = (int(ozet[-1][0]), ozet[-1][1]) if ozet else (None, None)
    if kod == 5 or (kod == 0 and (sayi == 0 or durum == "NO TESTS RAN")):
        return TestSonucu("yok", cikti)
    basarili = kod == 0 and sayi is not None and sayi >= 1 and durum == "OK"
    return TestSonucu("gecti" if basarili else "kaldi", cikti)


def modele_anlat(sonuc):
    """Sonucu modelin okuyacağı yazıya çevirir."""
    baslik = {"gecti": "BAŞARILI: bütün testler geçti.",
              "kaldi": "BAŞARISIZ: testler kaldı.",
              "yok": "Klasörde test bulunamadı (test*.py dosyaları).",
              "zaman": f"Testler {ayarlar.AJAN_TEST_SURE_SN} saniyede bitmedi (sonsuz döngü olabilir).",
              "durduruldu": "Test durduruldu."}[sonuc.durum]
    return f"{baslik}\n{sonuc.cikti}" if sonuc.cikti and sonuc.durum != "yok" else baslik
