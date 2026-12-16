"""Bulunan dosyayı Windows'ta açar ya da klasöründe gösterir. Ekranı bilmez."""
import os
import subprocess
from pathlib import Path

import ayarlar


class AcmaHatasi(Exception):
    """Mesajı kullanıcıya olduğu gibi gösterilebilir."""


def calistirilabilir(yol):
    """Açınca PROGRAM olarak çalışacak dosya mı? Bunlara "Aç" sunulmaz, yalnız klasörü gösterilir."""
    return Path(yol).suffix.lower() in ayarlar.CALISTIRILABILIR_UZANTILAR


def _var_olmali(yol):
    if not Path(yol).exists():
        raise AcmaHatasi("Dosya artık yerinde değil (taşınmış, silinmiş ya da disk takılı değil).")


def ac(yol):
    """Dosyayı (ya da klasörü) Windows'un varsayılan programıyla açar."""
    _var_olmali(yol)
    if calistirilabilir(yol) and not Path(yol).is_dir():
        raise AcmaHatasi("Bu dosya bir program; Morpik program çalıştırmaz. 'Klasörü göster'i kullan.")
    try:
        os.startfile(str(yol))
    except OSError:
        raise AcmaHatasi("Windows bu dosyayı açamadı (türünü açacak program olmayabilir).")


def klasorde_goster(yol):
    """Dosya Gezgini'ni açar ve dosyayı seçili gösterir."""
    _var_olmali(yol)
    # Windows yollarında tırnak (") bulunamaz; o yüzden tırnak içine almak güvenlidir.
    subprocess.Popen(f'explorer /select,"{Path(yol)}"')
