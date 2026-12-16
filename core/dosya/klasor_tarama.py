"""Seçilen klasörün içindeki dosya ve klasör ADLARINI listeler. Ekranı bilmez.

Yalnız okur: dosyaların içini açmaz, hiçbir şeyi değiştirmez, seçilen klasörün dışına çıkmaz.
"""
import os
import stat
from dataclasses import dataclass

import ayarlar


@dataclass
class Oge:
    goreli: str          # seçilen klasöre göre yol: "linux\\Hafta 5 - Süreç Yönetimi.pdf"
    klasor_mu: bool
    boyut: int = 0
    degisme: float = 0   # son değiştirilme zamanı (saniye)


# Windows: dosyanın içi bu bilgisayarda değil; açmak internetten indirmeyi başlatır.
_BULUTTA = 0x1000 | 0x40000 | 0x400000


def bulutta_mi(durum):
    """os.stat sonucu yalnız bulutta duran bir dosyaya mı ait?"""
    return bool(getattr(durum, "st_file_attributes", 0) & _BULUTTA)


def _atlanacak(girdi, durum):
    """Gizli/sistem dosyaları, geçici Office dosyaları ve program klasörleri listeye girmez."""
    ad = girdi.name.lower()
    if ad.startswith((".", "~$", "$")) or ad in ayarlar.TARAMADA_ATLANAN:
        return True
    gizli = stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM
    return bool(getattr(durum, "st_file_attributes", 0) & gizli)


def tara(kok, sinir=None, dur=None):
    """Döndürür: (öğe listesi, sınıra takıldı mı). Klasörün kendisi açılamazsa None döner
    (ör. disk takılı değil): o durumda eski liste silinmemeli.

    dur: True döndürürse tarama yarıda bırakılır (uygulama kapanıyor) ve None döner."""
    sinir = ayarlar.MAKS_TARANAN if sinir is None else sinir
    try:
        os.scandir(kok).close()
    except OSError:
        return None
    ogeler, sirada = [], [""]
    while sirada:
        goreli = sirada.pop()
        if dur and dur():
            return None
        try:
            with os.scandir(os.path.join(kok, goreli)) as girdiler:
                girdiler = sorted(girdiler, key=lambda g: g.name.lower())
        except OSError:      # izin yok: yalnız bu alt klasör atlanır
            continue
        for g in girdiler:
            try:
                durum = g.stat(follow_symlinks=False)
                # Kısayol bağlantıları (link/junction) izlenmez: seçilmeyen yere götürebilir, döngü yapabilir.
                if g.is_symlink() or g.is_junction() or _atlanacak(g, durum):
                    continue
                klasor_mu = g.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if len(ogeler) >= sinir:
                return ogeler, True
            yol = os.path.join(goreli, g.name)
            ogeler.append(Oge(yol, klasor_mu, 0 if klasor_mu else durum.st_size, durum.st_mtime))
            if klasor_mu:
                sirada.append(yol)
    return ogeler, False
