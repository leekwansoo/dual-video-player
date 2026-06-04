from pathlib import Path
import base64
import mimetypes
import re
import shutil
import subprocess
from urllib.parse import parse_qs, urlparse

import streamlit as st
import streamlit.components.v1 as components



@st.cache_data(show_spinner=False)
def file_to_data_uri(path_str: str) -> str:
	"""Convert a local video file to a data URI for HTML5 playback."""
	path = Path(path_str)
	mime = mimetypes.guess_type(path.name)[0] or "video/mp4"
	encoded = base64.b64encode(path.read_bytes()).decode("ascii")
	return f"data:{mime};base64,{encoded}"


def extract_google_drive_file_id(url: str) -> str | None:
	"""Extract file id from a Google Drive URL."""
	parsed = urlparse(url.strip())
	if "drive.google.com" not in parsed.netloc:
		return None

	file_match = re.search(r"/file/d/([^/]+)", parsed.path)
	if file_match:
		return file_match.group(1)

	query = parse_qs(parsed.query)
	return query.get("id", [None])[0]


def render_video(source: str, repeat: bool, source_type: str = "standard") -> None:
	"""Render a video using st.video or a loop-enabled HTML5 player."""
	if not source or not source.strip():
		st.warning("Enter a valid video URL.")
		return

	clean_source = source.strip()

	if source_type == "gdrive_preview":
		html = f"""
		<iframe src="{clean_source}" width="100%" height="440" allow="autoplay; fullscreen" allowfullscreen></iframe>
		"""
		components.html(html, height=460)
		if repeat:
			st.caption("Repeat is not supported for Google Drive embed player.")
		return

	if not repeat:
		st.video(clean_source)
		return

	source_path = Path(clean_source)
    
	src = file_to_data_uri(clean_source) if source_path.exists() else clean_source
	html = f"""
	<video controls loop style="width:100%; max-height:420px;" preload="metadata">
		<source src="{src}">
		Your browser does not support the video tag.
	</video>
	"""
	components.html(html, height=440)


def normalize_web_video_url(url: str) -> tuple[str, str | None, str]:
	"""Normalize known share links and return source plus rendering type."""
	clean_url = url.strip()
	file_id = extract_google_drive_file_id(clean_url)
	if file_id:
		preview = f"https://drive.google.com/file/d/{file_id}/preview"
		return preview, "Google Drive link detected. Using embedded Drive preview player.", "gdrive_preview"

	return clean_url, None, "standard"


st.set_page_config(page_title="Dual Video Player", layout="wide")
st.title("Dual Video Player")
st.caption("Native VLC cannot be embedded directly in modern browsers. This app supports in-page playback and desktop VLC launch.")

media_dir = Path("media")
local_files = []
if media_dir.exists():
	local_files = [
		p for p in media_dir.iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".webm", ".ogg", ".mov", ".mkv"}
	]

source_mode = st.radio("Source", ["Web URL", "Local file"], horizontal=True)
repeat_enabled = st.toggle("Repeat (loop)", value=False)

if source_mode == "Web URL":
	default_web_url = "https://naver.me/5xgZj61h"
	if "web_url_input" not in st.session_state:
		st.session_state.web_url_input = default_web_url
	if "loaded_web_url" not in st.session_state:
		st.session_state.loaded_web_url = default_web_url

	st.text_input("Video URL", key="web_url_input")
	load_col, clear_col = st.columns(2)
	with load_col:
		if st.button("Try load", use_container_width=True):
			st.session_state.loaded_web_url = st.session_state.web_url_input.strip()
	with clear_col:
		if st.button("Clear", use_container_width=True):
			st.session_state.web_url_input = ""
			st.session_state.loaded_web_url = ""

	active_web_url = st.session_state.loaded_web_url
	if not active_web_url:
		st.info("Enter a URL and click Try load.")
	video_source, normalized_message, web_source_type = normalize_web_video_url(active_web_url) if active_web_url else ("", None, "standard")
	if normalized_message:
		st.info(normalized_message)
	if active_web_url and not active_web_url.lower().startswith(("http://", "https://")):
		st.warning("Web URL must start with http:// or https://")
	player_sources = [video_source]
	player_source_types = [web_source_type]
else:
	if not local_files:
		st.warning("No supported video files found in ./media")
		st.stop()
	col_left, col_right = st.columns(2)
	with col_left:
		selected_left = st.selectbox(
			"Choose local video (Left)",
			options=local_files,
			index=0,
			format_func=lambda p: p.name,
			key="left_video",
		)
	with col_right:
		default_right_index = 1 if len(local_files) > 1 else 0
		selected_right = st.selectbox(
			"Choose local video (Right)",
			options=local_files,
			index=default_right_index,
			format_func=lambda p: p.name,
			key="right_video",
		)

	player_sources = [str(selected_left), str(selected_right)]
	player_source_types = ["standard", "standard"]
	video_source = player_sources[0]

st.subheader("In-app Player")
if source_mode == "Local file":
	left_player, right_player = st.columns(2)
	with left_player:
		render_video(player_sources[0], repeat_enabled, player_source_types[0])
	with right_player:
		render_video(player_sources[1], repeat_enabled, player_source_types[1])
else:
	render_video(player_sources[0], repeat_enabled, player_source_types[0])

