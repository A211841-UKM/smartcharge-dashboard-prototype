import hashlib
import io
from datetime import datetime
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import pandas as pd
import streamlit as st

# ==============================================================================
# KONFIGURASI HALAMAN
# ==============================================================================
st.set_page_config(
    page_title="SmartCharge — Papan Pemuka Penguatkuasaan EV",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# FUNGSI KESELAMATAN & AKAUN DEMO (SELARI DENGAN JADUAL 4.2)
# ==============================================================================
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


DEMO_USERS = {
    "admin01": {
        "nama_penuh": "Maira Fareeha (Pentadbir Fasiliti)",
        "peranan": "Pentadbir",
        "kata_laluan_hash": hash_password("smartcharge123"),
        "status_aktif": True,
    },
    "pengawal01": {
        "nama_penuh": "Ahmad Faiz (Pengawal Keselamatan)",
        "peranan": "Pengawal Keselamatan",
        "kata_laluan_hash": hash_password("guard123"),
        "status_aktif": True,
    },
}

CAMERA_OPTIONS = {
    "CAM-01": {
        "label": "CAM-01 — Zon A, Aras B1",
        "jenis": "Kamera IP Khusus",
        "zon": "Zon A - Aras B1",
    },
    "CAM-02": {
        "label": "CAM-02 — Zon B, Aras B1",
        "jenis": "CCTV Sedia Ada",
        "zon": "Zon B - Aras B1",
    },
}

# ==============================================================================
# FUNGSI PENJANAAN VISUAL SUAPAN KAMERA & POTONGAN NOMBOR PLAT
# ==============================================================================
def render_cctv_frame(bays: dict, cam_id: str, grace_limit: int, timestamp_str: str) -> bytes:
    cam_info = CAMERA_OPTIONS[cam_id]
    fig, ax = plt.subplots(figsize=(11.5, 5.4), dpi=140)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#0f172a")
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 8.6)
    ax.axis("off")

    # Bar status atas (Header Kamera)
    header_rect = patches.Rectangle((0, 7.85), 16, 0.75, facecolor="#020617", edgecolor="none")
    ax.add_patch(header_rect)
    ax.add_patch(patches.Circle((0.45, 8.22), 0.12, facecolor="#ef4444"))
    header_text = (
        f"LIVE  |  {cam_id}: {cam_info['zon'].upper()} ({cam_info['jenis'].upper()})  |  "
        f"YOLO (v7/v8) + ByteTrack + OCR  |  {timestamp_str}"
    )
    ax.text(0.75, 8.22, header_text, color="#e2e8f0", fontsize=8.5, va="center", fontweight="bold", family="monospace")

    # Pemetaan kod 4 warna
    color_map = {
        "Tersedia": "#22c55e",
        "Patuh": "#3b82f6",
        "Tempoh Penimbal": "#f59e0b",
        "Pelanggaran": "#ef4444",
    }

    bay_keys = ["EV-01", "EV-02", "EV-03", "EV-04"]
    start_x = 0.5
    bay_w = 3.45
    gap = 0.4

    for idx, kod in enumerate(bay_keys):
        bay = bays[kod]
        x0 = start_x + idx * (bay_w + gap)
        y0 = 1.25
        h = 6.2
        c = color_map.get(bay["status"], "#22c55e")

        # Kotak ROI Petak
        roi_box = patches.FancyBboxPatch(
            (x0, y0), bay_w, h,
            boxstyle="round,pad=0.06,rounding_size=0.12",
            linewidth=2.3, edgecolor=c, facecolor="#1e293b", alpha=0.92,
        )
        ax.add_patch(roi_box)

        # Tag ROI di penjuru kiri atas
        roi_tag = patches.FancyBboxPatch(
            (x0, y0 + h - 0.38), 1.55, 0.42,
            boxstyle="round,pad=0.02,rounding_size=0.06",
            linewidth=0, facecolor=c,
        )
        ax.add_patch(roi_tag)
        ax.text(x0 + 0.77, y0 + h - 0.17, f"ROI: {kod}", color="#ffffff", fontsize=7.8, ha="center", va="center", fontweight="bold")

        # Label kod fizikal petak & tiang pengecas
        ax.add_patch(patches.Rectangle((x0 + 1.15, y0 + h - 0.92), 1.15, 0.38, facecolor="#0f172a", edgecolor="#64748b", linewidth=1))
        ax.text(x0 + 1.72, y0 + h - 0.73, kod, color="#cbd5e1", fontsize=8, ha="center", va="center", fontweight="bold")

        # Unit stesen pengecas kecil di bahagian atas kanan petak
        ax.add_patch(patches.Rectangle((x0 + 2.68, y0 + h - 0.95), 0.48, 0.45, facecolor="#334155", edgecolor="#94a3b8", linewidth=1))
        ax.text(x0 + 2.92, y0 + h - 0.73, "EVSE", color="#93c5fd", fontsize=5.8, ha="center", va="center", fontweight="bold")

        if bay["status"] == "Tersedia":
            ax.text(x0 + bay_w / 2, y0 + 2.85, "PETAK EV\nTERSEDIA", color="#22c55e", fontsize=10.5, ha="center", va="center", fontweight="bold")
            ax.text(x0 + bay_w / 2, y0 + 0.35, "Status: Kosong", color="#94a3b8", fontsize=7.3, ha="center", va="center")
        else:
            # Kotak pengesanan YOLO kenderaan
            det_box = patches.Rectangle((x0 + 0.32, y0 + 1.05), bay_w - 0.64, 3.85, facecolor="none", edgecolor=c, linewidth=1.8, linestyle="--")
            ax.add_patch(det_box)

            # Tag YOLO + ByteTrack
            conf = "0.96" if bay["jenis"] == "EV" else "0.95"
            det_tag = patches.Rectangle((x0 + 0.32, y0 + 4.9), bay_w - 0.64, 0.38, facecolor=c, edgecolor="none")
            ax.add_patch(det_tag)
            ax.text(
                x0 + 0.42, y0 + 5.09,
                f"ID{bay['track_id']} {bay['jenis']} {conf}",
                color="#ffffff", fontsize=7.4, va="center", fontweight="bold",
            )

            # Siluet badan kenderaan
            car_color = "#60a5fa" if bay["jenis"] == "EV" else "#94a3b8"
            car_body = patches.FancyBboxPatch(
                (x0 + 0.62, y0 + 1.35), bay_w - 1.24, 3.25,
                boxstyle="round,pad=0.05,rounding_size=0.22",
                facecolor=car_color, edgecolor="#f8fafc", linewidth=1.2,
            )
            ax.add_patch(car_body)
            # Cermin depan & belakang
            ax.add_patch(patches.Rectangle((x0 + 0.82, y0 + 3.55), bay_w - 1.64, 0.62, facecolor="#1e293b", edgecolor="none"))
            ax.add_patch(patches.Rectangle((x0 + 0.86, y0 + 1.85), bay_w - 1.72, 0.48, facecolor="#1e293b", edgecolor="none"))

            # Garisan kabel pengecas (bersambung vs di stesen)
            if bay["kabel"] == "Bersambung":
                ax.plot([x0 + 2.92, x0 + 2.92, x0 + 2.55], [y0 + h - 0.95, y0 + 4.45, y0 + 4.45], color="#38bdf8", linewidth=2.8)
                ax.add_patch(patches.Circle((x0 + 2.55, y0 + 4.45), 0.11, facecolor="#22d3ee", edgecolor="#ffffff", linewidth=0.8))
            else:
                # Kepala pengecas masih tersangkut pada stesen (charging_gun)
                ax.add_patch(patches.Circle((x0 + 2.92, y0 + h - 1.05), 0.09, facecolor="#fbbf24", edgecolor="#0f172a", linewidth=0.7))

            # Kotak kecil nombor plat pada bampar belakang
            plate_disp = bay["no_plat"] if bay["no_plat"] not in ["-", ""] else "TIDAK JELAS"
            plate_bg = patches.Rectangle((x0 + 0.85, y0 + 1.38), bay_w - 1.7, 0.34, facecolor="#020617", edgecolor="#facc15", linewidth=1.1)
            ax.add_patch(plate_bg)
            ax.text(x0 + bay_w / 2, y0 + 1.55, plate_disp, color="#ffffff", fontsize=6.8, ha="center", va="center", fontweight="bold", family="monospace")

            # Sepanduk pelanggaran atas kereta
            if bay["status"] == "Pelanggaran":
                alert_lbl = "ICE-ING!" if bay["jenis"] == "ICE" else "BAY HOGGING!"
                ax.add_patch(patches.Rectangle((x0 + 0.35, y0 + 2.72), bay_w - 0.7, 0.62, facecolor="#dc2626", edgecolor="#ffffff", linewidth=1.1))
                ax.text(x0 + bay_w / 2, y0 + 3.03, alert_lbl, color="#ffffff", fontsize=8.8, ha="center", va="center", fontweight="bold")

            # Maklumat kaki ROI (Kabel, Masa, Plat)
            kabel_ringkas = "YA (Disahkan)" if bay["kabel"] == "Bersambung" else "TIADA"
            masa_teks = f"{bay['durasi']}m/{grace_limit}m" if bay["status"] == "Tempoh Penimbal" else f"{bay['durasi']}m"
            ax.text(x0 + bay_w / 2, y0 + 0.66, f"Kabel: {kabel_ringkas}", color="#e2e8f0", fontsize=7.0, ha="center", va="center")
            ax.text(x0 + bay_w / 2, y0 + 0.28, f"Plat: {plate_disp} | Masa: {masa_teks}", color="#cbd5e1", fontsize=6.8, ha="center", va="center")

    # Laluan kenderaan utama di bahagian bawah
    ax.add_patch(patches.Rectangle((0.35, 0.22), 15.3, 0.72, facecolor="#1e293b", edgecolor="none"))
    for dash_x in range(1, 15, 2):
        ax.add_patch(patches.Rectangle((dash_x, 0.62), 1.0, 0.1, facecolor="#94a3b8"))
    ax.text(0.65, 0.4, "LALUAN KENDERAAN UTAMA — ARAH KELUAR ->", color="#94a3b8", fontsize=7.2, va="center")

    buf = io.BytesIO()
    plt.tight_layout(pad=0.15)
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def render_plate_crop(plate_text: str, is_blur: bool = False) -> bytes:
    fig, ax = plt.subplots(figsize=(4.2, 1.35), dpi=130)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#0f172a")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3.2)
    ax.axis("off")

    # Bingkai plat gaya Malaysia (latar hitam, teks putih)
    plate_box = patches.FancyBboxPatch(
        (0.6, 0.85), 8.8, 1.85,
        boxstyle="round,pad=0.05,rounding_size=0.15",
        facecolor="#111827" if not is_blur else "#334155",
        edgecolor="#f8fafc" if not is_blur else "#fbbf24",
        linewidth=2.0,
    )
    ax.add_patch(plate_box)

    if is_blur:
        disp = plate_text if plate_text else "TIDAK JELAS"
        ax.text(5.0, 1.78, disp, color="#cbd5e1", alpha=0.55, fontsize=22, ha="center", va="center", fontweight="bold", family="monospace")
        ax.text(5.0, 0.35, "Potongan Plat | Keyakinan OCR: 42% (Perlu Semakan Manual)", color="#fbbf24", fontsize=7.6, ha="center", va="center", fontweight="bold")
    else:
        ax.text(5.0, 1.78, plate_text, color="#ffffff", fontsize=24, ha="center", va="center", fontweight="bold", family="monospace")
        ax.text(5.0, 0.35, "Potongan Plat | Keyakinan OCR: 96% (Automatik — EasyOCR)", color="#4ade80", fontsize=7.6, ha="center", va="center", fontweight="bold")

    buf = io.BytesIO()
    plt.tight_layout(pad=0.1)
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


# ==============================================================================
# INISIALISASI STATE SESI
# ==============================================================================
def init_state():
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
        st.session_state.current_user = None
        st.session_state.confirm_logout = False
        st.session_state.selected_cam = "CAM-01"
        st.session_state.grace_limit = 5
        st.session_state.track_counter = 106
        st.session_state.violation_counter = 4
        st.session_state.active_alert = None

    if "bays" not in st.session_state:
        st.session_state.bays = {
            "EV-01": {
                "zon": "Zon A - Aras B1",
                "track_id": "#101",
                "jenis": "EV",
                "kabel": "Bersambung",
                "no_plat": "VKA 4821",
                "durasi": 24,
                "status": "Patuh",
            },
            "EV-02": {
                "zon": "Zon A - Aras B1",
                "track_id": "-",
                "jenis": "-",
                "kabel": "-",
                "no_plat": "-",
                "durasi": 0,
                "status": "Tersedia",
            },
            "EV-03": {
                "zon": "Zon A - Aras B1",
                "track_id": "#104",
                "jenis": "EV",
                "kabel": "Tiada",
                "no_plat": "BQT 7729",
                "durasi": 3,
                "status": "Tempoh Penimbal",
            },
            "EV-04": {
                "zon": "Zon A - Aras B1",
                "track_id": "-",
                "jenis": "-",
                "kabel": "-",
                "no_plat": "-",
                "durasi": 0,
                "status": "Tersedia",
            },
        }

    if "logs" not in st.session_state:
        # Jana gambar bukti awal untuk 3 rekod sejarah demo
        sample_img_1 = render_cctv_frame(st.session_state.bays, "CAM-01", 5, "2026-12-26 10:15:08")
        st.session_state.logs = [
            {
                "id_pelanggaran": "PLG-2026-001",
                "cap_masa": "2026-12-26 10:15:08",
                "kod_petak": "EV-02",
                "kamera": "CAM-01 (Kamera IP Khusus)",
                "jenis_kesalahan": "Pencerobohan ICE",
                "nombor_plat": "WXY 3108",
                "status_semakan_ocr": "Automatik",
                "status_tindakan": "Selesai",
                "disemak_oleh": "Ahmad Faiz (Pengawal Keselamatan)",
                "imej_bukti": sample_img_1,
                "imej_plat": render_plate_crop("WXY 3108", is_blur=False),
            },
            {
                "id_pelanggaran": "PLG-2026-002",
                "cap_masa": "2026-12-26 11:42:33",
                "kod_petak": "EV-04",
                "kamera": "CAM-01 (Kamera IP Khusus)",
                "jenis_kesalahan": "Bay Hogging",
                "nombor_plat": "VJG 8842",
                "status_semakan_ocr": "Automatik",
                "status_tindakan": "Dalam Tindakan",
                "disemak_oleh": "Maira Fareeha (Pentadbir Fasiliti)",
                "imej_bukti": sample_img_1,
                "imej_plat": render_plate_crop("VJG 8842", is_blur=False),
            },
            {
                "id_pelanggaran": "PLG-2026-003",
                "cap_masa": "2026-12-26 14:20:17",
                "kod_petak": "EV-03",
                "kamera": "CAM-02 (CCTV Sedia Ada)",
                "jenis_kesalahan": "Pencerobohan ICE",
                "nombor_plat": "P?Q 91?",
                "status_semakan_ocr": "Perlu Semakan Manual",
                "status_tindakan": "Baharu",
                "disemak_oleh": "-",
                "imej_bukti": sample_img_1,
                "imej_plat": render_plate_crop("PKQ 914", is_blur=True),
            },
        ]


init_state()

# ==============================================================================
# SKRIN 1: LOG MASUK STAF (UC1)
# ==============================================================================
if not st.session_state.logged_in:
    st.markdown("<br>", unsafe_allow_html=True)
    _, col_mid, _ = st.columns([1.2, 1.6, 1.2])
    with col_mid:
        st.markdown(
            """
            <div style="text-align:center; margin-bottom: 1rem;">
                <h1 style="margin-bottom:0.2rem;">⚡ SmartCharge</h1>
                <p style="color:#64748b; font-size:0.95rem;">
                    Sistem Penguatkuasaan & Pengurusan Pintar Petak Pengecasan EV
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            st.subheader("Log Masuk Staf")
            st.caption("Capaian terhad kepada akaun individu yang didaftarkan secara terkawal oleh pihak pengurusan.")
            with st.form("login_form"):
                username = st.text_input("ID Pengguna", value="admin01")
                password = st.text_input("Kata Laluan", type="password", value="smartcharge123")
                submit = st.form_submit_button("Log Masuk", type="primary", use_container_width=True)

            if submit:
                user_rec = DEMO_USERS.get(username.strip())
                if user_rec and user_rec["status_aktif"] and user_rec["kata_laluan_hash"] == hash_password(password):
                    st.session_state.logged_in = True
                    st.session_state.current_user = {"id": username.strip(), **user_rec}
                    st.rerun()
                else:
                    st.error("ID pengguna atau kata laluan tidak sah.")

        with st.expander("Maklumat Akaun Demo (Untuk Penilaian Penyelia)"):
            st.markdown(
                """
                - **Pentadbir:** ID `admin01` | Kata Laluan `smartcharge123`
                - **Pengawal Keselamatan:** ID `pengawal01` | Kata Laluan `guard123`
                """
            )
    st.stop()

# ==============================================================================
# BAR SISI NAVIGASI & PENGESAHAN LOG KELUAR (UC6)
# ==============================================================================
with st.sidebar:
    st.markdown("## ⚡ SmartCharge")
    st.caption("Papan Pemuka Penguatkuasaan EV")
    st.divider()

    st.markdown(f"**Pengguna:** {st.session_state.current_user['nama_penuh']}")
    st.markdown(f"**Peranan:** {st.session_state.current_user['peranan']}")
    st.divider()

    menu = st.radio(
        "Navigasi Utama",
        ["Pemantauan Langsung", "Urus & Lihat Rekod Sejarah Log"],
        label_visibility="collapsed",
    )

    st.divider()

    if not st.session_state.confirm_logout:
        if st.button("🚪 Log Keluar", use_container_width=True):
            st.session_state.confirm_logout = True
            st.rerun()
    else:
        st.warning("Sahkan penamatan sesi log keluar?")
        c_yes, c_no = st.columns(2)
        if c_yes.button("Sahkan", type="primary", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.current_user = None
            st.session_state.confirm_logout = False
            st.rerun()
        if c_no.button("Batal", use_container_width=True):
            st.session_state.confirm_logout = False
            st.rerun()

# ==============================================================================
# SKRIN 2: PEMANTAUAN LANGSUNG PETAK EV (UC2, UC3, UC4)
# ==============================================================================
if menu == "Pemantauan Langsung":
    st.title("Pemantauan Langsung Petak EV")
    st.caption(
        "Integrasi Pengesanan Objek YOLO (YOLOv7/YOLOv8), Pengesahan Pertindihan Kabel, "
        "Penjejakan ByteTrack & Pengekstrakan Nombor Plat (OCR)"
    )

    # Sepanduk amaran merah masa nyata (UC3)
    if st.session_state.active_alert:
        st.error(st.session_state.active_alert, icon="🚨")

    # Kiraan Kad KPI
    bays = st.session_state.bays
    n_total = len(bays)
    n_tersedia = sum(1 for b in bays.values() if b["status"] == "Tersedia")
    n_patuh = sum(1 for b in bays.values() if b["status"] == "Patuh")
    n_penimbal = sum(1 for b in bays.values() if b["status"] == "Tempoh Penimbal")
    n_pelanggaran = sum(1 for b in bays.values() if b["status"] == "Pelanggaran")

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Jumlah Petak EV", n_total)
    k2.metric("🟢 Tersedia", n_tersedia)
    k3.metric("🔵 Patuh (Mengecas)", n_patuh)
    k4.metric("🟡 Tempoh Penimbal", n_penimbal)
    k5.metric("🔴 Pelanggaran Aktif", n_pelanggaran)

    st.markdown("---")

    col_cam, col_sim = st.columns([2.2, 1.0], gap="large")

    with col_sim:
        st.subheader("Panel Simulasi Pengesanan (Demo)")
        st.caption("Uji aliran pengesanan AI, kamera dwi-tahap, tempoh penimbal, dan pengekstrakan OCR.")

        cam_choice = st.selectbox(
            "Sumber Kamera (Pendekatan Dwi-Tahap)",
            options=list(CAMERA_OPTIONS.keys()),
            format_func=lambda k: f"{k} — {CAMERA_OPTIONS[k]['jenis']}",
            index=0 if st.session_state.selected_cam == "CAM-01" else 1,
        )
        st.session_state.selected_cam = cam_choice

        selected_bay = st.selectbox("Pilih Petak EV", ["EV-01", "EV-02", "EV-03", "EV-04"], index=1)
        st.session_state.grace_limit = st.slider("Had Tempoh Penimbal (Minit)", 5, 10, st.session_state.grace_limit)
        sim_plate = st.text_input("No. Plat Kenderaan Simulasi", value="VMA 2048").upper().strip()

        st.markdown("**Cetuskan Senario pada Petak Dipilih:**")

        def trigger_violation(bay_id: str, jenis_kenderaan: str, jenis_kesalahan: str, durasi: int, blur_ocr: bool = False):
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cam_info = CAMERA_OPTIONS[st.session_state.selected_cam]
            tid = bays[bay_id]["track_id"]
            if tid == "-":
                tid = f"#{st.session_state.track_counter}"
                st.session_state.track_counter += 1

            plat_rekod = f"{sim_plate[:1]}?{sim_plate[-2:]}?" if blur_ocr else (sim_plate or "VMA 2048")
            status_ocr = "Perlu Semakan Manual" if blur_ocr else "Automatik"

            bays[bay_id].update({
                "zon": cam_info["zon"],
                "track_id": tid,
                "jenis": jenis_kenderaan,
                "kabel": "Tiada",
                "no_plat": plat_rekod,
                "durasi": durasi,
                "status": "Pelanggaran",
            })

            frame_bytes = render_cctv_frame(bays, st.session_state.selected_cam, st.session_state.grace_limit, now_str)
            plate_bytes = render_plate_crop(sim_plate if not blur_ocr else plat_rekod, is_blur=blur_ocr)

            plg_id = f"PLG-2026-{st.session_state.violation_counter:03d}"
            st.session_state.violation_counter += 1

            st.session_state.logs.insert(0, {
                "id_pelanggaran": plg_id,
                "cap_masa": now_str,
                "kod_petak": bay_id,
                "kamera": f"{st.session_state.selected_cam} ({cam_info['jenis']})",
                "jenis_kesalahan": jenis_kesalahan,
                "nombor_plat": plat_rekod,
                "status_semakan_ocr": status_ocr,
                "status_tindakan": "Baharu",
                "disemak_oleh": "-",
                "imej_bukti": frame_bytes,
                "imej_plat": plate_bytes,
            })

            st.session_state.active_alert = (
                f"AMARAN PELANGGARAN [{plg_id}]: {jenis_kesalahan} dikesan di petak {bay_id} "
                f"(Track ID {tid} | No. Plat OCR: {plat_rekod} — {status_ocr}). "
                f"Gambar bukti penuh & potongan plat telah dirakam secara automatik."
            )
            st.rerun()

        if st.button("🔴 Simulasi Pencerobohan ICE (OCR Automatik)", use_container_width=True):
            trigger_violation(selected_bay, "ICE", "Pencerobohan ICE", durasi=1, blur_ocr=False)

        if st.button("🟠 Simulasi ICE-ing (Plat Kabur — Semakan Manual)", use_container_width=True):
            trigger_violation(selected_bay, "ICE", "Pencerobohan ICE", durasi=1, blur_ocr=True)

        if st.button("🟡 Simulasi EV Masuk (Tiada Kabel — Grace Period)", use_container_width=True):
            tid = f"#{st.session_state.track_counter}"
            st.session_state.track_counter += 1
            bays[selected_bay].update({
                "zon": CAMERA_OPTIONS[st.session_state.selected_cam]["zon"],
                "track_id": tid,
                "jenis": "EV",
                "kabel": "Tiada",
                "no_plat": sim_plate or "EVK 5510",
                "durasi": 2,
                "status": "Tempoh Penimbal",
            })
            st.session_state.active_alert = None
            st.rerun()

        if st.button("🚨 Tamatkan Tempoh Penimbal (Cetus Bay Hogging)", use_container_width=True):
            trigger_violation(selected_bay, "EV", "Bay Hogging", durasi=st.session_state.grace_limit + 1, blur_ocr=False)

        if st.button("🔵 Simulasi EV Patuh (Sahkan Pertindihan Kabel)", use_container_width=True):
            tid = bays[selected_bay]["track_id"]
            if tid == "-":
                tid = f"#{st.session_state.track_counter}"
                st.session_state.track_counter += 1
            bays[selected_bay].update({
                "zon": CAMERA_OPTIONS[st.session_state.selected_cam]["zon"],
                "track_id": tid,
                "jenis": "EV",
                "kabel": "Bersambung",
                "no_plat": sim_plate or "EVK 5510",
                "durasi": 12,
                "status": "Patuh",
            })
            st.session_state.active_alert = None
            st.rerun()

        if st.button("🟢 Kosongkan Petak (Kenderaan Keluar)", use_container_width=True):
            bays[selected_bay].update({
                "track_id": "-",
                "jenis": "-",
                "kabel": "-",
                "no_plat": "-",
                "durasi": 0,
                "status": "Tersedia",
            })
            if not any(b["status"] == "Pelanggaran" for b in bays.values()):
                st.session_state.active_alert = None
            st.rerun()

    with col_cam:
        cam_meta = CAMERA_OPTIONS[st.session_state.selected_cam]
        st.subheader(f"Suapan Video Beranotasi ({st.session_state.selected_cam} — {cam_meta['jenis']})")
        now_display = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        live_frame = render_cctv_frame(bays, st.session_state.selected_cam, st.session_state.grace_limit, now_display)
        st.image(
            live_frame,
            caption="Kotak ROI & Anotasi Masa Nyata YOLO (YOLOv7/YOLOv8) + ByteTrack + OCR",
            use_container_width=True,
        )
        st.markdown(
            "**Petunjuk Warna:** 🟢 Tersedia &nbsp;|&nbsp; 🔵 EV Patuh (Kabel Bersambung Disahkan) &nbsp;|&nbsp; "
            "🟡 Tempoh Penimbal (*Grace Period*) &nbsp;|&nbsp; 🔴 Pelanggaran (*ICE-ing / Bay Hogging*)"
        )

    st.markdown("### Jadual Status Semasa Petak EV")
    df_status = pd.DataFrame([
        {
            "Kod Petak": k,
            "Zon Lokasi": v["zon"],
            "Track ID": v["track_id"],
            "Jenis Kenderaan": v["jenis"],
            "Sambungan Kabel": v["kabel"],
            "No. Plat (OCR)": v["no_plat"],
            "Durasi (Minit)": v["durasi"],
            "Status Pematuhan": v["status"],
        }
        for k, v in bays.items()
    ])
    st.dataframe(df_status, use_container_width=True, hide_index=True)

# ==============================================================================
# SKRIN 3: URUS & LIHAT REKOD SEJARAH LOG & ANALITIK (UC5)
# ==============================================================================
else:
    st.title("Urus dan Lihat Rekod Sejarah Log")
    st.caption(
        "Carian mengikut nombor plat, semakan bukti bergambar dan potongan plat, "
        "suntingan manual OCR (human-in-the-loop), serta muat turun laporan."
    )

    logs = st.session_state.logs

    # Bar Carian & Penapis
    f1, f2, f3, f4 = st.columns([1.6, 1.1, 1.1, 1.2])
    carian = f1.text_input("Cari No. Plat / ID Pelanggaran / Petak", placeholder="Contoh: VMA 2048 atau EV-02").strip().upper()
    tapis_jenis = f2.selectbox("Kategori Kesalahan", ["Semua", "Pencerobohan ICE", "Bay Hogging"])
    tapis_ocr = f3.selectbox("Status Semakan OCR", ["Semua", "Automatik", "Perlu Semakan Manual", "Disunting Manual"])
    tapis_tindakan = f4.selectbox("Status Tindakan", ["Semua", "Baharu", "Dalam Tindakan", "Selesai"])

    filtered_logs = []
    for item in logs:
        if carian and (
            carian not in item["nombor_plat"].upper()
            and carian not in item["id_pelanggaran"].upper()
            and carian not in item["kod_petak"].upper()
        ):
            continue
        if tapis_jenis != "Semua" and item["jenis_kesalahan"] != tapis_jenis:
            continue
        if tapis_ocr != "Semua" and item["status_semakan_ocr"] != tapis_ocr:
            continue
        if tapis_tindakan != "Semua" and item["status_tindakan"] != tapis_tindakan:
            continue
        filtered_logs.append(item)

    if not filtered_logs:
        st.info("Tiada Rekod Kesalahan yang sepadan dengan kriteria carian.")
    else:
        df_logs = pd.DataFrame([
            {
                "ID Pelanggaran": r["id_pelanggaran"],
                "Cap Masa": r["cap_masa"],
                "Kod Petak": r["kod_petak"],
                "Sumber Kamera": r["kamera"],
                "Jenis Kesalahan": r["jenis_kesalahan"],
                "No. Plat (OCR)": r["nombor_plat"],
                "Status Semakan OCR": r["status_semakan_ocr"],
                "Status Tindakan": r["status_tindakan"],
                "Disemak Oleh": r["disemak_oleh"],
            }
            for r in filtered_logs
        ])

        st.dataframe(df_logs, use_container_width=True, hide_index=True)

        csv_bytes = df_logs.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Muat Turun Laporan Rekod Pelanggaran (CSV)",
            data=csv_bytes,
            file_name="smartcharge_rekod_pelanggaran.csv",
            mime="text/csv",
        )

        st.markdown("---")
        col_ev, col_stat = st.columns([1.65, 1.0], gap="large")

        with col_ev:
            st.subheader("Semakan Gambar Bukti & Suntingan Manual OCR")
            selected_id = st.selectbox(
                "Pilih ID Pelanggaran untuk paparan bukti:",
                options=[r["id_pelanggaran"] for r in filtered_logs],
            )
            rec = next(r for r in logs if r["id_pelanggaran"] == selected_id)

            st.image(
                rec["imej_bukti"],
                caption=f"{rec['id_pelanggaran']} | {rec['jenis_kesalahan']} | {rec['cap_masa']} | {rec['kamera']}",
                use_container_width=True,
            )

            p_col1, p_col2 = st.columns([1.15, 1.25], gap="medium")
            with p_col1:
                st.markdown("**Imej Potongan Nombor Plat**")
                st.image(rec["imej_plat"], use_container_width=True)
                st.caption(f"Status OCR semasa: **{rec['status_semakan_ocr']}**")

            with p_col2:
                st.markdown("**Suntingan Manual OCR & Status Tindakan**")
                with st.form(f"edit_form_{selected_id}"):
                    new_plate = st.text_input("Nombor Plat Kenderaan", value=rec["nombor_plat"]).upper().strip()
                    status_opts = ["Baharu", "Dalam Tindakan", "Selesai"]
                    new_status = st.selectbox(
                        "Kemas Kini Status Tindakan",
                        options=status_opts,
                        index=status_opts.index(rec["status_tindakan"]),
                    )
                    save_btn = st.form_submit_button("Simpan Kemas Kini", type="primary", use_container_width=True)

                if save_btn:
                    if new_plate != rec["nombor_plat"] or rec["status_semakan_ocr"] == "Perlu Semakan Manual":
                        rec["nombor_plat"] = new_plate
                        rec["status_semakan_ocr"] = "Disunting Manual"
                        rec["imej_plat"] = render_plate_crop(new_plate, is_blur=False)
                    rec["status_tindakan"] = new_status
                    rec["disemak_oleh"] = st.session_state.current_user["nama_penuh"]
                    st.success(f"Rekod {selected_id} telah dikemas kini (No. Plat: {new_plate}, Status: {new_status}).")
                    st.rerun()

        with col_stat:
            st.subheader("Statistik Ringkas Pelanggaran")
            df_all = pd.DataFrame(logs)
            counts = df_all["jenis_kesalahan"].value_counts()
            st.bar_chart(counts)

            s1, s2 = st.columns(2)
            s1.metric("Jumlah Insiden", len(logs))
            need_review = sum(1 for r in logs if r["status_semakan_ocr"] == "Perlu Semakan Manual")
            s2.metric("Perlu Semakan OCR", need_review)
