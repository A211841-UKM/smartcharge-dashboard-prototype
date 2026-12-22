# ⚡ SmartCharge — Papan Pemuka Penguatkuasaan & Pengurusan Pintar Petak EV

Prototaip fideliti tinggi berasaskan **Streamlit** bagi projek tahun akhir **SmartCharge: Sistem Penguatkuasaan dan Pengurusan Pintar Petak Pengecasan Kenderaan Elektrik Berasaskan Penglihatan Komputer** (FTSM, UKM).

## Ciri Utama Prototaip (Selaras dengan Bab 3 & Bab 4)
- **Log Masuk Terkawal (UC1 / KF1):** Pengesahan akaun staf berdaftar dengan kata laluan tersulit (*SHA-256 hash*) tanpa pendaftaran terbuka.
- **Pemantauan Langsung Petak EV (UC2 / KF2–KF3):** Simulasi suapan CCTV beranotasi kotak ROI, *bounding box* YOLOv8, *Track ID* ByteTrack, pengesanan kabel pengecas, dan pemasa tempoh penimbal (*grace period*).
- **Kod Warna Status Seragam:**
  - 🟢 **Tersedia** (Petak kosong)
  - 🔵 **Patuh** (EV sedang mengecas dengan kabel bersambung)
  - 🟡 **Tempoh Penimbal** (EV berhenti tanpa kabel dalam had *grace period* 5–10 minit)
  - 🔴 **Pelanggaran** (*ICE-ing* atau *Bay Hogging*)
- **Amaran Visual & Tangkap Layar Bukti Automatik (UC3–UC4 / KF4):** Menjana notifikasi merah serta menyimpan imej bukti kejadian dan cap masa secara automatik.
- **Rekod Sejarah Log & Muat Turun CSV (UC5 / KF5):** Carian, penapisan, pratonton gambar bukti, kemas kini status tindakan, statistik pelanggaran, dan eksport CSV.
- **Log Keluar Selamat (UC6 / KF6):** Menamatkan sesi pengguna aktif.

## Akaun Demo
| Peranan | ID Pengguna | Kata Laluan |
| :--- | :--- | :--- |
| Pentadbir Fasiliti | `admin01` | `smartcharge123` |
| Pengawal Keselamatan | `pengawal01` | `guard123` |

## Cara Menjalankan Projek

### 1. Streamlit Community Cloud (Paling Pantas)
1. Muat naik semua fail dalam repositori ini ke repositori GitHub anda.
2. Layari [share.streamlit.io](https://share.streamlit.io) dan log masuk menggunakan GitHub.
3. Klik **Create app**, pilih repositori anda, branch `main`, dan fail utama `app.py`.
4. Klik **Deploy**.

### 2. GitHub Codespaces / Komputer Tempatan
```bash
pip install -r requirements.txt
streamlit run app.py
```
