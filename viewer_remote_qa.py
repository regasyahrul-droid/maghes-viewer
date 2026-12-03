"""Self-service remote QA/QC trigger portal with mandatory Tim UID Email Approval.

Workflow:
  1. Pilot UP3 users (`cilacap_5221`, `sukoharjo_5223`) pick a live QGIS table
     and click "Ajukan Izin Verifikasi Mandiri".
  2. Job is stored with status `PENDING_APPROVAL` (worker 10.4.2.6 does NOT run it yet).
  3. An HTML email with HMAC-SHA256 signed 1-click Approve / Reject buttons is
     sent to Tim UID (`REVIEWER_EMAIL`).
  4. Tim UID clicks Approve in email (or in the Admin web panel) -> status becomes
     `QUEUED` -> worker 10.4.2.6 picks it up within 5s, computes locally, and publishes!
"""
from __future__ import annotations

import hashlib
import hmac
import re
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.parse import urlencode
from uuid import uuid4
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from sqlalchemy import bindparam, text

from viewer_submissions import month_label, table_month

DEFAULT_REMOTE_PILOT_SCHEMAS = ("cilacap_5221", "sukoharjo_5223")
DEFAULT_PUBLIC_APP_URL = "https://maghes-validator.streamlit.app"
HEAVY_LAYERS = {"pelanggan_app", "stltr", "sr", "pelanggan", "app"}
SCHEMA_RE = re.compile(r"^[a-z]+_[0-9]{4}$")
UUID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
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


def _public_base_url() -> str:
    try:
        val = str(st.secrets["PUBLIC_APP_URL"]).strip().rstrip("/")
        if val:
            return val
    except Exception:
        pass
    return DEFAULT_PUBLIC_APP_URL


def _mail_config():
    try:
        return (
            str(st.secrets["GMAIL_SENDER"]).strip(),
            str(st.secrets["GMAIL_APP_PASSWORD"]).strip(),
            str(st.secrets["REVIEWER_EMAIL"]).strip(),
        )
    except Exception:
        return None


def _signing_secret() -> bytes:
    for key in ("APPROVAL_SECRET", "GMAIL_APP_PASSWORD", "SUPABASE_DB_URL"):
        try:
            val = str(st.secrets[key]).strip()
            if val:
                return val.encode("utf-8")
        except Exception:
            continue
    return b"maghes-fallback-secret"


def make_approval_token(job_id: str, action: str) -> str:
    msg = f"maghes-qa-v1:{job_id}:{action}".encode("utf-8")
    return hmac.new(_signing_secret(), msg, hashlib.sha256).hexdigest()[:32]


def verify_approval_token(job_id: str, action: str, token: str) -> bool:
    if action not in ("approve", "reject") or not UUID_RE.fullmatch(str(job_id)):
        return False
    expected = make_approval_token(str(job_id), action)
    return hmac.compare_digest(str(token or ""), expected)


def _fmt_wib(ts) -> str:
    if ts is None or pd.isna(ts):
        return "—"
    dt = pd.to_datetime(ts, utc=True).tz_convert(WIB)
    return dt.strftime("%d %b %Y, %H:%M WIB")


def send_approval_email(engine, job_id: str, schema_name: str, table_name: str, layer_type: str, row_count: int, username: str, notes: str) -> bool:
    cfg = _mail_config()
    if not cfg:
        return False
    sender, app_password, reviewer = cfg
    base_url = _public_base_url()
    approve_url = f"{base_url}/?{urlencode({'qa_action': 'approve', 'job_id': job_id, 'token': make_approval_token(job_id, 'approve')})}"
    reject_url = f"{base_url}/?{urlencode({'qa_action': 'reject', 'job_id': job_id, 'token': make_approval_token(job_id, 'reject')})}"

    up3 = schema_name.rsplit("_", 1)[0].replace("_", " ").title()
    lane_txt = "Jalur Layer Besar (±1-3 mnt)" if str(layer_type).lower() in HEAVY_LAYERS else "Jalur Cepat (±10-30 dtk)"
    safe_notes = (notes or "-").strip()[:500]

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = reviewer
    msg["Subject"] = f"[MAGHES APPROVAL] Izin Verifikasi Mandiri UP3 {up3} — {table_name}"
    msg.set_content(
        f"Permohonan Izin Verifikasi Mandiri MAGHES\n"
        f"=========================================\n"
        f"UP3          : {up3} ({schema_name})\n"
        f"Tabel QGIS   : {table_name}\n"
        f"Jenis Layer  : {str(layer_type).upper()} ({int(row_count):,} record · {lane_txt})\n"
        f"Pengaju      : {username}\n"
        f"Catatan UP3  : {safe_notes}\n\n"
        f"SETUJUI & JALANKAN SEKARANG (1-Klik):\n{approve_url}\n\n"
        f"TOLAK PENGAJUAN:\n{reject_url}\n\n"
        f"Catatan: Komputasi tetap dijalankan aman di server intranet 10.4.2.6 setelah Anda menyetujui."
    )
    msg.add_alternative(
        f"""
        <div style="font-family:Segoe UI,Arial,sans-serif;max-width:600px;margin:0 auto;background:#0B1628;color:#E2E8F0;padding:24px;border-radius:14px;border:1px solid #1E3A5F;">
          <h2 style="margin:0 0 8px 0;color:#38BDF8;">⚡ MAGHES — Persetujuan Verifikasi Mandiri</h2>
          <p style="margin:0 0 18px 0;color:#94A3B8;font-size:14px;">Unit UP3 mengajukan eksekusi verifikasi QA/QC mandiri pada server intranet <b>10.4.2.6</b>.</p>
          <table style="width:100%;border-collapse:collapse;margin-bottom:20px;font-size:14px;">
            <tr><td style="padding:6px 0;color:#94A3B8;width:130px;">UP3</td><td style="padding:6px 0;font-weight:700;color:#F8FAFC;">{up3} ({schema_name})</td></tr>
            <tr><td style="padding:6px 0;color:#94A3B8;">Tabel QGIS</td><td style="padding:6px 0;font-family:monospace;color:#7CC242;font-weight:700;">{table_name}</td></tr>
            <tr><td style="padding:6px 0;color:#94A3B8;">Layer / Record</td><td style="padding:6px 0;color:#F8FAFC;">{str(layer_type).upper()} · {int(row_count):,} record ({lane_txt})</td></tr>
            <tr><td style="padding:6px 0;color:#94A3B8;">Pengaju</td><td style="padding:6px 0;color:#F8FAFC;">{username}</td></tr>
            <tr><td style="padding:6px 0;color:#94A3B8;">Catatan</td><td style="padding:6px 0;color:#CBD5E1;">{safe_notes}</td></tr>
          </table>
          <div style="margin:22px 0;">
            <a href="{approve_url}" style="display:inline-block;background:#10B981;color:#FFFFFF;text-decoration:none;font-weight:700;padding:12px 22px;border-radius:8px;margin-right:10px;">✅ SETUJUI &amp; JALANKAN SEKARANG</a>
            <a href="{reject_url}" style="display:inline-block;background:#EF4444;color:#FFFFFF;text-decoration:none;font-weight:700;padding:12px 18px;border-radius:8px;">❌ TOLAK</a>
          </div>
          <p style="font-size:12px;color:#64748B;margin-top:16px;">Tombol di atas diamankan dengan tanda tangan kriptografi HMAC-SHA256. Setelah Anda klik Setujui, server intranet 10.4.2.6 otomatis menjalankan verifikasi dalam ≤5 detik.</p>
        </div>
        """,
        subtype="html",
    )

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:
            server.starttls()
            server.login(sender, app_password)
            server.send_message(msg)
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE public.maghes_qa_jobs SET approval_notified_at = now() WHERE id = :id"),
                {"id": job_id},
            )
        return True
    except Exception:
        return False


def _apply_decision(engine, job_id: str, action: str, approver: str, reason: str = "") -> tuple[bool, str, dict | None]:
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "SELECT id, schema_name, table_name, layer_type, requested_by, status "
                "FROM public.maghes_qa_jobs WHERE id = :id"
            ),
            {"id": job_id},
        ).mappings().first()
        if not row:
            return False, "Pengajuan tidak ditemukan di database.", None
        if row["status"] != "PENDING_APPROVAL":
            return False, f"Pengajuan ini sudah berstatus **{row['status']}** (tidak lagi menunggu persetujuan).", dict(row)

        if action == "approve":
            conn.execute(
                text(
                    "UPDATE public.maghes_qa_jobs "
                    "SET status = 'QUEUED', approved_by = :by, approved_at = now(), updated_at = now(), "
                    "    stage_msg = 'Disetujui Tim UID — menunggu engine intranet 10.4.2.6...' "
                    "WHERE id = :id AND status = 'PENDING_APPROVAL'"
                ),
                {"id": job_id, "by": approver},
            )
            return True, f"Pengajuan `{row['schema_name']}.{row['table_name']}` **DISETUJUI**! Engine intranet `10.4.2.6` akan otomatis mengeksekusi dalam ≤5 detik.", dict(row)
        else:
            conn.execute(
                text(
                    "UPDATE public.maghes_qa_jobs "
                    "SET status = 'REJECTED', approved_by = :by, approved_at = now(), finished_at = now(), updated_at = now(), "
                    "    stage_msg = 'Pengajuan ditolak oleh Tim UID.', "
                    "    rejection_reason = :reason, error_msg = :reason "
                    "WHERE id = :id AND status = 'PENDING_APPROVAL'"
                ),
                {"id": job_id, "by": approver, "reason": reason or "Ditolak oleh Tim UID melalui email."},
            )
            return True, f"Pengajuan `{row['schema_name']}.{row['table_name']}` telah **DITOLAK**.", dict(row)


def handle_email_approval_link(engine) -> bool:
    """Process 1-click Approve/Reject links opened from Tim UID email before login."""
    params = st.query_params
    action = str(params.get("qa_action", "")).strip().lower()
    job_id = str(params.get("job_id", "")).strip()
    token = str(params.get("token", "")).strip()
    if not action or not job_id:
        return False

    st.markdown("## ⚡ MAGHES — Konfirmasi Persetujuan Verifikasi Mandiri")
    if not engine:
        st.error("Database publik belum dikonfigurasi.")
        return True
    if not verify_approval_token(job_id, action, token):
        st.error("❌ Link persetujuan tidak valid atau tanda tangan keamanan tidak cocok.")
        if st.button("Kembali ke Halaman Login MAGHES"):
            st.query_params.clear()
            st.rerun()
        return True

    ok, msg, info = _apply_decision(engine, job_id, action, approver="Tim UID (via Email)")
    if ok:
        if action == "approve":
            st.success(f"✅ {msg}")
            st.info("Anda dapat menutup tab ini sekarang. Progres & rapor akan otomatis tampil di MAGHES Viewer untuk UP3.")
        else:
            st.warning(f"❌ {msg}")
    else:
        st.info(f"ℹ️ {msg}")

    if info:
        st.caption(f"UP3: `{info['schema_name']}` · Tabel: `{info['table_name']}` · Pengaju: `{info['requested_by']}`")
    if st.button("🔓 Buka MAGHES Viewer", type="primary"):
        st.query_params.clear()
        st.rerun()
    return True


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


def _load_jobs(engine, schemas: list[str], limit: int = 30) -> pd.DataFrame:
    stmt = text(
        "SELECT id, schema_name, table_name, layer_type, lane, requested_by, status, "
        "       progress_pct, stage_msg, published_id, score_overall, total_record, "
        "       notes, approved_by, approved_at, approval_notified_at, rejection_reason, "
        "       error_msg, created_at, started_at, finished_at, updated_at "
        "FROM public.maghes_qa_jobs "
        "WHERE schema_name IN :schemas "
        "ORDER BY created_at DESC LIMIT :lim"
    ).bindparams(bindparam("schemas", expanding=True))
    return pd.read_sql(stmt, engine, params={"schemas": schemas, "lim": limit})


def _enqueue_job(engine, schema_name: str, table_name: str, layer_type: str, row_count: int, username: str, notes: str, require_approval: bool) -> str:
    lane = "heavy" if str(layer_type).lower() in HEAVY_LAYERS else "fast"
    job_id = str(uuid4())
    init_status = "PENDING_APPROVAL" if require_approval else "QUEUED"
    init_stage = (
        "Menunggu persetujuan Tim UID melalui email..."
        if require_approval
        else "Disetujui langsung oleh Tim UID — menunggu engine intranet 10.4.2.6..."
    )
    with engine.begin() as conn:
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
                    f"Tabel {table_name} baru saja selesai diverifikasi. Tunggu {wait_s} detik sebelum mengajukan ulang."
                )

        inserted = conn.execute(
            text(
                "INSERT INTO public.maghes_qa_jobs "
                "  (id, schema_name, table_name, layer_type, lane, requested_by, status, progress_pct, stage_msg, notes, total_record, approved_by, approved_at) "
                "VALUES (:id, :schema, :table, :ltype, :lane, :user, :status, 0, :stage, :notes, :rcnt, :app_by, "
                "        CASE WHEN :status = 'QUEUED' THEN now() ELSE NULL END) "
                "ON CONFLICT DO NOTHING RETURNING id"
            ),
            {
                "id": job_id,
                "schema": schema_name,
                "table": table_name,
                "ltype": layer_type or "unknown",
                "lane": lane,
                "user": username,
                "status": init_status,
                "stage": init_stage,
                "notes": (notes or "").strip()[:500],
                "rcnt": int(row_count or 0),
                "app_by": None if require_approval else f"{username} (Admin UID)",
            },
        ).scalar_one_or_none()
        if inserted is None:
            raise ValueError(
                f"Tabel {table_name} sudah memiliki pengajuan aktif (Menunggu Approval / Antre / Sedang Diproses)."
            )
    return job_id


def _render_worker_badge(hb):
    if not hb:
        st.warning(
            "🟠 **Engine Intranet 10.4.2.6 belum terdeteksi.** "
            "Pengajuan tetap dapat dikirim ke Tim UID; komputasi akan berjalan otomatis begitu disetujui & engine aktif."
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
            f"🟠 **Engine Komputasi Intranet ({host}): STANDBY / OFFLINE** *(terakhir aktif {mins} menit lalu)*."
        )


def _render_admin_approval_queue(engine, schemas: list[str], admin_user: str):
    try:
        jobs_df = _load_jobs(engine, schemas, limit=30)
    except Exception:
        return
    pending = jobs_df[jobs_df["status"] == "PENDING_APPROVAL"]
    if pending.empty:
        return
    st.markdown("#### 🛡️ Menunggu Persetujuan Tim UID")
    st.caption("Selain klik langsung dari email, Anda juga dapat menyetujui atau menolak pengajuan UP3 di sini:")
    for _, job in pending.iterrows():
        jid = str(job["id"])
        with st.container(border=True):
            c1, c2, c3 = st.columns([3.2, 1.1, 0.9])
            with c1:
                st.markdown(f"**`{job['schema_name']}.{job['table_name']}`** ({str(job['layer_type']).upper()} · {int(job['total_record'] or 0):,} rec)")
                st.caption(f"Pengaju: `{job['requested_by']}` · {_fmt_wib(job['created_at'])} · Catatan: {job['notes'] or '-'}")
            with c2:
                if st.button("✅ Setujui", key=f"adm_app_{jid}", type="primary", use_container_width=True):
                    ok, msg, _ = _apply_decision(engine, jid, "approve", approver=f"{admin_user} (Web UID)")
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.warning(msg)
            with c3:
                if st.button("❌ Tolak", key=f"adm_rej_{jid}", use_container_width=True):
                    ok, msg, _ = _apply_decision(engine, jid, "reject", approver=f"{admin_user} (Web UID)", reason=f"Ditolak oleh {admin_user}")
                    if ok:
                        st.warning(msg)
                        st.rerun()
                    else:
                        st.warning(msg)


def _render_live_jobs_panel(engine, schemas: list[str]):
    try:
        jobs_df = _load_jobs(engine, schemas, limit=30)
    except Exception:
        st.info("Tabel antrean `maghes_qa_jobs` belum diinisialisasi di Supabase.")
        return

    if jobs_df.empty:
        st.info("Belum ada pengajuan atau riwayat verifikasi mandiri untuk UP3 ini.")
        return

    active_df = jobs_df[jobs_df["status"].isin(["PENDING_APPROVAL", "QUEUED", "RUNNING"])].copy()
    if not active_df.empty:
        st.markdown("#### ⚡ Pengajuan & Proses Aktif")
        for _, job in active_df.iterrows():
            status = str(job["status"])
            pct = max(0, min(100, int(job["progress_pct"] or 0)))
            lane_lbl = "🐘 Layer Besar" if job["lane"] == "heavy" else "⚡ Jalur Cepat"
            badge_map = {
                "PENDING_APPROVAL": "🟠 MENUNGGU APPROVAL TIM UID",
                "QUEUED": "🟡 DISETUJUI · ANTREAN ENGINE",
                "RUNNING": "🔵 SEDANG DIHITUNG 10.4.2.6",
            }
            badge = badge_map.get(status, status)
            with st.container(border=True):
                c1, c2 = st.columns([2.8, 1.4])
                with c1:
                    st.markdown(f"**`{job['schema_name']}.{job['table_name']}`** ({str(job['layer_type']).upper()}) · {lane_lbl}")
                    st.caption(f"{job['stage_msg']} · Pengaju: `{job['requested_by']}` ({_fmt_wib(job['created_at'])})")
                with c2:
                    st.markdown(f"<div style='text-align:right;font-weight:700;font-size:0.86rem;'>{badge} · {pct}%</div>", unsafe_allow_html=True)
                st.progress(pct / 100.0)

    history_df = jobs_df[jobs_df["status"].isin(["DONE", "FAILED", "REJECTED", "CANCELLED"])].copy()
    if not history_df.empty:
        st.markdown("#### 📜 Riwayat Verifikasi Mandiri Terbaru")
        disp = pd.DataFrame(
            {
                "Status": history_df["status"].map({
                    "DONE": "✅ SELESAI",
                    "FAILED": "❌ GAGAL",
                    "REJECTED": "🚫 DITOLAK UID",
                    "CANCELLED": "⚪ BATAL",
                }).fillna(history_df["status"]),
                "UP3": history_df["schema_name"],
                "Tabel": history_df["table_name"],
                "Layer": history_df["layer_type"].astype(str).str.upper(),
                "Record": history_df["total_record"].fillna(0).astype(int),
                "Skor (%)": history_df["score_overall"].map(lambda v: f"{float(v):.1f}%" if pd.notna(v) else "—"),
                "Disetujui Oleh": history_df["approved_by"].fillna("—"),
                "Selesai": history_df["finished_at"].map(_fmt_wib),
                "Catatan": history_df.apply(
                    lambda r: (r["rejection_reason"] or r["error_msg"] or "—")
                    if r["status"] in ("FAILED", "REJECTED")
                    else (f"Rapor #{int(r['published_id'])} tersedia di Lihat Verifikasi" if pd.notna(r["published_id"]) else "—"),
                    axis=1,
                ),
            }
        )
        st.dataframe(disp, use_container_width=True, hide_index=True)


def render_remote_qa_portal(engine, username: str, role: str, user_schema: str):
    st.markdown("### 🚀 Verifikasi Mandiri (Pilot Cilacap & Sukoharjo)")
    st.caption(
        "UP3 wajib mengajukan izin verifikasi mandiri terlebih dahulu. Begitu **Tim UID menyetujui lewat email (1-klik)**, "
        "server intranet PLN (`10.4.2.6`) otomatis menjalankan verifikasi QA/QC dan menerbitkan rapornya ke menu **Lihat Verifikasi**."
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

    if role == "admin":
        _render_admin_approval_queue(engine, schemas, username)

    selected_schema = (
        st.selectbox("1. Pilih UP3 (Pilot)", schemas, key="remote_qa_schema")
        if len(schemas) > 1
        else schemas[0]
    )

    try:
        cat_df = _load_catalog(engine, selected_schema)
    except Exception:
        st.warning("Katalog tabel `maghes_table_catalog` belum tersedia di Supabase.")
        return

    if cat_df.empty:
        st.info(f"Belum ada daftar tabel untuk `{selected_schema}` di katalog.")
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
            row_cnt = int(meta["row_count"] or 0)
            is_heavy = ltype.lower() in HEAVY_LAYERS
            lane_info = "🐘 **Jalur Layer Besar** (±1–3 mnt)" if is_heavy else "⚡ **Jalur Cepat** (±10–30 dtk)"
            st.caption(
                f"Jenis Layer: **{ltype.upper()}** · Jumlah Record: **{row_cnt:,}** · "
                f"{lane_info} · Verifikasi terakhir: **{_fmt_wib(meta['last_verified_at'])}**"
            )

            notes = st.text_input(
                "4. Catatan Pengajuan untuk Tim UID (opsional)",
                placeholder="Contoh: Revisi ke-2 APP bulan November, sudah upload di QGIS.",
                max_chars=300,
                key="remote_qa_notes",
            )

            require_approval = role != "admin"
            btn_label = (
                "📨 Ajukan Izin Verifikasi Mandiri ke Tim UID (Approval Email)"
                if require_approval
                else "🚀 Jalankan Verifikasi Sekarang (Mode Admin UID)"
            )
            if st.button(btn_label, type="primary", use_container_width=True, key="btn_trigger_remote_qa"):
                try:
                    jid = _enqueue_job(engine, selected_schema, chosen_table, ltype, row_cnt, username, notes, require_approval)
                    if require_approval:
                        mailed = send_approval_email(engine, jid, selected_schema, chosen_table, ltype, row_cnt, username, notes)
                        if mailed:
                            st.success(
                                f"✅ Pengajuan `{selected_schema}.{chosen_table}` tersimpan (`{jid[:8]}`) dan **email persetujuan 1-klik telah terkirim ke Tim UID**. "
                                "Begitu disetujui, engine `10.4.2.6` langsung mengeksekusi otomatis!"
                            )
                        else:
                            st.warning(
                                f"⚠️ Pengajuan tersimpan (`{jid[:8]}`), tetapi email otomatis belum terkirim. "
                                "Tim UID tetap dapat menyetujuinya langsung dari panel Admin di halaman ini."
                            )
                    else:
                        st.success(f"✅ Perintah verifikasi `{selected_schema}.{chosen_table}` langsung masuk antrean engine `10.4.2.6` (`{jid[:8]}`).")
                except ValueError as exc:
                    st.warning(str(exc))
                except Exception as exc:
                    st.error(f"Gagal memproses pengajuan: {exc}")

    st.markdown("---")

    if hasattr(st, "fragment"):
        @st.fragment(run_every="4s")
        def _auto_jobs():
            _render_live_jobs_panel(engine, [selected_schema])
        _auto_jobs()
    else:
        if st.button("🔄 Refresh Status Antrean", key="btn_refresh_remote_qa"):
            st.rerun()
        _render_live_jobs_panel(engine, [selected_schema])
