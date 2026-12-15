"""Başlangıç noktası: parçaları birbirine bağlar, iş yapmaz."""
import sys

from PySide6.QtWidgets import QApplication

from ui.maskot_penceresi import MaskotPenceresi
from ui.tepsi import tepsi_olustur


def main():
    uygulama = QApplication(sys.argv)
    # Maskot gizlenince pencere kalmaz; yine de tepsi simgesi uygulamayı açık tutar.
    uygulama.setQuitOnLastWindowClosed(False)

    maskot = MaskotPenceresi()
    tepsi = tepsi_olustur(maskot, uygulama)  # değişkende tutulmazsa silinir
    maskot.kapat_istendi.connect(uygulama.quit)
    # Faz 2'de sohbet yok; tık algılanınca terminale yazarız. Faz 3'te baloncuk bağlanacak.
    maskot.sohbet_istendi.connect(lambda: print("Sohbet istendi (Faz 3'te baloncuk açılacak)"))
    maskot.show()

    sys.exit(uygulama.exec())


if __name__ == "__main__":
    main()
