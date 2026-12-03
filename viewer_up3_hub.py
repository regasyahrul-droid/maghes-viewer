"""
MAGHES Validator Interactive Hub & Regional UP3 Pop-Up Selector
===============================================================
Menyediakan:
1. Halaman Pilihan Mode Validator (2 Kartu: Antrean Pengajuan vs Verifikasi Langsung QA/QC)
2. Pop-Up Modal (@st.dialog) Kotak-Kotak Wilayah UP3 lengkap dengan daftar ULP resmi,
   foto lanskap, keindahan alam/ikon daerah, serta karakteristik jaringan distribusi.
"""

import base64
import os
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UP3_IMG_DIR = os.path.join(BASE_DIR, "image", "up3")

UP3_PROFILES = {
    "cilacap_5221": {
        "code": "5221",
        "name": "UP3 CILACAP",
        "badge": "PESISIR SELATAN & OBVITNAS",
        "ulps": [
            "ULP.CILACAP KOTA", "ULP.MAJENANG", "ULP.GOMBONG",
            "ULP.KEBUMEN", "ULP.KROYA", "ULP.SIDAREJA",
        ],
        "landmark": "🏝️ Pantai Teluk Penyu · Pulau Nusakambangan · Benteng Pendem",
        "desc": (
            "Wilayah pesisir selatan Jawa Tengah yang berhadapan langsung dengan Samudra Hindia. "
            "Menopang kawasan objek vital nasional (kilang & industri semen) dengan tantangan "
            "korosi garam pantai serta bentang penyulang perbukitan selatan."
        ),
    },
    "purwokerto_5215": {
        "code": "5215",
        "name": "UP3 PURWOKERTO",
        "badge": "LERENG SLAMET – DIENG",
        "ulps": [
            "ULP.PURWOKERTO KOTA", "ULP.BANYUMAS", "ULP.PURBALINGGA",
            "ULP.BANJARNEGARA", "ULP.WONOSOBO", "ULP.AJIBARANG", "ULP.WANGON",
        ],
        "landmark": "⛰️ Gunung Slamet · Dataran Tinggi Dieng · Lembah Sungai Serayu",
        "desc": (
            "Bentang pegunungan vulkanik Gunung Slamet hingga dataran dingin Dieng–Wonosobo dan "
            "lembah Sungai Serayu. Memiliki curah hujan & kerapatan petir tinggi dengan jalur "
            "penyulang menanjak melintasi kontur pegunungan ekstrem."
        ),
    },
    "tegal_5216": {
        "code": "5216",
        "name": "UP3 TEGAL",
        "badge": "KORIDOR PANTURA BARAT",
        "ulps": [
            "ULP.TEGAL KOTA", "ULP.TEGAL TIMUR", "ULP.PEMALANG", "ULP.SLAWI",
            "ULP.BREBES", "ULP.BUMIAYU", "ULP.COMAL", "ULP.JATIBARANG",
            "ULP.BALAPULANG", "ULP.RANDUDONGKAL",
        ],
        "landmark": "🌊 Kawah Air Panas Guci · Waduk Cacaban · Pesisir Pantura Barat",
        "desc": (
            "Unit dengan 10 ULP dari arteri pesisir Pantura Barat hingga perbukitan selatan Bumiayu "
            "dan lereng utara Gunung Slamet. Melayani sentra industri logam, galangan kapal, serta "
            "sentra agrikultur bawang terbesar nasional."
        ),
    },
    "pekalongan_5220": {
        "code": "5220",
        "name": "UP3 PEKALONGAN",
        "badge": "KOTA BATIK & INDUSTRI UTARA",
        "ulps": [
            "ULP.PEKALONGAN KOTA", "ULP.BATANG", "ULP.KEDUNGWUNI",
            "ULP.WIRADESA", "ULP.GRINGSING",
        ],
        "landmark": "🎨 Pantai Pasir Kencana · Kebun Teh Pagilaran · Kota Kreatif Batik",
        "desc": (
            "Membentang dari pesisir Laut Jawa hingga koridor Alas Roban–Gringsing. Menyuplai "
            "ribuan sentra industri tekstil & batik kreatif, pelabuhan perikanan nusantara, "
            "hingga pertumbuhan beban besar Kawasan Industri Terpadu Batang (KITB)."
        ),
    },
    "semarang_5217": {
        "code": "5217",
        "name": "UP3 SEMARANG",
        "badge": "METROPOLITAN & IBU KOTA",
        "ulps": [
            "ULP.SEMARANG TENGAH", "ULP.SEMARANG BARAT", "ULP.SEMARANG TIMUR",
            "ULP.SEMARANG SELATAN", "ULP.KENDAL", "ULP.WELERI", "ULP.BOJA",
        ],
        "landmark": "🏛️ Lawang Sewu · Kota Lama · Pesisir Marina & Perbukitan Boja",
        "desc": (
            "Pusat pemerintahan dan ekonomi provinsi dari pesisir Tanjung Emas–Kendal–Weleri "
            "hingga perbukitan Semarang Selatan & Boja. Memiliki kepadatan beban tertinggi dengan "
            "integrasi jaringan kabel tanah (SKTM) metropolitan & kawasan industri."
        ),
    },
    "salatiga_5218": {
        "code": "5218",
        "name": "UP3 SALATIGA",
        "badge": "CEKUNGAN DANAU & PEGUNUNGAN",
        "ulps": [
            "ULP.SALATIGA KOTA", "ULP.AMBARAWA", "ULP.UNGARAN",
        ],
        "landmark": "🏞️ Danau Rawa Pening · Gunung Merbabu & Ungaran · Benteng Ambarawa",
        "desc": (
            "Dataran tinggi berhawa sejuk di kaki Gunung Merbabu, Telomoyo, dan Ungaran yang "
            "mengelilingi cekungan alami Rawa Pening. Jaringan distribusi melintasi sabuk hijau "
            "pegunungan serta koridor manufaktur strategis Ungaran–Ambarawa."
        ),
    },
    "magelang_5214": {
        "code": "5214",
        "name": "UP3 MAGELANG",
        "badge": "HERITAGE & CINCIN GUNUNG",
        "ulps": [
            "ULP.MAGELANG KOTA", "ULP.PURWOREJO", "ULP.KUTOARJO",
            "ULP.BOROBUDUR", "ULP.TEMANGGUNG", "ULP.PARAKAN", "ULP.TEGALREJO",
        ],
        "landmark": "🛕 Candi Borobudur · Lembah Sumbing–Sindoro · Perbukitan Menoreh",
        "desc": (
            "Lembah pusaka dunia yang dikelilingi gunung api (Merapi, Merbabu, Sumbing, Sindoro, "
            "Menoreh) dari Parakan–Temanggung hingga pesisir selatan Purworejo–Kutoarjo. Kawasan "
            "pariwisata super prioritas dengan medan jaringan pegunungan & perkebunan."
        ),
    },
    "kudus_5211": {
        "code": "5211",
        "name": "UP3 KUDUS",
        "badge": "MURIA, PANTURA TIMUR & CEPU",
        "ulps": [
            "ULP.KUDUS KOTA", "ULP.JEPARA", "ULP.BANGSRI", "ULP.PATI",
            "ULP.JUWANA", "ULP.REMBANG", "ULP.BLORA", "ULP.CEPU",
        ],
        "landmark": "🕌 Masjid Menara Kudus · Gunung Muria · Kepulauan Karimunjawa",
        "desc": (
            "Cakupan luas 8 ULP dari lereng Gunung Muria & Jepara hingga pesisir timur Juwana–Rembang "
            "dan blok migas Blora–Cepu. Menopang klaster industri manufaktur besar, ukir kayu ekspor, "
            "pelabuhan perikanan, serta sistem kelistrikan kepulauan."
        ),
    },
    "grobogan_5222": {
        "code": "5222",
        "name": "UP3 GROBOGAN",
        "badge": "LEMBAH KENDENG & DEMAK",
        "ulps": [
            "ULP.DEMAK", "ULP.TEGOWANU", "ULP.PURWODADI", "ULP.WIROSARI",
        ],
        "landmark": "🌋 Kawah Lumpur Bledug Kuwu · Waduk Kedung Ombo · Masjid Agung Demak",
        "desc": (
            "Hamparan lembah agraris di antara Pegunungan Kendeng dan Kapur Utara dari Wirosari–Purwodadi "
            "hingga pesisir Demak. Karakteristik tanah ekspansif kapur menuntut konstruksi tiang tangguh "
            "dengan penyulang panjang penyangga lumbung pangan."
        ),
    },
    "surakarta_5212": {
        "code": "5212",
        "name": "UP3 SURAKARTA",
        "badge": "JANTUNG SOLO RAYA & SRAGEN",
        "ulps": [
            "ULP.SURAKARTA KOTA", "ULP.MANAHAN", "ULP.KARTASURA",
            "ULP.PALUR", "ULP.SRAGEN", "ULP.SUMBERLAWANG",
        ],
        "landmark": "👑 Keraton Kasunanan · Aliran Bengawan Solo · Waduk Kedung Ombo Timur",
        "desc": (
            "Pusat budaya dan niaga Solo Raya dari Surakarta Kota, Manahan, Kartasura, hingga "
            "koridor industri Palur–Sragen–Sumberlawang. Beban komersial perkotaan padat berpadu "
            "dengan sabuk manufaktur tekstil sepanjang lembah Bengawan Solo."
        ),
    },
    "sukoharjo_5223": {
        "code": "5223",
        "name": "UP3 SUKOHARJO",
        "badge": "LAWUVIEW, SOLO BARU & KARST",
        "ulps": [
            "ULP.SUKOHARJO", "ULP.GROGOL", "ULP.WONOGIRI",
            "ULP.JATISRONO", "ULP.KARANGANYAR",
        ],
        "landmark": "🌅 Waduk Gajah Mungkur · Lereng Lawu Karanganyar · Karst Wonogiri",
        "desc": (
            "Membentang dari kawasan niaga padat Grogol (Solo Baru) & lereng sejuk Gunung Lawu "
            "(Karanganyar) hingga perbukitan karst selatan Wonogiri–Jatisrono. Memadukan beban "
            "industri tekstil besar dengan bentang penyulang perbukitan kapur."
        ),
    },
    "klaten_5219": {
        "code": "5219",
        "name": "UP3 KLATEN",
        "badge": "SERIBU UMBUL & KAKI MERAPI",
        "ulps": [
            "ULP.PEDAN", "ULP.DELANGGU", "ULP.BOYOLALI",
            "ULP.KLATEN KOTA", "ULP.TULUNG",
        ],
        "landmark": "💧 Candi Plaosan–Prambanan · Seribu Umbul · Lereng Merapi–Merbabu",
        "desc": (
            "Dataran subur kaya mata air jernih (umbul) di kaki kembar Gunung Merapi dan Merbabu "
            "meliputi Klaten hingga Boyolali. Melayani koridor strategis, sentra pengecoran logam, "
            "agribisnis susu Tulung–Boyolali, serta zona mitigasi vulkanik aktif."
        ),
    },
    "yogyakarta_5213": {
        "code": "5213",
        "name": "UP3 YOGYAKARTA",
        "badge": "KEISTIMEWAAN MERAPI – SELATAN",
        "ulps": [
            "ULP.KALASAN", "ULP.WATES", "ULP.BANTUL", "ULP.SEDAYU",
            "ULP.WONOSARI", "ULP.SLEMAN", "ULP.YOGYA KOTA",
        ],
        "landmark": "🏯 Tugu & Keraton Yogyakarta · Lereng Merapi Sleman · Karst Gunungkidul",
        "desc": (
            "Membentang dari lereng Merapi Sleman, pusat budaya & pendidikan Kota Yogyakarta, "
            "pesisir selatan Bantul–Wates (YIA), hingga perbukitan karst Wonosari."
        ),
    },
    "up2d_5226": {
        "code": "5226",
        "name": "UP2D JATENG & DIY",
        "badge": "SCADA & DISPATCH COMMAND",
        "ulps": [
            "DCC LINTAS SELURUH ULP UID JATENG & DIY",
        ],
        "landmark": "🛰️ Distribution Control Center (DCC) · Telemetri SCADA & Keypoint",
        "desc": (
            "Jantung kendali operasi sistem distribusi 20 kV PLN UID Jawa Tengah & DIY. Mengawasi "
            "manuver beban real-time, keandalan kubikel Gardu Induk, recloser, serta pemulihan "
            "gangguan otomatis (FLISR) lintas wilayah kerja UP3."
        ),
    },
}


@st.cache_data(show_spinner=False)
def get_up3_image_b64(schema_name: str) -> str:
    path = os.path.join(UP3_IMG_DIR, f"{schema_name}.jpg")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    return ""


def get_all_up3_schemas(users_db: dict = None) -> list:
    """Kembalikan seluruh 12 UP3 + UP2D yang terdaftar di sistem."""
    schemas_set = set(UP3_PROFILES.keys())
    for v in (users_db or {}).values():
        for s in v.get("schema", "").split(","):
            s = s.strip()
            if s and s != "master_jateng":
                schemas_set.add(s)
    ordered = sorted(s for s in schemas_set if not s.startswith("up2d"))
    ordered += sorted(s for s in schemas_set if s.startswith("up2d"))
    return ordered


def get_allowed_up3_schemas(role: str, assigned_schema: str, users_db: dict = None) -> list:
    if role == "admin" or assigned_schema.strip() in ("master_jateng", "all"):
        return get_all_up3_schemas(users_db)
    return [s.strip() for s in assigned_schema.split(",") if s.strip() and s.strip() != "master_jateng"]


def _profile_for(schema_name: str) -> dict:
    if schema_name in UP3_PROFILES:
        return UP3_PROFILES[schema_name]
    parts = schema_name.split("_")
    name = parts[0].upper()
    code = parts[1] if len(parts) > 1 else "UNIT"
    return {
        "code": code,
        "name": f"UP3 {name}",
        "badge": "WILAYAH DISTRIBUSI PLN",
        "ulps": [f"ULP.{name}"],
        "landmark": f"🌄 Bentang Alam & Jaringan Distribusi {name.title()}",
        "desc": f"Unit Pelaksana Pelayanan Pelanggan {name.title()} — PLN UID Jawa Tengah.",
    }


def format_ulp_pills_html(ulps: list, max_items: int = None) -> str:
    """Render daftar ULP sebagai deretan pill/chip rapi."""
    shown = ulps if not max_items else ulps[:max_items]
    extra = len(ulps) - len(shown)
    chips = "".join(f'<span class="ulp-chip">{u}</span>' for u in shown)
    if extra > 0:
        chips += f'<span class="ulp-chip ulp-chip-extra">+{extra} ULP</span>'
    return chips


def _render_up3_cards_grid(schemas_list: list, current_schema: str = None, key_prefix: str = "dlg", allowed_schemas: list = None):
    """Render grid kartu interaktif wilayah UP3 lengkap dengan foto, ULP, & karakteristik.
    Unit di luar allowed_schemas tetap tampil sebagai informasi tetapi tombol verifikasi terkunci."""
    st.markdown("""
    <style>
    .up3-card-box {
        position: relative;
        background: linear-gradient(160deg, rgba(13, 26, 46, 0.92), rgba(8, 17, 31, 0.96));
        border: 1px solid rgba(56, 189, 248, 0.22);
        border-radius: 16px;
        overflow: hidden;
        margin-bottom: 0.45rem;
        box-shadow: 0 10px 28px rgba(0, 0, 0, 0.38);
        transition: all 0.25s ease;
    }
    .up3-card-box.active-up3 {
        border: 1.5px solid #34D399;
        box-shadow: 0 0 26px rgba(16, 185, 129, 0.28), 0 10px 28px rgba(0, 0, 0, 0.45);
    }
    .up3-card-box.locked-up3 {
        opacity: 0.68;
        border-color: rgba(148, 163, 184, 0.16);
        filter: saturate(0.75);
    }
    .up3-card-box.locked-up3:hover {
        opacity: 0.88;
        transform: none;
        border-color: rgba(148, 163, 184, 0.30);
        box-shadow: 0 10px 24px rgba(0, 0, 0, 0.35);
    }
    .up3-card-box:hover {
        transform: translateY(-3px);
        border-color: rgba(56, 189, 248, 0.58);
        box-shadow: 0 16px 36px rgba(14, 165, 233, 0.22);
    }
    .up3-banner {
        position: relative;
        height: 138px;
        background-size: cover;
        background-position: center;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        padding: 0.65rem 0.85rem;
        border-bottom: 1px solid rgba(56, 189, 248, 0.18);
    }
    .up3-top-badges {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
    }
    .up3-code-pill {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.64rem;
        font-weight: 700;
        padding: 0.16rem 0.52rem;
        border-radius: 99px;
        background: rgba(6, 13, 24, 0.80);
        backdrop-filter: blur(8px);
        border: 1px solid rgba(56, 189, 248, 0.42);
        color: #38BDF8;
        letter-spacing: 0.5px;
    }
    .up3-zone-pill {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.59rem;
        font-weight: 700;
        padding: 0.16rem 0.52rem;
        border-radius: 99px;
        background: rgba(16, 185, 129, 0.22);
        backdrop-filter: blur(8px);
        border: 1px solid rgba(52, 211, 153, 0.42);
        color: #6EE7B7;
        letter-spacing: 0.4px;
    }
    .up3-banner-title {
        font-size: 1.15rem;
        font-weight: 800;
        color: #FFFFFF;
        letter-spacing: -0.2px;
        text-shadow: 0 2px 10px rgba(0, 0, 0, 0.88);
        line-height: 1.2;
    }
    .up3-body {
        padding: 0.78rem 0.88rem 0.85rem;
        min-height: 185px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .up3-landmark {
        font-size: 0.72rem;
        font-weight: 700;
        color: #34D399;
        background: rgba(16, 185, 129, 0.10);
        border: 1px solid rgba(16, 185, 129, 0.24);
        border-radius: 8px;
        padding: 0.32rem 0.52rem;
        margin-bottom: 0.45rem;
        line-height: 1.35;
    }
    .up3-ulp-wrap {
        margin-bottom: 0.48rem;
        line-height: 1.45;
    }
    .up3-desc {
        font-size: 0.74rem;
        color: #CBD5E1;
        line-height: 1.48;
        margin: 0;
    }
    </style>
    """, unsafe_allow_html=True)

    allowed_set = set(allowed_schemas) if allowed_schemas is not None else set(schemas_list)
    is_restricted = len(allowed_set) < len(schemas_list)
    # Tampilkan unit penugasan user paling atas, diikuti unit lainnya (terkunci)
    ordered_list = [s for s in schemas_list if s in allowed_set] + [s for s in schemas_list if s not in allowed_set]

    filtered = ordered_list
    if len(ordered_list) > 4:
        q_filter = st.text_input(
            "🔎 Cari Wilayah UP3 / Nama ULP / Landmark Alam",
            placeholder="Ketik mis. Cilacap, ULP.Majenang, Bumiayu, Cepu, Borobudur...",
            key=f"{key_prefix}_search_up3",
        ).strip().lower()
        if q_filter:
            filtered = [
                s for s in ordered_list
                if q_filter in s.lower()
                or q_filter in _profile_for(s)["name"].lower()
                or any(q_filter in u.lower() for u in _profile_for(s).get("ulps", []))
                or q_filter in _profile_for(s)["landmark"].lower()
                or q_filter in _profile_for(s)["desc"].lower()
            ]

    if not filtered:
        st.info("Tidak ada wilayah UP3 / ULP yang cocok dengan kata kunci pencarian.")
        return

    n_cols = 3 if len(filtered) >= 3 else max(1, len(filtered))
    for row_start in range(0, len(filtered), n_cols):
        row_items = filtered[row_start: row_start + n_cols]
        cols = st.columns(n_cols, gap="medium")
        for idx, schema in enumerate(row_items):
            prof = _profile_for(schema)
            ulps = prof.get("ulps", [])
            ulp_count_lbl = f"{len(ulps)} ULP" if not schema.startswith("up2d") else "DCC"
            ulp_chips = format_ulp_pills_html(ulps)
            img_b64 = get_up3_image_b64(schema)
            bg_css = (
                f"background-image: url('data:image/jpeg;base64,{img_b64}');"
                if img_b64
                else "background: linear-gradient(135deg, #0C2340, #0EA5E9);"
            )
            is_allowed = (schema in allowed_set)
            is_curr = (schema == current_schema) and is_allowed
            card_cls = "active-up3" if is_curr else ("" if is_allowed else "locked-up3")
            top_right_pill = (
                '<span class="up3-zone-pill" style="background:rgba(16,185,129,0.28);color:#6EE7B7;">✅ UNIT PENUGASAN</span>'
                if (is_restricted and is_allowed)
                else (
                    '<span class="up3-zone-pill" style="background:rgba(100,116,139,0.35);border-color:rgba(148,163,184,0.40);color:#CBD5E1;">🔒 DI LUAR TUGAS</span>'
                    if not is_allowed
                    else f'<span class="up3-zone-pill">{prof["badge"]}</span>'
                )
            )
            with cols[idx]:
                st.markdown(f"""
                <div class="up3-card-box {card_cls}">
                    <div class="up3-banner" style="{bg_css}">
                        <div class="up3-top-badges">
                            <span class="up3-code-pill">KODE {prof['code']} · {ulp_count_lbl}</span>
                            {top_right_pill}
                        </div>
                        <div>
                            <div class="up3-banner-title">{prof['name']}</div>
                        </div>
                    </div>
                    <div class="up3-body">
                        <div>
                            <div class="up3-ulp-wrap">{ulp_chips}</div>
                            <div class="up3-landmark">{prof['landmark']}</div>
                            <p class="up3-desc">{prof['desc']}</p>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                if is_allowed:
                    btn_lbl = f"✅ Aktif: {prof['name']}" if is_curr else f"⚡ Pilih {prof['name']} →"
                    if st.button(
                        btn_lbl,
                        key=f"{key_prefix}_pick_{schema}",
                        use_container_width=True,
                        type="primary" if is_curr else "secondary",
                    ):
                        st.session_state["pub_next_schema"] = schema
                        st.session_state["pub_open_up3_modal"] = False
                        st.session_state["pub_next_view"] = "📋 Lihat Verifikasi"
                        st.rerun()
                else:
                    st.button(
                        "🔒 Akses Verifikasi Terkunci",
                        key=f"{key_prefix}_locked_{schema}",
                        use_container_width=True,
                        disabled=True,
                        help=f"{prof['name']} bukan termasuk wilayah penugasan akun Anda.",
                    )


@st.dialog("🗺️ Pilih Wilayah Kerja UP3 — PLN UID Jawa Tengah", width="large")
def open_up3_selector_dialog(schemas_list: list, current_schema: str = None, allowed_schemas: list = None):
    st.markdown("""
    <style>
    div[data-testid="stDialog"] div[role="dialog"] {
        width: min(1260px, 95vw) !important;
        max-width: 1260px !important;
        background: linear-gradient(160deg, rgba(7, 15, 28, 0.97), rgba(11, 24, 43, 0.98)) !important;
        border: 1px solid rgba(56, 189, 248, 0.35) !important;
        border-radius: 22px !important;
        box-shadow: 0 28px 80px rgba(0, 0, 0, 0.80), 0 0 45px rgba(14, 165, 233, 0.18) !important;
    }
    </style>
    """, unsafe_allow_html=True)
    if allowed_schemas is not None and len(allowed_schemas) < len(schemas_list):
        st.caption(
            f"Menampilkan seluruh {len(schemas_list)} wilayah UP3 UID Jateng. "
            f"Anda dapat memilih dan memverifikasi **{len(allowed_schemas)} unit penugasan** Anda (ditampilkan paling atas)."
        )
    else:
        st.caption(
            "Pilih kartu wilayah UP3 di bawah ini (lengkap dengan cakupan ULP & karakteristik jaringan) "
            "untuk membuka dashboard verifikasi QA/QC."
        )
    _render_up3_cards_grid(schemas_list, current_schema=current_schema, key_prefix="modal", allowed_schemas=allowed_schemas)


def render_up3_inline_gallery(schemas_list: list, current_schema: str = None, allowed_schemas: list = None):
    """Fallback galeri inline apabila pop-up ditutup sebelum memilih wilayah."""
    st.markdown("### 🗺️ Pilih Wilayah Kerja UP3")
    if allowed_schemas is not None and len(allowed_schemas) < len(schemas_list):
        st.caption(
            f"Menampilkan seluruh {len(schemas_list)} wilayah UP3. "
            f"Hanya **{len(allowed_schemas)} unit penugasan** Anda yang dapat dibuka untuk verifikasi."
        )
    else:
        st.caption("Klik salah satu kartu wilayah di bawah ini untuk masuk ke ruang kerja verifikasi UP3.")
    _render_up3_cards_grid(schemas_list, current_schema=current_schema, key_prefix="inline", allowed_schemas=allowed_schemas)


def render_up3_hero_banner(schema: str, logo_b64: str, subtitle: str = ""):
    """Hero Banner UP3 dengan foto landmark lokal, kode unit, dan pill ULP persis MAGHES Intranet."""
    prof = UP3_PROFILES.get(schema)
    header_logo = f'<img class="header-logo" src="data:image/png;base64,{logo_b64}">' if logo_b64 else ""
    if not prof:
        st.markdown(f"""
        <div class="header-bar">
            <div style="display:flex; align-items:center; gap:0.85rem;">
                {header_logo}
                <div>
                    <h1 style="margin:0; font-size:1.35rem; color:#F8FAFC;">🛠️ MAGHES — {schema.upper()}</h1>
                    <p style="margin:2px 0 0 0; font-size:0.78rem; color:#94A3B8;">{subtitle or "PLN UID JAWA TENGAH & DIY · PORTAL VERIFIKASI PUBLIK"}</p>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        return

    img_b64 = get_up3_image_b64(schema)
    thumb_html = (
        f'<img src="data:image/jpeg;base64,{img_b64}" '
        f'style="width:142px; height:84px; object-fit:cover; border-radius:12px; '
        f'border:1px solid rgba(56,189,248,0.35); box-shadow:0 6px 20px rgba(0,0,0,0.45); flex-shrink:0;">'
        if img_b64 else ""
    )
    ulps_html = format_ulp_pills_html(prof["ulps"])
    st.markdown(f"""
    <div class="header-bar" style="position:relative; overflow:hidden; padding:1.15rem 1.4rem;">
        <div style="position:absolute; top:0; left:0; right:0; height:3px; background:linear-gradient(90deg, #0EA5E9, #38BDF8, #10B981);"></div>
        <div style="display:flex; align-items:center; justify-content:space-between; gap:1rem; flex-wrap:wrap;">
            <div style="display:flex; align-items:center; gap:1rem; flex:1; min-width:260px;">
                {header_logo}
                <div>
                    <div style="display:flex; gap:0.45rem; flex-wrap:wrap; margin-bottom:0.35rem;">
                        <span class="cmd-pill green">● QA ENGINE READY</span>
                        <span class="cmd-pill">KODE {prof["code"]} · {len(prof["ulps"])} ULP</span>
                    </div>
                    <h1 style="margin:0; font-size:1.42rem; font-weight:800; color:#F8FAFC; letter-spacing:-0.2px;">
                        🛠️ {prof["name"]} — Engine Validasi Utilitas Terpadu
                    </h1>
                    <div style="display:flex; flex-wrap:wrap; gap:5px; margin-top:0.55rem;">{ulps_html}</div>
                </div>
            </div>
            {thumb_html}
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_public_mode_hub(logo_b64: str, allowed_schemas: list, has_remote_pilot: bool):
    """Halaman Pemilihan Mode 2-Kartu saat baru membuka MAGHES Publik (persis MAGHES Intranet)."""
    header_logo = f'<img class="header-logo" src="data:image/png;base64,{logo_b64}">' if logo_b64 else ""
    unit_badge = (
        f"{len(allowed_schemas)} WILAYAH UP3 AKTIF"
        if len(allowed_schemas) > 1
        else f"UNIT AKTIF: {UP3_PROFILES.get(allowed_schemas[0], {}).get('name', allowed_schemas[0].upper())}"
        if allowed_schemas else "MODE VIEWER"
    )
    st.markdown(f"""
    <div class="header-bar">
        <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:0.8rem;">
            <div style="display:flex; align-items:center;">
                {header_logo}
                <div class="title-section">
                    <h1>🛠️ MAGHES Validator — Pusat Kendali QA/QC Geospasial</h1>
                    <p>PORTAL PUBLIK PLN UID JATENG &amp; DIY  ·  PILIH MODE KERJA VALIDATOR</p>
                </div>
            </div>
            <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
                <span class="cmd-pill green">● QA ENGINE READY</span>
                <span class="cmd-pill">{unit_badge}</span>
            </div>
        </div>
    </div>

    <style>
    .val-hub-card {{
        position: relative;
        background: linear-gradient(155deg, rgba(14, 28, 50, 0.84), rgba(8, 17, 32, 0.92));
        backdrop-filter: blur(18px);
        border: 1px solid rgba(56, 189, 248, 0.24);
        border-radius: 20px;
        padding: 2rem 1.85rem 1.65rem;
        min-height: 265px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        box-shadow: 0 14px 38px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.06);
        transition: all 0.28s ease;
        margin-bottom: 0.75rem;
        overflow: hidden;
    }}
    .val-hub-card::before {{
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0; height: 3px;
        background: linear-gradient(90deg, #0EA5E9, #38BDF8, #10B981);
    }}
    .val-hub-card:hover {{
        transform: translateY(-4px);
        border-color: rgba(56, 189, 248, 0.58);
        box-shadow: 0 20px 46px rgba(14, 165, 233, 0.22);
    }}
    .val-hub-icon {{
        width: 56px; height: 56px;
        border-radius: 15px;
        display: flex; align-items: center; justify-content: center;
        font-size: 1.75rem;
        background: rgba(14, 165, 233, 0.15);
        border: 1px solid rgba(56, 189, 248, 0.34);
        box-shadow: 0 0 22px rgba(14, 165, 233, 0.18);
    }}
    .val-hub-code {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.70rem;
        font-weight: 700;
        color: #38BDF8;
        letter-spacing: 0.9px;
        background: rgba(14, 165, 233, 0.12);
        border: 1px solid rgba(56, 189, 248, 0.25);
        padding: 0.22rem 0.65rem;
        border-radius: 99px;
    }}
    .val-hub-title {{
        font-size: 1.38rem;
        font-weight: 800;
        color: #F8FAFC;
        margin: 1.05rem 0 0.5rem;
        letter-spacing: -0.2px;
    }}
    .val-hub-desc {{
        font-size: 0.88rem;
        color: #94A3B8;
        line-height: 1.65;
        margin: 0;
    }}
    .val-hub-tags {{
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 1.25rem;
        padding-top: 0.9rem;
        border-top: 1px solid rgba(148, 163, 184, 0.14);
    }}
    .val-hub-tag {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.67rem;
        color: #CBD5E1;
        background: rgba(15, 29, 50, 0.85);
        border: 1px solid rgba(148, 163, 184, 0.20);
        padding: 0.18rem 0.58rem;
        border-radius: 6px;
    }}
    </style>
    """, unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        if has_remote_pilot:
            st.markdown("""
            <div class="val-hub-card">
                <div>
                    <div style="display:flex; align-items:center; justify-content:space-between;">
                        <div class="val-hub-icon">🚀</div>
                        <span class="val-hub-code">MODE-01 // REMOTE QA ENGINE</span>
                    </div>
                    <div class="val-hub-title">Verifikasi Mandiri &amp; Pengajuan UP3</div>
                    <p class="val-hub-desc">
                        Ajukan izin verifikasi mandiri langsung dari tabel hasil upload QGIS Anda.
                        Begitu disetujui 1-klik lewat email oleh Tim UID, server intranet 10.4.2.6 otomatis
                        menghitung QA/QC dan menerbitkan rapornya secara real-time.
                    </p>
                </div>
                <div class="val-hub-tags">
                    <span class="val-hub-tag">⚡ Compute Intranet 10.4.2.6</span>
                    <span class="val-hub-tag">✉️ Approval 1-Klik Email UID</span>
                    <span class="val-hub-tag">📊 Live Progress Bar</span>
                </div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("🚀 Buka Verifikasi Mandiri →", key="pub_hub_btn_remote", type="primary", use_container_width=True):
                st.session_state["pub_next_view"] = "🚀 Verifikasi Mandiri"
                st.rerun()
        else:
            st.markdown("""
            <div class="val-hub-card">
                <div>
                    <div style="display:flex; align-items:center; justify-content:space-between;">
                        <div class="val-hub-icon">📨</div>
                        <span class="val-hub-code">MODE-01 // SUBMISSION QUEUE</span>
                    </div>
                    <div class="val-hub-title">Ajukan Verifikasi Bulanan UP3</div>
                    <p class="val-hub-desc">
                        Kirim berkas pengajuan verifikasi layer hasil unggahan QGIS bulanan ke antrean Tim UID,
                        pantau status pemeriksaan setiap layer, serta terima notifikasi email otomatis saat rapor siap.
                    </p>
                </div>
                <div class="val-hub-tags">
                    <span class="val-hub-tag">📋 Pengajuan Berkas Bulanan</span>
                    <span class="val-hub-tag">☁️ Terhubung ke Tim UID</span>
                    <span class="val-hub-tag">✉️ Notifikasi Otomatis</span>
                </div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("📨 Buka Pengajuan Verifikasi →", key="pub_hub_btn_submit", type="primary", use_container_width=True):
                st.session_state["pub_next_view"] = "📨 Ajukan Verifikasi"
                st.rerun()

    with c2:
        st.markdown(f"""
        <div class="val-hub-card">
            <div>
                <div style="display:flex; align-items:center; justify-content:space-between;">
                    <div class="val-hub-icon">🗺️</div>
                    <span class="val-hub-code">MODE-02 // QA/QC REPORT EXPLORER</span>
                </div>
                <div class="val-hub-title">Rapor Hasil Verifikasi &amp; Eksplorasi Wilayah UP3</div>
                <p class="val-hub-desc">
                    Jelajahi kartu wilayah kerja UP3 ({len(allowed_schemas)} unit penugasan aktif), lihat cakupan ULP &amp;
                    karakteristik jaringan daerah, serta periksa rapor QA/QC lengkap (Struktur, Atribut, Spasial, &amp; Error Log QGIS).
                </p>
            </div>
            <div class="val-hub-tags">
                <span class="val-hub-tag">🏝️ Galeri Pop-Up Wilayah UP3</span>
                <span class="val-hub-tag">📊 4 Scorecard Kesehatan Data</span>
                <span class="val-hub-tag">🗺️ Export CSV &amp; GeoJSON</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("🗺️ Pilih Wilayah UP3 & Lihat Rapor →", key="pub_hub_btn_verif", type="primary", use_container_width=True):
            st.session_state["pub_next_view"] = "📋 Lihat Verifikasi"
            st.session_state["pub_open_up3_modal"] = True
            st.rerun()

    with c3:
        st.markdown("""
        <div class="val-hub-card">
            <div>
                <div style="display:flex; align-items:center; justify-content:space-between;">
                    <div class="val-hub-icon">📊</div>
                    <span class="val-hub-code">MODE-03 // MONTHLY MONITOR</span>
                </div>
                <div class="val-hub-title">Monitoring Bulanan Upload &amp; Verifikasi</div>
                <p class="val-hub-desc">
                    Pantau secara transparan dan spesifik per bulan tabel mana yang sudah diupload di QGIS &amp;
                    sudah diverifikasi, sudah diupload tapi belum diverifikasi, maupun belum diupload se-Jateng.
                </p>
            </div>
            <div class="val-hub-tags">
                <span class="val-hub-tag">🗂️ Matriks 12 UP3 × Layer</span>
                <span class="val-hub-tag">📈 Grafik Progres Bulanan</span>
                <span class="val-hub-tag">⬇️ Export Rekap CSV</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("📊 Buka Monitoring Bulanan →", key="pub_hub_btn_monitor", type="primary", use_container_width=True):
            st.session_state["pub_next_view"] = "📊 Monitoring Bulanan"
            st.rerun()
