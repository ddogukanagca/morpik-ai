"""Masaüstünde duran Morpik penceresi: şeffaf, çerçevesiz, sürüklenebilir."""
from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

import ayarlar
from core import cubuk, konum_kaydi, piksel_resim


class MaskotPenceresi(QWidget):
    # Sinyal = "bir şey oldu" haberi. Faz 3'te sohbet penceresi bunu dinleyecek.
    sohbet_istendi = Signal()
    detay_istendi = Signal()    # çubuğa tıklandı: token ayrıntıları açılsın
    kapat_istendi = Signal()

    def __init__(self):
        super().__init__()
        # Qt.Tool: görev çubuğunda görünmez. Frameless: çerçevesiz.
        # WindowStaysOnTopHint: her zaman üstte.
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
        )
        # Pencerenin arkasını tamamen şeffaf yap (yalnız boyanan kareler görünür).
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setToolTip("Morpik")

        self._olcek = ayarlar.MASKOT_OLCEK
        gen, yuk, self._kareler = piksel_resim.svg_oku(ayarlar.MASKOT_SVG)
        self._resim_genisligi = gen * self._olcek   # çubuk bunun sağında durur
        # Pencere, maskot + elindeki çubuk için biraz daha geniştir.
        self.setFixedSize((gen + ayarlar.CUBUK_GENISLIK_BIRIM) * self._olcek, yuk * self._olcek)
        self._cubuk_rengi = cubuk.cubuk_rengi(0)
        self._basilan_x = 0

        self._basilan_nokta = None   # fareye basıldığı an ekrandaki yer
        self._pencere_baslangic = None
        self._surukleniyor = False
        self._ustte = True
        self._zipliyor = False

        self._konumu_yukle()

    # ---------- Çizim ----------
    def paintEvent(self, olay):
        boyaci = QPainter(self)
        boyaci.setRenderHint(QPainter.Antialiasing, False)  # kenar yumuşatma kapalı = keskin piksel
        o = self._olcek
        for x, y, w, h, renk in self._kareler:
            boyaci.fillRect(QRect(x * o, y * o, w * o, h * o), QColor(renk))
        self._cubugu_ciz(boyaci, o)

    def _cubugu_ciz(self, boyaci, o):
        """Maskotun sağ elinin yanında küçük, düz renkli dikey çubuk.
        Morpik'in kendi pikselleri değişmez; çubuk yalnızca renk değiştirir."""
        sol = self._resim_genisligi // o          # çubuğun başladığı birim (maskot 16 birim)
        genislik, yukseklik = ayarlar.CUBUK_GENISLIK_BIRIM, ayarlar.CUBUK_YUKSEKLIK_BIRIM
        ust = 4                                   # eli hizasında (el 7-9. satırlarda)
        boyaci.fillRect(QRect(sol * o, ust * o, genislik * o, yukseklik * o), QColor("#2A1240"))  # çerçeve
        boyaci.fillRect(QRect((sol + 1) * o, (ust + 1) * o, (genislik - 2) * o, (yukseklik - 2) * o),
                        QColor(self._cubuk_rengi))

    def cubuk_oranini_ayarla(self, oran):
        """Token çubuğunun rengini kullanım oranına (0-1) göre günceller."""
        self._cubuk_rengi = cubuk.cubuk_rengi(oran)
        self.update()

    # ---------- Fare: tık mı, sürükleme mi? ----------
    def mousePressEvent(self, olay):
        if olay.button() == Qt.LeftButton:
            self._basilan_nokta = olay.globalPosition().toPoint()
            self._pencere_baslangic = self.pos()
            self._basilan_x = olay.position().x()
            self._surukleniyor = False

    def mouseMoveEvent(self, olay):
        if self._basilan_nokta is None:
            return
        fark = olay.globalPosition().toPoint() - self._basilan_nokta
        # Birkaç pikselden az kıpırdadıysa bu hâlâ "tık" sayılır (el titremesi).
        if not self._surukleniyor and fark.manhattanLength() >= ayarlar.SURUKLEME_ESIGI:
            self._surukleniyor = True
        if self._surukleniyor:
            hedef = self._pencere_baslangic + fark
            # Fare nereye giderse gitsin maskot ekranın içinde kalır.
            # Fare hangi ekrandaysa (birden fazla monitör olabilir) o ekrana sığdırılır.
            ekran = QGuiApplication.screenAt(olay.globalPosition().toPoint())
            alan = self.ekran_alani(ekran)
            x, y = konum_kaydi.ekrana_sigdir(hedef.x(), hedef.y(), self.width(), self.height(), alan)
            self.move(x, y)

    def mouseReleaseEvent(self, olay):
        if olay.button() != Qt.LeftButton or self._basilan_nokta is None:
            return
        if self._surukleniyor:
            self._konumu_kaydet()
        elif self._basilan_x >= self._resim_genisligi:
            self.detay_istendi.emit()      # çubuğa tıklandı
        else:
            self.sohbet_istendi.emit()     # balon maskotun zıplamadan ÖNCEKİ yerine göre açılsın
            self._ziplama()
        self._basilan_nokta = None
        self._surukleniyor = False

    def _ziplama(self):
        """Tıkın algılandığını göstermek için maskot küçük bir zıplama yapar."""
        if self._zipliyor:     # art arda tıkta maskot her seferinde yukarı tırmanmasın
            return
        self._zipliyor = True
        ilk = self.pos()
        self.move(ilk + QPoint(0, -self._olcek * 2))
        havada = self.pos()
        QTimer.singleShot(90, self, lambda: self._ziplamadan_don(ilk, havada))

    def _ziplamadan_don(self, ilk, havada):
        self._zipliyor = False
        if self.pos() == havada:   # bu arada taşındıysa ya da konum sıfırlandıysa geri çekme
            self.move(ilk)

    # ---------- Sağ tık menüsü ----------
    def contextMenuEvent(self, olay):
        self.menu_olustur().exec(olay.globalPos())

    def menu_olustur(self, ust=None):
        """Sağ tık ve sistem tepsisi aynı menüyü kullanır."""
        menu = QMenu(ust)
        menu.addAction("Sohbeti Aç/Kapat", self.sohbet_istendi.emit)
        ustte = menu.addAction("Her Zaman Üstte")
        ustte.setCheckable(True)
        ustte.setChecked(self._ustte)
        ustte.toggled.connect(self.ustte_ayarla)
        # Tepsi menüsü bir kez kurulur; açılırken işareti güncel duruma getir.
        menu.aboutToShow.connect(lambda: ustte.setChecked(self._ustte))
        menu.addAction("Gizle (Sistem Tepsisine Al)", self.hide)
        menu.addAction("Konumu Sıfırla", self.konumu_sifirla)
        menu.addSeparator()
        menu.addAction("Kapat", self.kapat_istendi.emit)
        return menu

    def ustte_ayarla(self, acik):
        if acik == self._ustte:
            return
        self._ustte = acik
        gorunuyordu = self.isVisible()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, acik)
        if gorunuyordu:      # gizli maskot kendiliğinden ortaya çıkmasın
            self.show()  # bayrak değişince pencerenin yeniden gösterilmesi gerekir

    # ---------- Konum ----------
    def ekran_alani(self, ekran=None):
        """Ekranın kullanılabilir alanı (görev çubuğu hariç).
        Ekran verilmezse maskotun şu an bulunduğu ekran (birden fazla monitör olabilir)."""
        ekran = ekran or self.screen() or QGuiApplication.primaryScreen()
        alan = ekran.availableGeometry()
        return alan.x(), alan.y(), alan.width(), alan.height()

    def _varsayilan_konum(self):
        """Ekranın sağ alt köşesi (görev çubuğunun üstü)."""
        sol, ust, gen, yuk = self.ekran_alani()
        return sol + gen - self.width() - 24, ust + yuk - self.height() - 24

    def _konumu_yukle(self):
        kayit = konum_kaydi.oku(ayarlar.KONUM_DOSYASI)
        # Kayıtlı yer hangi ekranın içindeyse maskot o ekranda açılır (ikinci monitör dahil).
        # O monitör artık takılı değilse ana ekranın sağ altına döner.
        ekran = QGuiApplication.screenAt(QPoint(*kayit)) if kayit else None
        if ekran is None:
            kayit, ekran = self._varsayilan_konum(), QGuiApplication.primaryScreen()
        x, y = konum_kaydi.ekrana_sigdir(*kayit, self.width(), self.height(), self.ekran_alani(ekran))
        self.move(x, y)

    def _konumu_kaydet(self):
        konum_kaydi.kaydet(ayarlar.KONUM_DOSYASI, self.x(), self.y())

    def konumu_sifirla(self):
        x, y = self._varsayilan_konum()
        self.move(x, y)
        self._konumu_kaydet()
