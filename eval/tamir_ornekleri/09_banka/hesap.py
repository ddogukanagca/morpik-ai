class Hesap:
    def __init__(self, bakiye=0):
        self.bakiye = bakiye
        self.hareketler = []

    def yatir(self, tutar):
        if tutar <= 0:
            raise ValueError("tutar pozitif olmalı")
        self.bakiye += tutar
        self.hareketler.append(("yatir", tutar))

    def cek(self, tutar):
        if tutar <= 0:
            raise ValueError("tutar pozitif olmalı")
        self.bakiye -= tutar
        self.hareketler.append(("cek", tutar))

    def aktar(self, diger, tutar):
        self.cek(tutar)
        diger.yatir(tutar)
