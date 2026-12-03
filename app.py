"""InstaSaver — Streamlit app for Instagram to PDF, Photo & Video."""

from __future__ import annotations

import os
from datetime import datetime

import streamlit as st

from downloader import (
    DownloadedMedia,
    download_instagram_post,
    is_gallery_dl_available,
)

st.set_page_config(
    page_title="InstaSaver — Instagram to PDF, Photo & Video",
    page_icon="📥",
    layout="wide",
)


def get_secret_cookies() -> str:
    """Safely read IG_COOKIES_TXT from Streamlit Secrets or environment."""
    try:
        val = st.secrets.get("IG_COOKIES_TXT", "")
        if val and str(val).strip():
            return str(val).strip()
    except Exception:
        pass
    return os.environ.get("IG_COOKIES_TXT", "").strip()


def format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"


if "history" not in st.session_state:
    st.session_state["history"] = []


# --- Sidebar: Status & Cookies ---
secret_cookies = get_secret_cookies()
gallery_ok = is_gallery_dl_available()

with st.sidebar:
    st.title("InstaSaver")
    st.caption("Multi-photo → PDF · Single photo → Photo · Video → Video")

    if gallery_ok:
        st.success("gallery-dl ready", icon="✅")
    else:
        st.error("gallery-dl missing — install requirements.txt", icon="❌")

    st.subheader("Instagram Cookies")
    default_mode_idx = 0 if secret_cookies else 1
    auth_mode = st.radio(
        "Authentication source",
        options=[
            "Streamlit Secrets (IG_COOKIES_TXT)",
            "Upload / Paste cookies.txt",
            "None (public posts only)",
        ],
        index=default_mode_idx,
    )

    active_cookies: str | None = None
    if auth_mode == "Streamlit Secrets (IG_COOKIES_TXT)":
        if secret_cookies:
            st.info("Using `IG_COOKIES_TXT` from Streamlit Secrets.")
            active_cookies = secret_cookies
        else:
            st.warning(
                "No `IG_COOKIES_TXT` secret found. Add it in Streamlit App Settings → Secrets, "
                "or switch to Upload / Paste."
            )
    elif auth_mode == "Upload / Paste cookies.txt":
        uploaded = st.file_uploader(
            "Upload Netscape cookies.txt",
            type=["txt"],
            help="Exported from Firefox/Chrome; kept only in memory for this session.",
        )
        pasted = st.text_area(
            "Or paste cookies.txt content",
            height=110,
            placeholder="# Netscape HTTP Cookie File\n.instagram.com\tTRUE\t/\tTRUE\t...",
        )
        if uploaded is not None:
            active_cookies = uploaded.getvalue().decode("utf-8", errors="ignore")
        elif pasted.strip():
            active_cookies = pasted.strip()

    if st.session_state["history"]:
        st.divider()
        if st.button("Clear Session History", use_container_width=True):
            st.session_state["history"] = []
            st.rerun()


# --- Main UI ---
st.header("Download Instagram Post or Reel")
st.write(
    "Paste one or more Instagram URLs below. Multi-photo carousels automatically "
    "merge into a lossless **PDF**, single photos stay as **photos**, and reels/videos "
    "save as **videos**."
)

with st.form("download_form", clear_on_submit=False):
    urls_raw = st.text_area(
        "Instagram URL(s) — one per line for batch download",
        height=110,
        placeholder=(
            "https://www.instagram.com/p/POST_SHORTCODE/\n"
            "https://www.instagram.com/reel/REEL_SHORTCODE/"
        ),
    )
    custom_name = st.text_input(
        "Custom file name (optional)",
        placeholder="e.g. Polity_132nd_Amendment",
    )
    submitted = st.form_submit_button("Download & Convert", type="primary")

if submitted:
    urls = [line.strip() for line in urls_raw.splitlines() if line.strip()]
    if not urls:
        st.warning("Please enter at least one Instagram URL.")
    elif auth_mode == "Streamlit Secrets (IG_COOKIES_TXT)" and not active_cookies:
        st.error("`IG_COOKIES_TXT` secret is not configured. Switch to Upload/Paste or None.")
    elif auth_mode == "Upload / Paste cookies.txt" and not active_cookies:
        st.error("Please upload or paste your `cookies.txt` in the sidebar first.")
    else:
        with st.status(f"Processing {len(urls)} URL(s)...", expanded=True) as status:
            success_count = 0
            for idx, url in enumerate(urls, start=1):
                st.write(f"Fetching ({idx}/{len(urls)}): `{url}`")
                name_for_item = None
                if custom_name.strip():
                    name_for_item = (
                        f"{custom_name.strip()}_{idx:02d}"
                        if len(urls) > 1
                        else custom_name.strip()
                    )
                try:
                    items: list[DownloadedMedia] = download_instagram_post(
                        url=url,
                        cookies_content=active_cookies,
                        custom_name=name_for_item,
                    )
                    timestamp = datetime.now().strftime("%H:%M:%S")
                    for item in items:
                        st.session_state["history"].insert(
                            0,
                            {
                                "media": item,
                                "source_url": url,
                                "created_at": timestamp,
                            },
                        )
                    success_count += 1
                    summary = ", ".join(
                        f"{m.kind.upper()} ({m.filename})" for m in items
                    )
                    st.write(f"Done: {summary}")
                except Exception as exc:
                    st.error(f"Failed for `{url}`: {exc}")

            if success_count == len(urls):
                status.update(label="All downloads complete!", state="complete")
            elif success_count > 0:
                status.update(
                    label=f"Completed {success_count}/{len(urls)} downloads",
                    state="complete",
                )
            else:
                status.update(label="Download failed", state="error")


# --- Session Library ---
st.subheader(f"Downloads ({len(st.session_state['history'])})")

filter_col, search_col = st.columns([1, 2])
with filter_col:
    media_filter = st.selectbox(
        "Filter by type",
        options=["All", "PDF", "Photo", "Video"],
        label_visibility="collapsed",
    )
with search_col:
    search_query = st.text_input(
        "Search filename",
        placeholder="Search saved files...",
        label_visibility="collapsed",
    ).strip().lower()

filtered_entries = []
for entry in st.session_state["history"]:
    media: DownloadedMedia = entry["media"]
    if media_filter != "All" and media.kind != media_filter.lower():
        continue
    if search_query and search_query not in media.filename.lower():
        continue
    filtered_entries.append(entry)

if not filtered_entries:
    st.info("No downloads yet in this session. Paste an Instagram URL above to start.")
else:
    cols = st.columns(3)
    for idx, entry in enumerate(filtered_entries):
        media: DownloadedMedia = entry["media"]
        with cols[idx % 3]:
            with st.container(border=True):
                label = media.kind.upper()
                if media.slide_count:
                    label += f" · {media.slide_count} slides"
                st.caption(f"**{label}** · {format_bytes(len(media.data))} · {entry['created_at']}")

                if media.kind == "photo":
                    st.image(media.data, use_container_width=True)
                elif media.kind == "video":
                    st.video(media.data)
                elif media.preview_image:
                    st.image(
                        media.preview_image,
                        caption="Slide 1 preview",
                        use_container_width=True,
                    )

                st.write(f"`{media.filename}`")
                st.download_button(
                    label=f"Download {media.kind.upper()}",
                    data=media.data,
                    file_name=media.filename,
                    mime=media.mime_type,
                    key=f"dl_{idx}_{media.filename}_{entry['created_at']}",
                    type="primary",
                    use_container_width=True,
                )
