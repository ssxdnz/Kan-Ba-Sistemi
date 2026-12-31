import sys 
from PyQt5.QtWidgets import QSizePolicy, QVBoxLayout, QWidget
from PyQt5.QtWidgets import (
    QApplication,
    QHeaderView,
    QLineEdit,
    QMainWindow,
    QMessageBox,
)
from PyQt5.QtCore import QDateTime
from ui_bagisci import Ui_MainWindow as Ui_Bagisci
from ui_giris import Ui_GirisWindow as Ui_Giris
from ui_stok import Ui_MainWindow as Ui_Stok
from ui_talep import Ui_MainWindow as Ui_Talep
import os
import certifi
from pymongo import MongoClient


def tablo_esnet(table):
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

def get_stock_collection():
    uri = os.getenv("MONGODB_URI")
    if not uri:
        raise RuntimeError("MONGODB_URI ortam degiskeni tanimli degil.")
    client = MongoClient(uri, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=5000)
    return client["kan_bagisi_db"]["stoklar"]

def get_db():
    uri = os.getenv("MONGODB_URI")
    if not uri:
        raise RuntimeError("MONGODB_URI ortam degiskeni tanimli degil.")
    client = MongoClient(uri, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=5000)
    return client["kan_bagisi_db"]

def get_donors_collection():
    return get_db()["bagiscilar"]

def get_requests_collection():
    return get_db()["acil_talepler"]

class GirisEkrani(QMainWindow, Ui_Giris):
    def __init__(self, on_bagisci_giris, on_hastane_giris):
        super().__init__()
        self.setupUi(self)
        self.on_bagisci_giris = on_bagisci_giris
        self.on_hastane_giris = on_hastane_giris

        self.btn_giris_yap.clicked.connect(self.bagisci_giris)
        self.btn_hastane_giris.clicked.connect(self.hastane_giris)

        self.btn_kayit_ol.clicked.connect(self.bagisci_kayit_ve_giris)
        if hasattr(self, "txt_hastane_sifre"):
            self.txt_hastane_sifre.setEchoMode(QLineEdit.Password)

        if hasattr(self, "centralwidget") and self.centralwidget.layout() is None:
            layout = QVBoxLayout(self.centralwidget)
            for child in self.centralwidget.findChildren(QWidget):
                if child.parent() is self.centralwidget:
                    layout.addWidget(child)

        for name in (
            "txt_giris_tc",
            "txt_giris_sifre",
            "txt_hastane_tc",
            "txt_hastane_sifre",
            "btn_giris_yap",
            "btn_hastane_giris",
        ):
            w = getattr(self, name, None)
            if w is not None:
                w.setMaximumWidth(16777215)
                w.setMinimumHeight(34)
                w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def bagisci_giris(self):
        tc = self.txt_giris_tc.text().strip()
        sifre = self.txt_giris_sifre.text().strip()
        if not tc or not sifre:
            QMessageBox.warning(self, "Eksik Bilgi", "TC ve şifre gir.")
            return
        
        self.on_bagisci_giris({"tc": tc, "ad_soyad": tc, "il": "-", "ilce": "-"})

    def hastane_giris(self):
        tc = self.txt_hastane_tc.text().strip()
        sifre = self.txt_hastane_sifre.text().strip()
        if not tc or not sifre:
            QMessageBox.warning(self, "Eksik Bilgi", "Yetkili TC ve şifre gir.")
            return
        self.on_hastane_giris({"tc": tc})

    def bagisci_kayit_ve_giris(self):
        tc = self.txt_giris_tc.text().strip()
        sifre = self.txt_giris_sifre.text().strip()
        if not tc or not sifre:
            QMessageBox.warning(self, "Eksik Bilgi", "Kayıt için TC ve şifre gir.")
            return

        user_doc = {"tc": tc, "ad_soyad": tc, "il": "-", "ilce": "-"}
        try:
            col = get_donors_collection()
            kayit = col.find_one({"tc": tc})
            if kayit:
                user_doc = {
                    "tc": kayit.get("tc", tc),
                    "ad_soyad": kayit.get("ad_soyad", tc),
                    "il": kayit.get("il", "-"),
                    "ilce": kayit.get("ilce", "-"),
                }
            else:
                col.insert_one({
                    "tc": tc,
                    "sifre": sifre,
                    "ad_soyad": tc,
                    "il": "-",
                    "ilce": "-",
                }) 
        
        except Exception as e:
            QMessageBox.warning(self, "Veritabanı Uyarısı", f"Kayıt kontrolü yapılamadı: {e}")

        self.on_bagisci_giris(user_doc)

class BagisciEkrani(QMainWindow, Ui_Bagisci):
    def __init__(self, user, on_logout):
        super().__init__()
        self.setupUi(self)
        self.user = user
        tablo_esnet(self.tbl_donor_notif)

        self.lbl_donor_hosgeldin.setText(f"Hoş Geldiniz, {user.get('ad_soyad', '')}")
        self.lbl_donor_konum.setText(f"İl: {user.get('il', '-')} | İlçe: {user.get('ilce', '-')}")

        self.btn_donor_logout.clicked.connect(on_logout)
        yenile_btn = getattr(self, "btn_donor_refresh", None) or getattr(self, "pushButton_2", None)
        if yenile_btn is not None:
            yenile_btn.clicked.connect(self.bildirim_yukle)
        self.bildirim_yukle()

    def bildirim_yukle(self):
        self.tbl_donor_notif.setRowCount(0)


class StokEkrani(QMainWindow, Ui_Stok):
    def __init__(self, on_logout, on_open_talep):
        super().__init__()
        self.setupUi(self)
        tablo_esnet(self.tbl_stock)

        self.btn_stock_update.clicked.connect(self.stok_guncelle)
        self.btn_stock_refresh.clicked.connect(self.stok_yukle)
        self.btn_go_request.clicked.connect(on_open_talep)
        self.btn_staff_logout.clicked.connect(on_logout)
        self.stok_yukle()

    def stok_yukle(self):
        self.tbl_stock.setRowCount(0)
        try:
            col = get_stock_collection()
            kayitlar = list(col.find().sort("kan_grubu", 1))
        except Exception as e:
            QMessageBox.warning(self, "Veritabanı Hatası", f"Stoklar yüklenemedi:\n{e}")
            return

        for row_idx, doc in enumerate(kayitlar):
            self.tbl_stock.insertRow(row_idx)
            degerler = [
                str(doc.get("kan_grubu", "")),
                str(doc.get("unite", 0)),
                str(doc.get("durum", "")),
                str(doc.get("son_guncelleme", "")),
            ]
            for col_idx, val in enumerate(degerler):
                self.tbl_stock.setItem(row_idx, col_idx, QTableWidgetItem(val))

    def stok_guncelle(self):
        kan = self.cmb_stock_blood.currentText()
        unite = self.spn_stock_units.value()
        durum = "Yeterli" if unite >= 10 else ("Kritik" if unite > 0 else "Tükendi")
        tarih = QDateTime.currentDateTime().toString("dd.MM.yyyy HH:mm")

        try:
            col = get_stock_collection()
            res = col.update_one(
                {"kan_grubu": kan},
                {
                    "$set": {
                        "kan_grubu": kan,
                        "unite": unite,
                        "durum": durum,
                        "son_guncelleme": tarih,
                    }
                },
                upsert=True,
            )
          
        except Exception as e:
            print("DB HATASI:", repr(e))
            QMessageBox.critical(self, "Kayıt Hatası", f"Stok kaydedilemedi:\n{e}")
            return

        self.stok_yukle()
        QMessageBox.information(self, "Stok", f"{kan} -> {unite} ünite kaydedildi.")

class TalepEkrani(QMainWindow, Ui_Talep):
    def __init__(self, on_back):
        super().__init__()
        self.setupUi(self)
        self.btn_back_stock.clicked.connect(on_back)
        self.btn_send_alert.clicked.connect(self.talep_gonder)

    def talep_gonder(self):
        kan = self.cmb_req_blood.currentText()
        unite = self.spn_req_units.value()
        il = self.cmb_req_city.currentText()
        ilce = self.cmb_req_district.currentText()
        QMessageBox.information(self, "Acil Çağrı", f"{il}/{ilce} - {kan} ({unite} ünite)")


class UygulamaYoneticisi:
    def __init__(self):
        self.aktif = None
        self.giris_ac()

    def gec(self, yeni_pencere):
        eski = self.aktif
        self.aktif = yeni_pencere
        self.aktif.show()
        if eski is not None:
            eski.close()

    def giris_ac(self):
        self.gec(GirisEkrani(self.bagisci_ac, self.stok_ac))

    def bagisci_ac(self, user):
        self.gec(BagisciEkrani(user, self.giris_ac))

    def stok_ac(self, _user=None):
        self.gec(StokEkrani(self.giris_ac, self.talep_ac))

    def talep_ac(self):
        self.gec(TalepEkrani(self.stok_ac))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    _yonetici = UygulamaYoneticisi()
    sys.exit(app.exec_())