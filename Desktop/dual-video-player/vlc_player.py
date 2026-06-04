from pathlib import Path
import base64
import mimetypes
import shutil
import subprocess

import streamlit as st
import streamlit.components.v1 as components


def find_vlc_command() -> str | None:
	"""Return a VLC executable path if available on this machine."""
	if shutil.which("vlc"):
		return "vlc"

	common_windows_paths = [
		Path("C:/Program Files/VideoLAN/VLC/vlc.exe"),
		Path("C:/Program Files (x86)/VideoLAN/VLC/vlc.exe"),
	]
	for candidate in common_windows_paths:
		if candidate.exists():
			return str(candidate)

	return None


@st.cache_data(show_spinner=False)
def file_to_data_uri(path_str: str) -> str:
	"""Convert a local video file to a data URI for HTML5 playback."""
	path = Path(path_str)
	mime = mimetypes.guess_type(path.name)[0] or "video/mp4"
	encoded = base64.b64encode(path.read_bytes()).decode("ascii")
	return f"data:{mime};base64,{encoded}"


def render_video(source: str, repeat: bool) -> None:
	"""Render a video using st.video or a loop-enabled HTML5 player."""
	if not repeat:
		st.video(source)
		return

	source_path = Path(source)
	src = file_to_data_uri(source) if source_path.exists() else source
	html = f"""
	<video controls loop style="width:100%; max-height:420px;" preload="metadata">
		<source src="{src}">
		Your browser does not support the video tag.
	</video>
	"""
	components.html(html, height=440)


def launch_in_vlc(video_sources: list[str]) -> None:
	"""Launch one or more sources in desktop VLC."""
	vlc_cmd = find_vlc_command()
	if not vlc_cmd:
		st.error("VLC executable not found. Install VLC or add it to PATH.")
		return

	try:
		for source in video_sources:
			subprocess.Popen([vlc_cmd, source])
		st.success("Launched VLC.")
	except Exception as exc:
		st.error(f"Failed to launch VLC: {exc}")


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
	video_source = st.text_input("Video URL", value="https://naver.me/5xgZj61h")
	player_sources = [video_source]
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
	video_source = player_sources[0]

st.subheader("In-app Player")
if source_mode == "Local file":
	left_player, right_player = st.columns(2)
	with left_player:
		render_video(player_sources[0], repeat_enabled)
	with right_player:
		render_video(player_sources[1], repeat_enabled)
else:
	render_video(player_sources[0], repeat_enabled)

st.subheader("Open in Desktop VLC")
if source_mode == "Local file":
	vlc_col_left, vlc_col_right, vlc_col_both = st.columns(3)
	with vlc_col_left:
		if st.button("Play Left in VLC"):
			launch_in_vlc([player_sources[0]])
	with vlc_col_right:
		if st.button("Play Right in VLC"):
			launch_in_vlc([player_sources[1]])
	with vlc_col_both:
		if st.button("Play Both in VLC"):
			launch_in_vlc(player_sources)
else:
	if st.button("Play in VLC"):
		launch_in_vlc([video_source])
