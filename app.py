import hashlib
import io
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st
from PIL import Image, ImageDraw, ImageFont

# ==============================================================================
# KONFIGURASI HALAMAN
# ==============================================================================
st.set_page_config(
    page_title="SmartCharge | Papan Pemuka Penguatkuasaan EV",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ==============================================================================
# DATA AKAUN BERDAFTAR (TIADA PENDAFTARAN TERBUKA - SELARI BAB 3 JADUAL 3.2)
# ==============================================================================
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


REGISTERED_USERS = {
    "admin01": {
        "nama_penuh": "Maira Fareeha (Pentadbir Fasiliti)",
        "peranan": "Pentadbir",
        "kata_laluan_hash": hash_password("smartcharge123"),
        "status_aktif": True,
    },
    "pengawal01": {
        "nama_penuh": "Encik Hakim (Pengawal Keselamatan)",
        "peranan": "Pengawal Keselamatan",
        "kata_laluan_hash": hash_password("guard123"),
        "status_aktif": True,
    },
}

# Kod Warna Seragam Merentas Bab 1 - Bab 4
STATUS_CONFIG = {
    "Tersedia": {"hex": "#22C55E", "rgb": (34, 197, 94), "label": "TERSEDIA"},
    "Patuh": {"hex": "#3B82F6", "rgb": (59, 130, 246), "label": "EV PATUH (MENGECAS)"},
    "Tempoh Penimbal": {
        "hex": "#F59E0B",
        "rgb": (245, 158, 11),
        "label": "TEMPOH PENIMBAL",
    },
    "Pelanggaran": {
        "hex": "#EF4444",
        "rgb": (239, 68, 68),
        "label": "PELANGGARAN",
    },
}


def load_font(size: int = 14):
    """Memuatkan fon lalai Pillow dengan saiz boleh laras (serasi merentas OS)."""
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


# ==============================================================================
# FUNGSI PENJANAAN IMEJ SUAPAN CCTV BERANOTASI (SIMULASI YOLOv8 + BYTETRACK)
# ==============================================================================
def render_cctv_frame(bays: dict, grace_limit_min: int, highlight_bay: str = None) -> bytes:
    """Menjana bingkai CCTV beranotasi kotak ROI, bounding box YOLOv8, dan Track ID ByteTrack."""
    width, height = 1040, 520
    img = Image.new("RGB", (width, height), color=(24, 28, 36))
    draw = ImageDraw.Draw(img)

    font_sm = load_font(12)
    font_md = load_font(14)
    font_lg = load_font(16)

    # Bar header CCTV
    draw.rectangle([0, 0, width, 46], fill=(15, 23, 42))
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    draw.ellipse([16, 17, 28, 29], fill=(239, 68, 68))
    draw.text(
        (36, 14),
        f"LIVE  |  CAM-01: ZON A - ARAS B1 (PETAK EV)  |  YOLOv8 + ByteTrack  |  {now_str}",
        fill=(226, 232, 240),
        font=font_md,
    )

    # Laluan jalan di bahagian bawah
    draw.rectangle([0, 430, width, height], fill=(38, 43, 54))
    for x in range(25, width, 85):
        draw.rectangle([x, 466, x + 46, 474], fill=(148, 163, 184))
    draw.text(
        (20, 490),
        "LALUAN KENDERAAN UTAMA - ARAH KELUAR ->",
        fill=(203, 213, 225),
        font=font_sm,
    )

    # Lukis 4 petak EV (EV-01 hingga EV-04)
    bay_codes = ["EV-01", "EV-02", "EV-03", "EV-04"]
    bay_w = 225
    gap = 25
    start_x = 32
    top_y = 82
    bottom_y = 410

    for idx, code in enumerate(bay_codes):
        bay = bays[code]
        x1 = start_x + idx * (bay_w + gap)
        x2 = x1 + bay_w
        status = bay["status"]
        color_rgb = STATUS_CONFIG[status]["rgb"]

        # Latar belakang petak & garisan ROI
        fill_bg = (30, 41, 59) if highlight_bay != code else (62, 24, 34)
        draw.rectangle([x1, top_y, x2, bottom_y], fill=fill_bg, outline=color_rgb, width=4)

        # Unit pengecas EV di bahagian atas petak
        cx1, cx2 = x1 + 74, x2 - 74
        draw.rectangle(
            [cx1, top_y + 10, cx2, top_y + 42],
            fill=(51, 65, 85),
            outline=(148, 163, 184),
            width=2,
        )
        draw.text((cx1 + 14, top_y + 18), f"EV {code[-2:]}", fill=(248, 250, 252), font=font_md)

        # Label ROI di bucu atas petak
        draw.rectangle([x1, top_y - 24, x1 + 108, top_y], fill=color_rgb)
        draw.text((x1 + 10, top_y - 20), f"ROI: {code}", fill=(15, 23, 42), font=font_md)

        if bay["kenderaan"] is None:
            # Petak kosong
            draw.text((x1 + 66, top_y + 150), "PETAK EV", fill=(100, 116, 139), font=font_lg)
            draw.text((x1 + 64, top_y + 178), "TERSEDIA", fill=color_rgb, font=font_lg)
        else:
            # Lukis kenderaan (pandangan atas)
            vx1, vy1 = x1 + 38, top_y + 88
            vx2, vy2 = x2 - 38, bottom_y - 46
            car_color = (56, 189, 248) if bay["kenderaan"] == "EV" else (148, 163, 184)
            draw.rounded_rectangle(
                [vx1, vy1, vx2, vy2],
                radius=16,
                fill=car_color,
                outline=(241, 245, 249),
                width=2,
            )

            # Cermin depan & belakang kereta
            draw.rectangle([vx1 + 16, vy1 + 30, vx2 - 16, vy1 + 66], fill=(30, 41, 59))
            draw.rectangle([vx1 + 18, vy2 - 56, vx2 - 18, vy2 - 26], fill=(30, 41, 59))

            # Jalur hijau JPJePlate jika EV
            if bay["kenderaan"] == "EV":
                draw.rectangle([vx1 + 42, vy1 - 4, vx2 - 42, vy1 + 4], fill=(34, 197, 94))

            # Kabel pengecas jika bersambung
            if bay["kabel"]:
                draw.line(
                    [(cx1 + 38, top_y + 42), (vx1 + 42, top_y + 66), (vx1 + 56, vy1 + 5)],
                    fill=(34, 211, 238),
                    width=5,
                )
                draw.ellipse([vx1 + 50, vy1 - 1, vx1 + 62, vy1 + 11], fill=(34, 211, 238))

            # Kotak sempadan YOLO (Bounding Box)
            bx1, by1, bx2, by2 = vx1 - 10, vy1 - 10, vx2 + 10, vy2 + 10
            draw.rectangle([bx1, by1, bx2, by2], outline=color_rgb, width=3)

            # Label YOLOv8 + ByteTrack ID
            conf = bay["keyakinan"]
            tid = bay["track_id"]
            label_text = f"ID#{tid} {bay['kenderaan']} {conf:.2f}"
            draw.rectangle([bx1, by1 - 24, bx2, by1], fill=color_rgb)
            draw.text((bx1 + 8, by1 - 20), label_text, fill=(15, 23, 42), font=font_sm)

            # Paparan status kabel & durasi di bawah kotak
            kabel_txt = "Kabel: YA" if bay["kabel"] else "Kabel: TIADA"
            durasi_txt = f"Masa: {bay['durasi_min']}m"
            if status == "Tempoh Penimbal":
                durasi_txt += f"/{grace_limit_min}m"
            draw.rectangle([x1 + 8, bottom_y - 32, x2 - 8, bottom_y - 6], fill=(15, 23, 42))
            draw.text(
                (x1 + 16, bottom_y - 26),
                f"{kabel_txt} | {durasi_txt}",
                fill=(248, 250, 252),
                font=font_sm,
            )

            # Cop amaran jika melanggar peraturan
            if status == "Pelanggaran":
                draw.rectangle([x1 + 16, top_y + 170, x2 - 16, top_y + 210], fill=(220, 38, 38))
                reason_short = "ICE-ING!" if bay["kenderaan"] == "ICE" else "BAY HOGGING!"
                text_x = x1 + 68 if bay["kenderaan"] == "ICE" else x1 + 48
                draw.text((text_x, top_y + 181), reason_short, fill=(255, 255, 255), font=font_lg)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ==============================================================================
# INISIALISASI KEADAAN SESI (SIMULASI PANGKALAN DATA POSTGRESQL)
# ==============================================================================
def init_state():
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
        st.session_state.current_user = None

    if "grace_limit_min" not in st.session_state:
        st.session_state.grace_limit_min = 5

    if "bays" not in st.session_state:
        st.session_state.bays = {
            "EV-01": {
                "zon": "Zon A - Aras B1",
                "status": "Patuh",
                "kenderaan": "EV",
                "kabel": True,
                "track_id": 101,
                "keyakinan": 0.96,
                "durasi_min": 24,
                "kesalahan": None,
            },
            "EV-02": {
                "zon": "Zon A - Aras B1",
                "status": "Tersedia",
                "kenderaan": None,
                "kabel": False,
                "track_id": None,
                "keyakinan": 0.0,
                "durasi_min": 0,
                "kesalahan": None,
            },
            "EV-03": {
                "zon": "Zon A - Aras B1",
                "status": "Tempoh Penimbal",
                "kenderaan": "EV",
                "kabel": False,
                "track_id": 104,
                "keyakinan": 0.93,
                "durasi_min": 3,
                "kesalahan": None,
            },
            "EV-04": {
                "zon": "Zon A - Aras B1",
                "status": "Tersedia",
                "kenderaan": None,
                "kabel": False,
                "track_id": None,
                "keyakinan": 0.0,
                "durasi_min": 0,
                "kesalahan": None,
            },
        }

    if "next_track_id" not in st.session_state:
        st.session_state.next_track_id = 105

    if "violation_logs" not in st.session_state:
        sample_bays_ice = {
            **st.session_state.bays,
            "EV-02": {
                "zon": "Zon A - Aras B1",
                "status": "Pelanggaran",
                "kenderaan": "ICE",
                "kabel": False,
                "track_id": 92,
                "keyakinan": 0.94,
                "durasi_min": 2,
                "kesalahan": "Pencerobohan ICE",
            },
        }
        sample_bays_hog = {
            **st.session_state.bays,
            "EV-04": {
                "zon": "Zon A - Aras B1",
                "status": "Pelanggaran",
                "kenderaan": "EV",
                "kabel": False,
                "track_id": 97,
                "keyakinan": 0.95,
                "durasi_min": 11,
                "kesalahan": "Bay Hogging",
            },
        }
        now = datetime.now()
        st.session_state.violation_logs = [
            {
                "id_pelanggaran": "PLG-2026-001",
                "kod_petak": "EV-02",
                "zon": "Zon A - Aras B1",
                "track_id": 92,
                "jenis_kesalahan": "Pencerobohan ICE",
                "cap_masa": (now - timedelta(hours=3, minutes=15)).strftime("%Y-%m-%d %H:%M:%S"),
                "status_tindakan": "Selesai",
                "imej_bytes": render_cctv_frame(sample_bays_ice, 5, highlight_bay="EV-02"),
            },
            {
                "id_pelanggaran": "PLG-2026-002",
                "kod_petak": "EV-04",
                "zon": "Zon A - Aras B1",
                "track_id": 97,
                "jenis_kesalahan": "Bay Hogging",
                "cap_masa": (now - timedelta(hours=1, minutes=20)).strftime("%Y-%m-%d %H:%M:%S"),
                "status_tindakan": "Dalam Tindakan",
                "imej_bytes": render_cctv_frame(sample_bays_hog, 5, highlight_bay="EV-04"),
            },
        ]

    if "latest_alert" not in st.session_state:
        st.session_state.latest_alert = None


def log_violation_automatically(bay_code: str, violation_type: str, track_id: int):
    """UC4: Menangkap tangkap layar bingkai semasa dan merekodkan ke jadual log secara automatik."""
    new_num = len(st.session_state.violation_logs) + 1
    log_id = f"PLG-2026-{new_num:03d}"
    img_bytes = render_cctv_frame(
        st.session_state.bays,
        st.session_state.grace_limit_min,
        highlight_bay=bay_code,
    )
    record = {
        "id_pelanggaran": log_id,
        "kod_petak": bay_code,
        "zon": st.session_state.bays[bay_code]["zon"],
        "track_id": track_id,
        "jenis_kesalahan": violation_type,
        "cap_masa": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status_tindakan": "Baharu",
        "imej_bytes": img_bytes,
    }
    st.session_state.violation_logs.insert(0, record)
    st.session_state.latest_alert = (
        f"AMARAN PELANGGARAN [{log_id}]: {violation_type} dikesan di petak {bay_code} "
        f"(Track ID #{track_id}). Gambar bukti telah dirakam secara automatik."
    )


# ==============================================================================
# SKRIN 1: LOG MASUK SISTEM (UC1 / KF1)
# ==============================================================================
def render_login_page():
    st.markdown("<br>", unsafe_allow_html=True)
    col_l, col_c, col_r = st.columns([1, 1.3, 1])

    with col_c:
        st.markdown(
            """
            <div style="text-align:center; padding: 1.5rem 0 1rem 0;">
                <h1 style="margin-bottom:0.2rem;">⚡ SmartCharge</h1>
                <p style="color:#64748B; font-size:1rem;">
                    Sistem Penguatkuasaan & Pengurusan Pintar Petak Pengecasan EV
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            st.subheader("Log Masuk Staf")
            st.caption("Capaian terhad kepada akaun individu yang didaftarkan oleh pihak pengurusan.")

            with st.form("login_form"):
                username = st.text_input("ID Pengguna", placeholder="Contoh: admin01 atau pengawal01")
                password = st.text_input("Kata Laluan", type="password", placeholder="Masukkan kata laluan")
                submitted = st.form_submit_button("Log Masuk", type="primary", use_container_width=True)

                if submitted:
                    user = REGISTERED_USERS.get(username.strip())
                    if user and user["status_aktif"] and user["kata_laluan_hash"] == hash_password(password):
                        st.session_state.logged_in = True
                        st.session_state.current_user = {
                            "id": username.strip(),
                            "nama_penuh": user["nama_penuh"],
                            "peranan": user["peranan"],
                        }
                        st.rerun()
                    else:
                        st.error("ID pengguna atau kata laluan tidak sah. Sila cuba lagi.")

        with st.expander("Maklumat Akaun Demo (Untuk Penilaian Penyelia)"):
            st.markdown(
                """
                - **Pentadbir:** ID `admin01` | Kata Laluan `smartcharge123`
                - **Pengawal Keselamatan:** ID `pengawal01` | Kata Laluan `guard123`
                """
            )


# ==============================================================================
# SKRIN 2: PEMANTAUAN LANGSUNG PETAK EV (UC2, UC3, UC4 / KF2-KF4)
# ==============================================================================
def render_live_monitoring():
    st.title("Pemantauan Langsung Petak EV")
    st.caption("Integrasi Pengesanan Objek YOLOv8, Penjejakan ByteTrack & Penguatkuasaan Tempoh Penimbal")

    # Paparan Amaran Visual Merah (UC3)
    active_violations = [
        (code, info) for code, info in st.session_state.bays.items() if info["status"] == "Pelanggaran"
    ]
    if st.session_state.latest_alert:
        st.error(f"🚨 {st.session_state.latest_alert}")
    elif active_violations:
        codes = ", ".join([c for c, _ in active_violations])
        st.error(f"🚨 AMARAN AKTIF: Pelanggaran dikesan di petak {codes}. Sila ambil tindakan segera.")

    # Kad KPI Ringkasan Masa Nyata
    statuses = [b["status"] for b in st.session_state.bays.values()]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Jumlah Petak EV", len(statuses))
    c2.metric("🟢 Tersedia", statuses.count("Tersedia"))
    c3.metric("🔵 Patuh (Mengecas)", statuses.count("Patuh"))
    c4.metric("🟡 Tempoh Penimbal", statuses.count("Tempoh Penimbal"))
    c5.metric("🔴 Pelanggaran Aktif", statuses.count("Pelanggaran"))

    st.divider()

    # Susun atur utama: Suapan Video CCTV (kiri) + Panel Kawalan Simulasi (kanan)
    col_feed, col_ctrl = st.columns([2.2, 1])

    with col_feed:
        st.subheader("Suapan Video CCTV Beranotasi (CAM-01)")
        frame_bytes = render_cctv_frame(st.session_state.bays, st.session_state.grace_limit_min)
        st.image(
            frame_bytes,
            use_container_width=True,
            caption="Kotak ROI & Anotasi Masa Nyata YOLOv8 + ByteTrack",
        )

        st.markdown(
            "**Petunjuk Warna:** 🟢 Tersedia &nbsp;|&nbsp; 🔵 EV Patuh (Kabel Bersambung) "
            "&nbsp;|&nbsp; 🟡 Tempoh Penimbal (*Grace Period*) &nbsp;|&nbsp; 🔴 Pelanggaran (*ICE-ing / Bay Hogging*)"
        )

    with col_ctrl:
        st.subheader("Panel Simulasi Pengesanan (Demo)")
        st.caption("Uji aliran pengesanan AI, tempoh penimbal & tangkap layar bukti automatik secara langsung.")

        selected_bay = st.selectbox("Pilih Petak EV", list(st.session_state.bays.keys()))
        st.session_state.grace_limit_min = st.slider(
            "Had Tempoh Penimbal (Minit)", min_value=5, max_value=10, value=st.session_state.grace_limit_min
        )

        st.markdown("**Cetuskan Senario pada Petak Dipilih:**")

        if st.button("🔴 Simulasi Pencerobohan ICE (ICE-ing)", use_container_width=True):
            tid = st.session_state.next_track_id
            st.session_state.next_track_id += 1
            st.session_state.bays[selected_bay].update(
                {
                    "status": "Pelanggaran",
                    "kenderaan": "ICE",
                    "kabel": False,
                    "track_id": tid,
                    "keyakinan": 0.95,
                    "durasi_min": 1,
                    "kesalahan": "Pencerobohan ICE",
                }
            )
            log_violation_automatically(selected_bay, "Pencerobohan ICE", tid)
            st.rerun()

        if st.button("🟡 Simulasi EV Masuk (Tiada Kabel - Grace Period)", use_container_width=True):
            tid = st.session_state.next_track_id
            st.session_state.next_track_id += 1
            st.session_state.bays[selected_bay].update(
                {
                    "status": "Tempoh Penimbal",
                    "kenderaan": "EV",
                    "kabel": False,
                    "track_id": tid,
                    "keyakinan": 0.94,
                    "durasi_min": 2,
                    "kesalahan": None,
                }
            )
            st.session_state.latest_alert = None
            st.rerun()

        if st.button("🚨 Tamatkan Tempoh Penimbal (Cetus Bay Hogging)", use_container_width=True):
            bay = st.session_state.bays[selected_bay]
            tid = bay["track_id"] or st.session_state.next_track_id
            if bay["track_id"] is None:
                st.session_state.next_track_id += 1
            st.session_state.bays[selected_bay].update(
                {
                    "status": "Pelanggaran",
                    "kenderaan": "EV",
                    "kabel": False,
                    "track_id": tid,
                    "keyakinan": 0.96,
                    "durasi_min": st.session_state.grace_limit_min + 1,
                    "kesalahan": "Bay Hogging",
                }
            )
            log_violation_automatically(selected_bay, "Bay Hogging", tid)
            st.rerun()

        if st.button("🔵 Simulasi EV Patuh (Sambung Kabel)", use_container_width=True):
            bay = st.session_state.bays[selected_bay]
            tid = bay["track_id"] or st.session_state.next_track_id
            if bay["track_id"] is None:
                st.session_state.next_track_id += 1
            st.session_state.bays[selected_bay].update(
                {
                    "status": "Patuh",
                    "kenderaan": "EV",
                    "kabel": True,
                    "track_id": tid,
                    "keyakinan": 0.97,
                    "durasi_min": 10,
                    "kesalahan": None,
                }
            )
            st.session_state.latest_alert = None
            st.rerun()

        if st.button("🟢 Kosongkan Petak (Kenderaan Keluar)", use_container_width=True):
            st.session_state.bays[selected_bay].update(
                {
                    "status": "Tersedia",
                    "kenderaan": None,
                    "kabel": False,
                    "track_id": None,
                    "keyakinan": 0.0,
                    "durasi_min": 0,
                    "kesalahan": None,
                }
            )
            st.session_state.latest_alert = None
            st.rerun()

    # Jadual Status Langsung Petak
    st.subheader("Jadual Status Semasa Petak EV")
    rows = []
    for code, b in st.session_state.bays.items():
        rows.append(
            {
                "Kod Petak": code,
                "Zon Lokasi": b["zon"],
                "Track ID": f"#{b['track_id']}" if b["track_id"] else "-",
                "Jenis Kenderaan": b["kenderaan"] or "-",
                "Sambungan Kabel": "Bersambung" if b["kabel"] else ("Tiada" if b["kenderaan"] else "-"),
                "Durasi (Minit)": b["durasi_min"],
                "Status Pematuhan": b["status"],
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


# ==============================================================================
# SKRIN 3: REKOD SEJARAH LOG & BUKTI BERGAMBAR (UC5 / KF5)
# ==============================================================================
def render_history_logs():
    st.title("Rekod Sejarah Log & Bukti Kesalahan")
    st.caption("Senarai pelanggaran yang direkodkan secara automatik ke dalam pangkalan data PostgreSQL")

    logs = st.session_state.violation_logs
    if not logs:
        st.info("Tiada Rekod Kesalahan.")
        return

    # Bar Carian & Penapisan (KF5.2)
    f1, f2, f3 = st.columns([1.2, 1, 1])
    search_q = f1.text_input("Cari ID Pelanggaran atau Kod Petak", placeholder="Contoh: EV-02 atau PLG-2026")
    filter_type = f2.selectbox("Tapis Jenis Kesalahan", ["Semua", "Pencerobohan ICE", "Bay Hogging"])
    filter_status = f3.selectbox("Tapis Status Tindakan", ["Semua", "Baharu", "Dalam Tindakan", "Selesai"])

    filtered = []
    for item in logs:
        if search_q and (
            search_q.lower() not in item["id_pelanggaran"].lower()
            and search_q.lower() not in item["kod_petak"].lower()
        ):
            continue
        if filter_type != "Semua" and item["jenis_kesalahan"] != filter_type:
            continue
        if filter_status != "Semua" and item["status_tindakan"] != filter_status:
            continue
        filtered.append(item)

    if not filtered:
        st.warning("Tiada rekod pelanggaran yang sepadan dengan kriteria carian.")
        return

    # Jadual Rekod & Muat Turun CSV
    df_display = pd.DataFrame(
        [
            {
                "ID Pelanggaran": x["id_pelanggaran"],
                "Kod Petak": x["kod_petak"],
                "Zon": x["zon"],
                "Track ID": f"#{x['track_id']}",
                "Jenis Kesalahan": x["jenis_kesalahan"],
                "Cap Masa": x["cap_masa"],
                "Status Tindakan": x["status_tindakan"],
            }
            for x in filtered
        ]
    )

    st.dataframe(df_display, use_container_width=True, hide_index=True)

    csv_data = df_display.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Muat Turun Laporan Log (CSV)",
        data=csv_data,
        file_name=f"smartcharge_log_pelanggaran_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
    )

    st.divider()

    # Paparan Bukti Bergambar & Kemas Kini Tindakan
    col_img, col_chart = st.columns([1.5, 1])

    with col_img:
        st.subheader("Semakan Gambar Bukti Kejadian")
        selected_id = st.selectbox(
            "Pilih ID Pelanggaran untuk paparan bukti:",
            [x["id_pelanggaran"] for x in filtered],
        )
        selected_rec = next(x for x in logs if x["id_pelanggaran"] == selected_id)

        st.image(
            selected_rec["imej_bytes"],
            use_container_width=True,
            caption=f"{selected_rec['id_pelanggaran']} | {selected_rec['jenis_kesalahan']} | {selected_rec['cap_masa']}",
        )

        col_s1, col_s2 = st.columns([1.5, 1])
        new_status = col_s1.selectbox(
            "Kemas Kini Status Tindakan",
            ["Baharu", "Dalam Tindakan", "Selesai"],
            index=["Baharu", "Dalam Tindakan", "Selesai"].index(selected_rec["status_tindakan"]),
        )
        if col_s2.button("Simpan Status", use_container_width=True):
            selected_rec["status_tindakan"] = new_status
            st.success(f"Status {selected_id} dikemas kini kepada '{new_status}'.")
            st.rerun()

    with col_chart:
        st.subheader("Statistik Ringkas Pelanggaran")
        counts = pd.Series([x["jenis_kesalahan"] for x in logs]).value_counts()
        st.bar_chart(counts)
        st.metric("Jumlah Keseluruhan Insiden Direkodkan", len(logs))


# ==============================================================================
# NAVIGASI UTAMA & LOG KELUAR (UC6 / KF6)
# ==============================================================================
def main():
    init_state()

    if not st.session_state.logged_in:
        render_login_page()
        return

    with st.sidebar:
        st.markdown("## ⚡ SmartCharge")
        st.caption("Papan Pemuka Penguatkuasaan EV")
        st.divider()

        user = st.session_state.current_user
        st.markdown(f"**Pengguna:** {user['nama_penuh']}")
        st.markdown(f"**Peranan:** {user['peranan']}")
        st.divider()

        page = st.radio(
            "Menu Navigasi",
            ["Pemantauan Langsung", "Rekod Sejarah Log"],
            label_visibility="collapsed",
        )

        st.divider()
        if st.button("🚪 Log Keluar", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.current_user = None
            st.session_state.latest_alert = None
            st.rerun()

    if page == "Pemantauan Langsung":
        render_live_monitoring()
    else:
        render_history_logs()


if __name__ == "__main__":
    main()
