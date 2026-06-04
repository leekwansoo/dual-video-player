from pathlib import Path
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import html
import mimetypes
import threading
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

import streamlit as st


SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8765


def build_player_html(left_name: str, right_name: str, repeat: bool) -> str:
	"""Build the iframe HTML page for dual playback and controls."""
	loop_attr = "loop" if repeat else ""
	left_src = f"/media/{quote(left_name)}"
	right_src = f"/media/{quote(right_name)}"
	left_safe = html.escape(left_src, quote=True)
	right_safe = html.escape(right_src, quote=True)

	return f"""
	<!doctype html>
	<html>
	<head>
		<meta charset="utf-8">
		<meta name="viewport" content="width=device-width, initial-scale=1">
		<title>Dual Video Player</title>
		<style>
			:root {{
				color-scheme: light;
			}}
			body {{
				margin: 0;
				padding: 10px;
				font-family: "Segoe UI", sans-serif;
				background: #f8fafc;
			}}
			.player-shell {{
				border: 1px solid #d9dde3;
				border-radius: 12px;
				padding: 10px;
				background: linear-gradient(135deg, #f8fafc 0%, #eef3f9 100%);
			}}
			.player-shell:fullscreen,
			.player-shell:-webkit-full-screen {{
				width: 100vw;
				height: 100vh;
				box-sizing: border-box;
				border-radius: 0;
				padding: 12px;
				display: flex;
				flex-direction: column;
				gap: 8px;
			}}
			.video-row {{
				display: grid;
				grid-template-columns: 1fr 1fr;
				gap: 10px;
			}}
			.player-shell:fullscreen .video-row,
			.player-shell:-webkit-full-screen .video-row {{
				flex: 1;
				min-height: 0;
			}}
			video {{
				width: 100%;
				height: 360px;
				object-fit: contain;
				background: #000;
				border-radius: 8px;
			}}
			.player-shell:fullscreen video,
			.player-shell:-webkit-full-screen video {{
				height: 100%;
				max-height: none;
			}}
			.controls {{
				display: flex;
				gap: 8px;
				margin-top: 10px;
				flex-wrap: wrap;
			}}
			button {{
				border: none;
				border-radius: 8px;
				padding: 8px 12px;
				font-size: 13px;
				font-weight: 600;
				cursor: pointer;
				color: #fff;
				background: #0f766e;
			}}
			button.secondary {{
				background: #475569;
			}}
			.status {{
				font-size: 12px;
				color: #334155;
				margin-left: auto;
				display: flex;
				align-items: center;
			}}
			.hint {{
				margin-top: 8px;
				font-size: 12px;
				color: #475569;
			}}
			@media (max-width: 900px) {{
				.video-row {{
					grid-template-columns: 1fr;
				}}
				video {{
					height: 240px;
				}}
			}}
		</style>
	</head>
	<body>
		<div id="dualShell" class="player-shell">
			<div class="video-row">
				<video id="leftVideo" controls {loop_attr} preload="metadata" src="{left_safe}"></video>
				<video id="rightVideo" controls {loop_attr} preload="metadata" src="{right_safe}"></video>
			</div>
			<div class="controls">
				<button id="toggleBtn">Play Both</button>
				<button id="linkBtn" class="secondary">Sync Mode: ON</button>
				<button id="syncBtn" class="secondary">Sync Now</button>
				<button id="fullBtn" class="secondary">Fullscreen</button>
				<div id="status" class="status">Ready</div>
			</div>
			<div class="hint">Shortcuts: Space play/pause, S sync, F fullscreen, U sync mode on/off</div>
		</div>

		<script>
			const left = document.getElementById('leftVideo');
			const right = document.getElementById('rightVideo');
			const toggleBtn = document.getElementById('toggleBtn');
			const linkBtn = document.getElementById('linkBtn');
			const syncBtn = document.getElementById('syncBtn');
			const fullBtn = document.getElementById('fullBtn');
			const status = document.getElementById('status');
			const shell = document.getElementById('dualShell');
			let linkedMode = true;

			function updateStatus(message) {{
				status.textContent = message;
			}}

			function updateLinkButton() {{
				linkBtn.textContent = linkedMode ? 'Sync Mode: ON' : 'Sync Mode: OFF';
				linkBtn.style.background = linkedMode ? '#1d4ed8' : '#6b7280';
			}}

			function syncToLeft() {{
				const target = Number.isFinite(left.currentTime) ? left.currentTime : 0;

				const applySync = () => {{
					const safeTarget = Number.isFinite(target) ? target : 0;
					try {{
						right.currentTime = safeTarget;
					}} catch (error) {{
						updateStatus('Sync failed: target time not seekable yet');
						return;
					}}
					if (!left.paused && right.paused) {{
						right.play().catch(() => null);
					}}
					updateStatus(`Synced at ${{safeTarget.toFixed(2)}}s`);
				}};

				if (right.readyState < 1) {{
					right.addEventListener('loadedmetadata', applySync, {{ once: true }});
					updateStatus('Waiting for right video metadata...');
					return;
				}}

				applySync();
			}}

			function playBoth() {{
				if (linkedMode) {{
					syncToLeft();
				}}
				Promise.allSettled([left.play(), right.play()]).then(() => {{
					toggleBtn.textContent = 'Pause Both';
					updateStatus('Playing');
				}});
			}}

			function pauseBoth() {{
				left.pause();
				right.pause();
				toggleBtn.textContent = 'Play Both';
				updateStatus('Paused');
			}}

			function togglePlayPause() {{
				const bothPaused = left.paused && right.paused;
				if (bothPaused) {{
					playBoth();
				}} else {{
					pauseBoth();
				}}
			}}

			async function toggleFullscreen() {{
				if (!document.fullscreenElement) {{
					await shell.requestFullscreen();
					updateStatus('Fullscreen on');
				}} else {{
					await document.exitFullscreen();
					updateStatus('Fullscreen off');
				}}
			}}

			toggleBtn.addEventListener('click', () => {{
				togglePlayPause();
			}});

			linkBtn.addEventListener('click', () => {{
				linkedMode = !linkedMode;
				updateLinkButton();
				updateStatus(linkedMode ? 'Sync mode enabled' : 'Unsynced mode enabled');
			}});

			syncBtn.addEventListener('click', syncToLeft);

			fullBtn.addEventListener('click', async () => {{
				await toggleFullscreen();
			}});

			document.addEventListener('keydown', async (event) => {{
				const tag = (document.activeElement && document.activeElement.tagName || '').toLowerCase();
				const isTypingTarget = tag === 'input' || tag === 'textarea' || (document.activeElement && document.activeElement.isContentEditable);
				if (isTypingTarget) {{
					return;
				}}

				if (event.code === 'Space') {{
					event.preventDefault();
					togglePlayPause();
					return;
				}}

				if (event.key === 's' || event.key === 'S') {{
					event.preventDefault();
					syncToLeft();
					return;
				}}

				if (event.key === 'f' || event.key === 'F') {{
					event.preventDefault();
					await toggleFullscreen();
					return;
				}}

				if (event.key === 'u' || event.key === 'U') {{
					event.preventDefault();
					linkedMode = !linkedMode;
					updateLinkButton();
					updateStatus(linkedMode ? 'Sync mode enabled' : 'Unsynced mode enabled');
				}}
			}});

			left.addEventListener('play', () => {{
				if (!linkedMode) return;
				if (right.paused) right.play().catch(() => null);
				toggleBtn.textContent = 'Pause Both';
			}});

			left.addEventListener('pause', () => {{
				if (!linkedMode) return;
				if (!right.paused) right.pause();
				toggleBtn.textContent = 'Play Both';
			}});

			right.addEventListener('play', () => {{
				if (!linkedMode) return;
				if (left.paused) left.play().catch(() => null);
				toggleBtn.textContent = 'Pause Both';
			}});

			right.addEventListener('pause', () => {{
				if (!linkedMode) return;
				if (!left.paused) left.pause();
				toggleBtn.textContent = 'Play Both';
			}});

			updateLinkButton();
		</script>
	</body>
	</html>
	"""


class DualPlayerRequestHandler(BaseHTTPRequestHandler):
	"""Serve dual-player page and local media files for iframe playback."""

	media_dir = Path("media")

	def do_GET(self) -> None:
		parsed = urlparse(self.path)
		if parsed.path == "/":
			query = parse_qs(parsed.query)
			left = query.get("left", [""])[0]
			right = query.get("right", [""])[0]
			repeat = query.get("repeat", ["0"])[0] == "1"
			if not left or not right:
				self.send_error(HTTPStatus.BAD_REQUEST, "Missing left/right query parameters")
				return

			html_page = build_player_html(left, right, repeat)
			payload = html_page.encode("utf-8")
			self.send_response(HTTPStatus.OK)
			self.send_header("Content-Type", "text/html; charset=utf-8")
			self.send_header("Content-Length", str(len(payload)))
			self.end_headers()
			self.wfile.write(payload)
			return

		if parsed.path.startswith("/media/"):
			raw_name = unquote(parsed.path.removeprefix("/media/"))
			file_name = Path(raw_name).name
			file_path = self.media_dir / file_name
			if not file_path.exists() or not file_path.is_file():
				self.send_error(HTTPStatus.NOT_FOUND, "Media file not found")
				return

			mime = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
			file_size = file_path.stat().st_size
			range_header = self.headers.get("Range")

			if range_header and range_header.startswith("bytes="):
				range_value = range_header.removeprefix("bytes=").strip()
				start_str, _, end_str = range_value.partition("-")
				try:
					if start_str:
						start = int(start_str)
						end = int(end_str) if end_str else file_size - 1
					else:
						suffix_len = int(end_str)
						start = max(file_size - suffix_len, 0)
						end = file_size - 1
				except ValueError:
					self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "Invalid range")
					return

				if start < 0 or end >= file_size or start > end:
					self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "Range out of bounds")
					return

				length = end - start + 1
				self.send_response(HTTPStatus.PARTIAL_CONTENT)
				self.send_header("Content-Type", mime)
				self.send_header("Accept-Ranges", "bytes")
				self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
				self.send_header("Content-Length", str(length))
				self.send_header("Cache-Control", "no-cache")
				self.end_headers()

				try:
					with file_path.open("rb") as f:
						f.seek(start)
						remaining = length
						while remaining > 0:
							chunk = f.read(min(65536, remaining))
							if not chunk:
								break
							self.wfile.write(chunk)
							remaining -= len(chunk)
				except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
					pass  # Browser cancelled the request (e.g. seek), safe to ignore.
				return

			self.send_response(HTTPStatus.OK)
			self.send_header("Content-Type", mime)
			self.send_header("Accept-Ranges", "bytes")
			self.send_header("Content-Length", str(file_size))
			self.send_header("Cache-Control", "no-cache")
			self.end_headers()
			try:
				with file_path.open("rb") as f:
					while True:
						chunk = f.read(65536)
						if not chunk:
							break
						self.wfile.write(chunk)
			except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
				pass  # Browser cancelled the request (e.g. seek), safe to ignore.
			return

		self.send_error(HTTPStatus.NOT_FOUND, "Not found")

	def log_message(self, format: str, *args) -> None:
		# Silence noisy request logs in Streamlit console.
		return


@st.cache_resource
def start_dual_player_server(media_dir: Path) -> str:
	"""Start local HTTP server once and return its base URL."""
	DualPlayerRequestHandler.media_dir = media_dir.resolve()
	server = ThreadingHTTPServer((SERVER_HOST, SERVER_PORT), DualPlayerRequestHandler)
	thread = threading.Thread(target=server.serve_forever, daemon=True)
	thread.start()
	return f"http://{SERVER_HOST}:{SERVER_PORT}"


st.set_page_config(page_title="Dual Video Player", layout="wide")
st.title("Dual Video Player")
st.caption("Select two local videos and control both players together.")

media_dir = Path("media")
if not media_dir.exists():
	st.error("The media folder was not found.")
	st.stop()

local_files = [
	p for p in media_dir.iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".webm", ".ogg", ".mov", ".mkv"}
]

if not local_files:
	st.warning("No supported video files found in ./media")
	st.stop()

repeat_enabled = st.toggle("Repeat (loop)", value=False)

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

server_base_url = start_dual_player_server(media_dir)
query = urlencode(
	{
		"left": selected_left.name,
		"right": selected_right.name,
		"repeat": "1" if repeat_enabled else "0",
	}
)

st.subheader("Dual Video Player")
st.iframe(f"{server_base_url}/?{query}", height=620)
