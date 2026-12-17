class Ogrenci:
    def __init__(self, ad, notlar=[]):
        self.ad = ad
        self.notlar = notlar

    def not_ekle(self, puan):
        self.notlar.append(puan)

    def ortalama(self):
        return sum(self.notlar) / len(self.notlar) if self.notlar else 0
