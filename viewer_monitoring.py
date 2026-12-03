"""Monthly Upload & Verification Monitoring Dashboard for MAGHES Public Viewer.

Shows transparently across all 12 UP3s (and filterable to a single UP3):
  - Which QGIS tables have been uploaded & verified (✅ + score %)
  - Which QGIS tables are already uploaded to 10.4.2.6 but NOT yet verified (🟡)
  - Which core monthly layers have NOT been uploaded yet (⬜)
"""
from __future__ import annotations

from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from sqlalchemy import text

from viewer_submissions import month_label, table_month
from viewer_up3_hub import UP3_PROFILES

WIB = ZoneInfo("Asia/Jakarta")

MONITOR_UP3_ORDER = [
    "cilacap_5221",
    "grobogan_5222",
    "klaten_5219",
    "kudus_5211",
    "magelang_5214",
    "pekalongan_5220",
    "purwokerto_5215",
    "salatiga_5218",
    "semarang_5217",
    "sukoharjo_5223",
    "surakarta_5212",
    "tegal_5216",
]

CORE_LAYER_GROUPS = [
    ("APP", {"pelanggan_app", "app", "pelanggan"}),
    ("STLTR / SR", {"stltr", "sr"}),
    ("JTM", {"jtm"}),
    ("JTR", {"jtr"}),
    ("TIANG", {"tiang", "tiangtm", "tiangtr"}),
    ("TRAFO", {"trafo"}),
    ("GARDU", {"gardu_distribusi", "blokgardu"}),
    ("LVCABLE", {"lvcable"}),
    ("PHBTR", {"phbtr"}),
    ("SWITCH", {"switching_manual", "switching_motorized", "double_switching", "switch"}),
]

PIC_VERIFIKATOR_BY_SCHEMA = {
    "cilacap_5221": "rega.syahrul",
    "purwokerto_5215": "rega.syahrul",
    "semarang_5217": "rega.syahrul",
    "sukoharjo_5223": "rega.syahrul",
    "up2d_5226": "rega.syahrul",
    "grobogan_5222": "wildan.akbar",
    "kudus_5211": "wildan.akbar",
    "magelang_5214": "wildan.akbar",
    "salatiga_5218": "wildan.akbar",
    "klaten_5219": "dhimas.pangestu",
    "pekalongan_5220": "dhimas.pangestu",
    "surakarta_5212": "dhimas.pangestu",
    "tegal_5216": "dhimas.pangestu",
}
OFFICIAL_VERIFIKATORS = {"rega.syahrul", "wildan.akbar", "dhimas.pangestu"}


def _official_verifikator(schema: str, raw_by, is_verified: bool) -> str:
    if not is_verified:
        return "—"
    val = str(raw_by or "").strip().lower()
    if val in OFFICIAL_VERIFIKATORS:
        return val
    return PIC_VERIFIKATOR_BY_SCHEMA.get(str(schema).strip().lower(), "rega.syahrul")


def _up3_short(schema: str) -> str:
    prof = UP3_PROFILES.get(schema)
    if prof:
        return f"{prof['name'].replace('UP3 ', '')} ({prof['code']})"
    return schema


def _fmt_wib(ts) -> str:
    if ts is None or pd.isna(ts):
        return "—"
    return pd.to_datetime(ts, utc=True).tz_convert(WIB).strftime("%d %b %Y, %H:%M WIB")


@st.cache_data(ttl=45, show_spinner=False)
def load_monitoring_data(_engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    cat_df = pd.read_sql(
        text(
            "SELECT schema_name, table_name, layer_type, row_count, length_kms, last_verified_at, last_verified_by, synced_at "
            "FROM public.maghes_table_catalog "
            "ORDER BY schema_name, table_name DESC"
        ),
        _engine,
    )
    pub_df = pd.read_sql(
        text(
            "SELECT DISTINCT ON (schema_name, tabel_sumber) "
            "id AS published_id, schema_name, tabel_sumber AS table_name, layer_type, "
            "total_record, score_overall, published_at "
            "FROM public.tbl_published_verifications "
            "WHERE is_complete = true "
            "ORDER BY schema_name, tabel_sumber, published_at DESC, id DESC"
        ),
        _engine,
    )
    return cat_df, pub_df


def _layer_group_label(layer_type: str) -> str:
    lt = str(layer_type or "").strip().lower()
    for label, members in CORE_LAYER_GROUPS:
        if lt in members:
            return label
    return lt.upper() if lt else "LAINNYA"


def render_monthly_monitoring(engine, current_role: str, allowed_schemas: list[str]):
    st.markdown("### 📊 Monitoring Bulanan Upload QGIS & Status Verifikasi")
    st.caption(
        "Pantau secara transparan dan spesifik per bulan tabel mana yang **sudah diupload di QGIS & sudah diverifikasi**, "
        "**sudah diupload tapi belum diverifikasi**, maupun **belum diupload** di seluruh UP3 PLN UID Jawa Tengah."
    )

    c_ref1, c_ref2 = st.columns([4, 1])
    with c_ref2:
        if st.button("🔄 Refresh Data", use_container_width=True, key="mon_refresh_btn"):
            load_monitoring_data.clear()
            st.rerun()

    try:
        cat_df, pub_df = load_monitoring_data(engine)
    except Exception as exc:
        st.error(f"Gagal memuat data monitoring bulanan: {exc}")
        return

    if cat_df.empty and pub_df.empty:
        st.info("Belum ada data katalog tabel atau hasil verifikasi di database publik.")
        return

    # Merge catalog (all uploaded QGIS tables on 10.4.2.6) with published verifications
    merged = pd.merge(
        cat_df,
        pub_df[["schema_name", "table_name", "published_id", "score_overall", "total_record", "published_at"]],
        on=["schema_name", "table_name"],
        how="outer",
    )
    # Clean comparison / sample tables
    merged = merged[
        ~merged["table_name"].astype(str).str.contains(" — ", regex=False, na=False)
        & ~merged["table_name"].astype(str).str.upper().str.startswith("01_CONTOH")
    ].copy()
    merged["bulan"] = merged["table_name"].map(table_month)
    merged["layer_group"] = merged["layer_type"].map(_layer_group_label)
    merged["is_verified"] = merged["published_id"].notna() | merged["last_verified_at"].notna()
    merged["record_eff"] = merged["total_record"].fillna(merged["row_count"]).fillna(0).astype(int)

    available_months = sorted(merged["bulan"].dropna().unique(), reverse=True)
    if not available_months:
        st.warning("Belum ada tabel bulanan (format YYYYMM_ADD_...) yang terdeteksi.")
        return

    # Filter bar (Strict RBAC: UP3 hanya boleh lihat unit penugasannya sendiri; Admin lihat semua 12 UP3)
    is_admin = str(current_role).lower() == "admin"
    user_allowed = [s for s in allowed_schemas if s] or []

    f1, f2, f3 = st.columns([1.4, 1.6, 1.4])
    with f1:
        selected_month = st.selectbox(
            "📅 Bulan Validasi",
            available_months,
            index=0,
            format_func=month_label,
            key="mon_month_select",
        )
    with f2:
        if is_admin:
            scope_opts = ["🌐 Semua 12 UP3 (Se-Jateng)"] + [f"🏢 {_up3_short(s)}" for s in MONITOR_UP3_ORDER]
            selected_scope = st.selectbox("🏢 Cakupan Wilayah", scope_opts, index=0, key="mon_scope_select")
        elif len(user_allowed) > 1:
            scope_opts = [f"🌐 Semua Unit Tugas ({len(user_allowed)} UP3)"] + [f"🏢 {_up3_short(s)}" for s in user_allowed]
            selected_scope = st.selectbox("🏢 Cakupan Wilayah", scope_opts, index=0, key="mon_scope_select")
        else:
            unit_lbl = _up3_short(user_allowed[0]) if user_allowed else "Unit Penugasan"
            selected_scope = f"🏢 {unit_lbl}"
            st.selectbox("🏢 Wilayah Kerja (Terkunci)", [selected_scope], index=0, disabled=True, key="mon_scope_locked")
    with f3:
        status_filter = st.selectbox(
            "🔎 Filter Status Rincian",
            ["Semua Status", "✅ Sudah Diverifikasi", "🟡 Upload · Belum Diverifikasi"],
            index=0,
            key="mon_status_filter",
        )

    month_df = merged[merged["bulan"] == selected_month].copy()

    # Determine UP3 list for scope (strictly enforced by RBAC)
    if is_admin:
        if selected_scope.startswith("🌐"):
            target_schemas = list(MONITOR_UP3_ORDER)
        else:
            matched = [s for s in MONITOR_UP3_ORDER if _up3_short(s) in selected_scope]
            target_schemas = matched or list(MONITOR_UP3_ORDER)
    else:
        if selected_scope.startswith("🌐"):
            target_schemas = list(user_allowed)
        else:
            matched = [s for s in user_allowed if _up3_short(s) in selected_scope]
            target_schemas = matched or list(user_allowed)

    scoped_df = month_df[month_df["schema_name"].isin(target_schemas)].copy()

    # KPI Cards
    total_uploaded = len(scoped_df)
    total_verified = int(scoped_df["is_verified"].sum())
    total_unverified = total_uploaded - total_verified
    pct_verified = (total_verified / total_uploaded * 100.0) if total_uploaded else 0.0
    valid_scores = scoped_df["score_overall"].dropna()
    avg_score = f"{valid_scores.mean():.1f}%" if not valid_scores.empty else "—"

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("📦 Tabel Diupload (QGIS)", f"{total_uploaded:,}", help="Tabel yang sudah masuk PostGIS 10.4.2.6")
    k2.metric("✅ Sudah Diverifikasi", f"{total_verified:,}", f"{pct_verified:.1f}% dari upload")
    k3.metric("🟡 Upload · Belum Verif", f"{total_unverified:,}", delta_color="inverse")
    k4.metric("⭐ Rata-rata Skor QA/QC", avg_score)

    last_sync = cat_df["synced_at"].dropna().max() if "synced_at" in cat_df and not cat_df.empty else None
    if last_sync is not None:
        st.caption(f"🕒 Katalog PostGIS `10.4.2.6` terakhir disinkronkan: **{_fmt_wib(last_sync)}**")

    st.markdown("---")

    # ── MATRIKS KELENGKAPAN UP3 × LAYER INTI ──
    st.markdown(f"#### 🗂️ Matriks Kelengkapan Bulanan — {month_label(selected_month)}")
    st.caption(
        "Legenda: **`✅ 98.5%`** = Upload + Terverifikasi (Skor) · **`✅ Verified`** = Terverifikasi · "
        "**`🟡 Upload Saja`** = Sudah diupload QGIS tapi **BELUM diverifikasi** · **`⬜ Belum`** = Belum ada tabel di bulan ini."
    )

    matrix_rows = []
    chart_rows = []
    for schema in target_schemas:
        sub = scoped_df[scoped_df["schema_name"] == schema]
        row_dict = {"UP3": _up3_short(schema)}
        verif_cnt = int(sub["is_verified"].sum())
        unverif_cnt = len(sub) - verif_cnt
        row_dict["Progres"] = f"{verif_cnt}/{len(sub)} Verif" if len(sub) > 0 else "0/0"
        chart_rows.append({
            "UP3": _up3_short(schema).split(" (")[0],
            "Sudah Diverifikasi": verif_cnt,
            "Upload · Belum Verif": unverif_cnt,
        })

        for grp_label, _ in CORE_LAYER_GROUPS:
            g_sub = sub[sub["layer_group"] == grp_label]
            if g_sub.empty:
                row_dict[grp_label] = "⬜ Belum"
            else:
                v_sub = g_sub[g_sub["is_verified"]]
                if not v_sub.empty:
                    scores = v_sub["score_overall"].dropna()
                    if not scores.empty:
                        row_dict[grp_label] = f"✅ {scores.iloc[0]:.1f}%"
                    else:
                        row_dict[grp_label] = "✅ Verified"
                else:
                    row_dict[grp_label] = "🟡 Upload Saja"
        matrix_rows.append(row_dict)

    matrix_df = pd.DataFrame(matrix_rows)
    st.dataframe(matrix_df, use_container_width=True, hide_index=True)

    # ── GRAFIK PROGRES PER UP3 ──
    if len(chart_rows) > 1:
        st.markdown(f"#### 📈 Grafik Progres Verifikasi per UP3 — {month_label(selected_month)}")
        chart_df = pd.DataFrame(chart_rows).set_index("UP3")
        st.bar_chart(chart_df, color=["#10B981", "#F59E0B"])

    st.markdown("---")

    # ── TABEL RINCIAN SPESIFIK PER TABEL ──
    st.markdown(f"#### 📋 Daftar Spesifik Tabel Upload & Verifikasi — {month_label(selected_month)}")
    detail_df = scoped_df.copy()
    if status_filter == "✅ Sudah Diverifikasi":
        detail_df = detail_df[detail_df["is_verified"]]
    elif status_filter == "🟡 Upload · Belum Diverifikasi":
        detail_df = detail_df[~detail_df["is_verified"]]

    if detail_df.empty:
        st.info("Tidak ada tabel yang cocok dengan filter status saat ini.")
    else:
        detail_df = detail_df.sort_values(by=["is_verified", "schema_name", "table_name"], ascending=[True, True, True])
        disp = pd.DataFrame({
            "Status": detail_df["is_verified"].map({True: "✅ Sudah Diverifikasi", False: "🟡 Upload · Belum Verif"}),
            "UP3": detail_df["schema_name"].map(_up3_short),
            "Nama Tabel QGIS": detail_df["table_name"],
            "Layer": detail_df["layer_type"].fillna("unknown").astype(str).str.upper(),
            "Record": detail_df["record_eff"],
            "Panjang (KMS)": detail_df["length_kms"].map(lambda v: f"{float(v):,.2f} kms" if pd.notna(v) and float(v) > 0 else "—"),
            "Skor (%)": detail_df["score_overall"].map(lambda v: f"{float(v):.1f}%" if pd.notna(v) else "—"),
            "Terakhir Diverifikasi": detail_df["published_at"].fillna(detail_df["last_verified_at"]).map(_fmt_wib),
            "Verifikator": detail_df.apply(
                lambda r: _official_verifikator(r["schema_name"], r.get("last_verified_by"), bool(r["is_verified"])),
                axis=1,
            ),
        })
        st.dataframe(disp, use_container_width=True, hide_index=True)
        st.download_button(
            "⬇️ Download Rekap Monitoring Bulanan (CSV / Excel)",
            disp.to_csv(index=False).encode("utf-8-sig"),
            f"monitoring_maghes_{selected_month}.csv",
            "text/csv",
            key="mon_dl_csv",
        )
