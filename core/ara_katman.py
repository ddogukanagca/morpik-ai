"""Ara katman: kullanıcı mesajı modele gitmeden önce sırayla bu süzgeçlerden geçer.

Kullanıcı mesajı süzgeçleri burada. Koruma kalkanı (core/koruma/) bu kancaya takılır; dosya parçası,
araç sonucu ve cevap süzgeçleri de aynı `Karar` biçimini kullanır. Ekranı bilmez.
"""
from dataclasses import dataclass


@dataclass
class Karar:
    izin_var: bool
    mesaj: str          # izin varsa (belki düzeltilmiş) mesaj; yoksa kullanıcıya gösterilecek neden
    kural: str = ""     # hangi süzgeç karar verdi (iz günlüğü için)
    degisti: bool = False   # izin var ama süzgeç metne dokundu (ör. gizli değer maskelendi)


def bos_mesaj_kontrolu(mesaj):
    if not mesaj.strip():
        return Karar(False, "Boş bir mesaj gönderemezsin.", "bos_mesaj")
    return Karar(True, mesaj)


VARSAYILAN_SUZGECLER = [bos_mesaj_kontrolu]


def uygula(mesaj, suzgecler=None):
    """Süzgeçleri sırayla çalıştırır. Biri engellerse hemen durur."""
    for suzgec in (VARSAYILAN_SUZGECLER if suzgecler is None else suzgecler):
        karar = suzgec(mesaj)
        if not karar.izin_var:
            return karar
        mesaj = karar.mesaj
    return Karar(True, mesaj)
