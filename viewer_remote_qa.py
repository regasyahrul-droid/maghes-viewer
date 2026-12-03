"""Self-service remote QA/QC trigger portal for MAGHES Public Viewer.

UP3 users in pilot schemas (`cilacap_5221`, `sukoharjo_5223`) can pick an actual
QGIS-uploaded table synced from intranet 10.4.2.6, trigger verification remotely,
watch live progress bars, and open the published QA/QC report when finished.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from sqlalchemy import bindparam, text

from viewer_submissions import month_label, table_month

DEFAULT_REMOTE_PILOT_SCHEMAS = ("cilacap_5221", "sukoharjo_5223")
HEAVY_LAYERS = {"pelanggan_app", "stltr", "sr", "pelanggan", "app"}
SCHEMA_RE = re.compile(r"^[a-z]+_[0-9]{4}$")
COOLDOWN_SECONDS = 120
WIB = ZoneInfo("Asia/Jakarta")


def enabled_remote_qa_schemas() -> list[str]:
    try:
        values = st.secrets["REMOTE_QA_SCHEMAS"]
    except Exception:
        values = list(DEFAULT_REMOTE_PILOT_SCHEMAS)
    return sorted({str(v).strip().lower() for v in values if SCHEMA_RE.fullmatch(str(v).strip().lower())})


def allowed_remote_schemas(role: str, user_schema: str) -> list[str]:
    pilot = enabled_remote_qa_schemas()
    if role == "admin":
        return pilot
    assigned = [s.strip().lower() for s in str(user_schema).split(",") if SCHEMA_RE.fullmatch(s.strip().lower())]
    return [s for s in assigned if s in pilot]


def _fmt_wib(ts) -> str:
    if ts is None or pd.isna(ts):
        return "—"
    dt = pd.to_datetime(ts, utc=True).tz_convert(WIB)
    return dt.strftime("%d %b %Y, %H:%M WIB")


def _load_heartbeat(engine):
    try:
        df = pd.read_sql(
            text(
                "SELECT worker_id, host_label, pilot_schemas, active_jobs, status, last_seen_at "
                "FROM public.maghes_worker_heartbeat ORDER BY last_seen_at DESC LIMIT 1"
            ),
            engine,
        )
        return df.iloc[0].to_dict() if not df.empty else None
    except Exception:
        return None


def _load_catalog(engine, schema_name: str) -> pd.DataFrame:
    return pd.read_sql(
        text(
            "SELECT schema_name, table_name, layer_type, row_count, last_verified_at, last_verified_by, synced_at "
            "FROM public.maghes_table_catalog "
            "WHERE schema_name = :schema "
            "ORDER BY table_name DESC"
        ),
        engine,
        params={"schema": schema_name},
    )


def _load_jobs(engine, schemas: list[str], limit: int = 25) -> pd.DataFrame:
    stmt = text(
        "SELECT id, schema_name, table_name, layer_type, lane, requested_by, status, "
        "       progress_pct, stage_msg, published_id, score_overall, total_record, "
        "       error_msg, created_at, started_at, finished_at, updated_at "
        "FROM public.maghes_qa_jobs "
        "WHERE schema_name IN :schemas "
        "ORDER BY created_at DESC LIMIT :lim"
    ).bindparams(bindparam("schemas", expanding=True))
    return pd.read_sql(stmt, engine, params={"schemas": schemas, "lim": limit})


def _enqueue_job(engine, schema_name: str, table_name: str, layer_type: str, username: str) -> str:
    lane = "heavy" if str(layer_type).lower() in HEAVY_LAYERS else "fast"
    job_id = str(uuid4())
    with engine.begin() as conn:
        # Check cooldown on recently completed identical table
        recent = conn.execute(
            text(
                "SELECT finished_at FROM public.maghes_qa_jobs "
                "WHERE schema_name = :s AND table_name = :t AND status = 'DONE' "
                "ORDER BY finished_at DESC LIMIT 1"
            ),
            {"s": schema_name, "t": table_name},
        ).scalar_one_or_none()
        if recent is not None:
            age = (datetime.now(timezone.utc) - pd.to_datetime(recent, utc=True)).total_seconds()
            if age < COOLDOWN_SECONDS:
                wait_s = int(COOLDOWN_SECONDS - age)
                raise ValueError(
                    f"Tabel {table_name} baru saja selesai diverifikasi. Tunggu {wait_s} detik sebelum menjalankan ulang."
                )

        inserted = conn.execute(
            text(
                "INSERT INTO public.maghes_qa_jobs "
                "  (id, schema_name, table_name, layer_type, lane, requested_by, status, progress_pct, stage_msg) "
                "VALUES (:id, :schema, :table, :ltype, :lane, :user, 'QUEUED', 0, 'Menunggu giliran di antrean engine intranet...') "
                "ON CONFLICT DO NOTHING RETURNING id"
            ),
            {
                "id": job_id,
                "schema": schema_name,
                "table": table_name,
                "ltype": layer_type or "unknown",
                "lane": lane,
                "user": username,
            },
        ).scalar_one_or_none()
        if inserted is None:
            raise ValueError(
                f"Tabel {table_name} sedang berada di antrean atau sedang diproses engine intranet."
            )
    return job_id


def _render_worker_badge(hb):
    if not hb:
        st.warning(
            "🟠 **Engine Intranet 10.4.2.6 belum terdeteksi.** "
            "Pastikan `maghes_worker.py` sedang berjalan di server 10.4.2.6. "
            "Anda tetap dapat memasukkan perintah ke antrean; proses akan berjalan otomatis begitu engine aktif."
        )
        return
    last_seen = pd.to_datetime(hb["last_seen_at"], utc=True)
    age_sec = max(0, int((datetime.now(timezone.utc) - last_seen).total_seconds()))
    active = int(hb.get("active_jobs") or 0)
    host = hb.get("host_label") or "10.4.2.6"
    if age_sec <= 120 and str(hb.get("status", "")).upper() == "ONLINE":
        st.success(
            f"🟢 **Engine Komputasi Intranet ({host}): ONLINE** · "
            f"Sinkron {age_sec} detik lalu · Proses aktif: **{active}/2 jalur** *(1 Jalur Cepat + 1 Jalur Layer Besar)*"
        )
    else:
        mins = max(1, age_sec // 60)
        st.warning(
            f"🟠 **Engine Komputasi Intranet ({host}): STANDBY / OFFLINE** *(terakhir aktif {mins} menit lalu)*. "
            "Perintah tetap dapat dimasukkan ke antrean dan akan dieksekusi otomatis saat engine menyala."
        )


def _render_live_jobs_panel(engine, schemas: list[str]):
    try:
        jobs_df = _load_jobs(engine, schemas, limit=25)
    except Exception:
        st.info("Tabel antrean `maghes_qa_jobs` belum diinisialisasi di Supabase.")
        return

    if jobs_df.empty:
        st.info("Belum ada riwayat verifikasi mandiri untuk UP3 ini. Pilih tabel di atas lalu klik **Jalankan Verifikasi Sekarang**.")
        return

    active_df = jobs_df[jobs_df["status"].isin(["QUEUED", "RUNNING"])].copy()
    if not active_df.empty:
        st.markdown("#### ⚡ Proses Sedang Berjalan / Antrean Aktif")
        for _, job in active_df.iterrows():
            status = str(job["status"])
            pct = max(0, min(100, int(job["progress_pct"] or 0)))
            lane_lbl = "🐘 Layer Besar" if job["lane"] == "heavy" else "⚡ Jalur Cepat"
            badge = "🔵 RUNNING" if status == "RUNNING" else "🟡 QUEUED"
            with st.container(border=True):
                c1, c2 = st.columns([3, 1])
                with c1:
                    st.markdown(f"**`{job['schema_name']}.{job['table_name']}`** ({str(job['layer_type']).upper()}) · {lane_lbl}")
                    st.caption(f"{job['stage_msg']} · Diminta oleh `{job['requested_by']}` pada {_fmt_wib(job['created_at'])}")
                with c2:
                    st.markdown(f"<div style='text-align:right;font-weight:700;'>{badge} · {pct}%</div>", unsafe_allow_html=True)
                st.progress(pct / 100.0)

    history_df = jobs_df[jobs_df["status"].isin(["DONE", "FAILED", "CANCELLED"])].copy()
    if not history_df.empty:
        st.markdown("#### 📜 Riwayat Verifikasi Mandiri Terbaru")
        disp = pd.DataFrame(
            {
                "Status": history_df["status"].map({"DONE": "✅ SELESAI", "FAILED": "❌ GAGAL", "CANCELLED": "⚪ BATAL"}).fillna(history_df["status"]),
                "UP3": history_df["schema_name"],
                "Tabel": history_df["table_name"],
                "Layer": history_df["layer_type"].astype(str).str.upper(),
                "Record": history_df["total_record"].fillna(0).astype(int),
                "Skor (%)": history_df["score_overall"].map(lambda v: f"{float(v):.1f}%" if pd.notna(v) else "—"),
                "Oleh": history_df["requested_by"],
                "Selesai": history_df["finished_at"].map(_fmt_wib),
                "Catatan": history_df.apply(
                    lambda r: r["error_msg"] if r["status"] == "FAILED" else (f"Rapor #{int(r['published_id'])} tersedia di menu Lihat Verifikasi" if pd.notna(r["published_id"]) else "—"),
                    axis=1,
                ),
            }
        )
        st.dataframe(disp, use_container_width=True, hide_index=True)


def render_remote_qa_portal(engine, username: str, role: str, user_schema: str):
    st.markdown("### 🚀 Verifikasi Mandiri (Pilot Cilacap & Sukoharjo)")
    st.caption(
        "Picu verifikasi QA/QC langsung dari MAGHES Internet. Komputasi tetap dijalankan secara aman di server "
        "intranet PLN (`10.4.2.6`) menggunakan acuan standar otomatis, lalu hasilnya langsung tampil di menu **Lihat Verifikasi**."
    )

    schemas = allowed_remote_schemas(role, user_schema)
    if not schemas:
        st.info(
            "Fitur **Verifikasi Mandiri** saat ini masih dalam tahap *pilot* khusus **UP3 Cilacap (`cilacap_5221`)** "
            "dan **UP3 Sukoharjo (`sukoharjo_5223`)**. Silakan gunakan menu **Ajukan Verifikasi**."
        )
        return

    hb = _load_heartbeat(engine)
    _render_worker_badge(hb)

    selected_schema = (
        st.selectbox("1. Pilih UP3 (Pilot)", schemas, key="remote_qa_schema")
        if len(schemas) > 1
        else schemas[0]
    )

    try:
        cat_df = _load_catalog(engine, selected_schema)
    except Exception:
        st.warning(
            "Katalog tabel `maghes_table_catalog` belum tersedia di Supabase. "
            "Jalankan migrasi `migrations/20261203_remote_qa_jobs.sql` di Supabase SQL Editor terlebih dahulu."
        )
        return

    if cat_df.empty:
        st.info(
            f"Belum ada daftar tabel untuk `{selected_schema}` di katalog. "
            "Pastikan `maghes_worker.py` di server `10.4.2.6` sudah berjalan agar daftar tabel QGIS tersinkron otomatis."
        )
    else:
        cat_df["bulan"] = cat_df["table_name"].map(table_month)
        months = sorted(cat_df["bulan"].dropna().unique(), reverse=True)
        month_opts = ["Semua Bulan"] + months
        c_m, c_t = st.columns([1, 2])
        with c_m:
            chosen_month = st.selectbox(
                "2. Filter Bulan Data",
                month_opts,
                index=1 if len(month_opts) > 1 else 0,
                format_func=lambda v: "Semua Bulan" if v == "Semua Bulan" else month_label(v),
                key="remote_qa_month",
            )
        filtered = cat_df if chosen_month == "Semua Bulan" else cat_df[cat_df["bulan"] == chosen_month].copy()
        if filtered.empty:
            st.warning("Tidak ada tabel pada bulan yang dipilih.")
        else:
            row_map = {r["table_name"]: r for _, r in filtered.iterrows()}
            with c_t:
                chosen_table = st.selectbox(
                    "3. Pilih Tabel Asli Hasil Upload QGIS",
                    list(row_map.keys()),
                    format_func=lambda t: (
                        f"{t}  |  {str(row_map[t]['layer_type']).upper()}  |  "
                        f"{int(row_map[t]['row_count'] or 0):,} record"
                    ),
                    key="remote_qa_table",
                )

            meta = row_map[chosen_table]
            ltype = str(meta["layer_type"])
            is_heavy = ltype.lower() in HEAVY_LAYERS
            lane_info = "🐘 **Jalur Layer Besar** (estimasi ±1–3 menit)" if is_heavy else "⚡ **Jalur Cepat** (estimasi ±10–30 detik)"
            st.caption(
                f"Jenis Layer: **{ltype.upper()}** · Jumlah Record: **{int(meta['row_count'] or 0):,}** · "
                f"{lane_info} · Verifikasi terakhir: **{_fmt_wib(meta['last_verified_at'])}**"
            )

            if st.button("🚀 Jalankan Verifikasi Sekarang", type="primary", use_container_width=True, key="btn_trigger_remote_qa"):
                try:
                    jid = _enqueue_job(engine, selected_schema, chosen_table, ltype, username)
                    st.success(
                        f"✅ Perintah verifikasi `{selected_schema}.{chosen_table}` masuk antrean (`{jid[:8]}`). "
                        "Pantau progres live di bawah ini!"
                    )
                except ValueError as exc:
                    st.warning(str(exc))
                except Exception as exc:
                    st.error(f"Gagal mengirim perintah ke antrean: {exc}")

    st.markdown("---")

    # Auto-refresh live job monitor every 4 seconds when Streamlit supports @st.fragment
    if hasattr(st, "fragment"):
        @st.fragment(run_every="4s")
        def _auto_jobs():
            _render_live_jobs_panel(engine, [selected_schema])
        _auto_jobs()
    else:
        if st.button("🔄 Refresh Status Antrean", key="btn_refresh_remote_qa"):
            st.rerun()
        _render_live_jobs_panel(engine, [selected_schema])
