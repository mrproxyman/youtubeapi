import shutil
import yt_dlp
from flask import Flask, request, jsonify, redirect, Response
from flask_cors import CORS

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

node_path = shutil.which("node")

PLAYER_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>YouTube Streamer</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #121212; color: #fff; max-width: 820px; margin: 40px auto; padding: 0 20px; }
    .search-box { display: flex; gap: 10px; margin-bottom: 16px; }
    input { flex: 1; padding: 12px 14px; border-radius: 6px; border: 1px solid #333; background: #1e1e1e; color: #fff; font-size: 16px; }
    input:focus { outline: none; border-color: #ff0000; }
    button { padding: 12px 22px; border-radius: 6px; border: none; background: #ff0000; color: #fff; font-weight: bold; cursor: pointer; font-size: 16px; }
    button:disabled { background: #555; cursor: not-allowed; }
    #status { color: #bbb; margin-bottom: 18px; font-size: 14px; }
    .card { display: flex; gap: 16px; background: #1e1e1e; padding: 12px; border-radius: 8px; margin-bottom: 14px; align-items: center; border: 1px solid #2a2a2a; }
    .card img { width: 160px; height: 90px; object-fit: cover; border-radius: 4px; background: #000; flex-shrink: 0; }
    .card-info { flex: 1; min-width: 0; }
    .card-title { font-weight: bold; font-size: 16px; margin-bottom: 6px; line-height: 1.3; }
    .card-meta { font-size: 13px; color: #aaa; margin-bottom: 10px; }
    .open-btn { background: #007bff; color: #fff; text-decoration: none; padding: 8px 14px; border-radius: 4px; font-size: 14px; font-weight: bold; display: inline-block; }
    .open-btn:hover { background: #0066d6; }
  </style>
</head>
<body>
  <h2>YouTube Search & Stream</h2>
  <div class="search-box">
    <input type="text" id="searchInput" placeholder="Search YouTube or paste a YouTube video URL..." onkeydown="if(event.key==='Enter') runSearch()" />
    <button id="searchBtn" onclick="runSearch()">Search</button>
  </div>
  <div id="status">Ready.</div>
  <div id="results"></div>

  <script>
    async function runSearch() {
      const query = document.getElementById("searchInput").value.trim();
      const statusEl = document.getElementById("status");
      const resultsEl = document.getElementById("results");
      const btn = document.getElementById("searchBtn");
      if (!query) return;

      btn.disabled = true;
      statusEl.textContent = "Searching...";
      resultsEl.innerHTML = "";

      try {
        // Same-origin relative path: zero CORS issues!
        const res = await fetch(`/search?q=${encodeURIComponent(query)}`);
        const data = await res.json();

        if (!res.ok || data.error) {
          statusEl.textContent = "Error: " + (data.error || res.statusText);
          return;
        }
        if (!data.results || data.results.length === 0) {
          statusEl.textContent = "No videos found.";
          return;
        }

        statusEl.textContent = `Found ${data.results.length} result(s):`;
        data.results.forEach(item => {
          const card = document.createElement("div");
          card.className = "card";
          card.innerHTML = `
            <img src="${item.thumbnail}" alt="Thumbnail" />
            <div class="card-info">
              <div class="card-title">${escapeHtml(item.title)}</div>
              <div class="card-meta">Duration: ${escapeHtml(item.duration || "N/A")}</div>
              <a class="open-btn" href="${item.stream_url}" target="_blank" rel="noopener noreferrer">
                ▶ Open 720p Stream in New Tab
              </a>
            </div>
          `;
          resultsEl.appendChild(card);
        });
      } catch (err) {
        statusEl.textContent = "Request failed: " + err.message;
      } finally {
        btn.disabled = false;
      }
    }

    function escapeHtml(text) {
      const div = document.createElement("div");
      div.textContent = text;
      return div.innerHTML;
    }
  </script>
</body>
</html>"""

@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "node_found": bool(node_path)})

@app.route("/player", methods=["GET"])
def player_page():
    return Response(PLAYER_HTML, mimetype="text/html")

@app.route("/search", methods=["GET"])
def search_youtube():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Missing query parameter 'q'"}), 400

    if not query.startswith("http"):
        ydl_opts = {
            "quiet": True,
            "extract_flat": True,
            "noplaylist": True,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch5:{query}", download=False)
                results = []
                for entry in info.get("entries", []):
                    if not entry:
                        continue
                    vid_id = entry.get("id", "")
                    thumbnails = entry.get("thumbnails") or []
                    thumb_url = thumbnails[-1].get("url", "") if thumbnails else ""
                    results.append({
                        "title": entry.get("title", "Untitled"),
                        "thumbnail": thumb_url,
                        "duration": entry.get("duration_string", ""),
                        "stream_url": f"/watch?v={vid_id}",
                    })
                return jsonify({"results": results})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    return extract_single_stream(query, as_json=True)

@app.route("/watch", methods=["GET"])
def watch_video():
    vid_id = request.args.get("v", "").strip()
    if not vid_id:
        return "Missing video ID", 400
    return extract_single_stream(vid_id, as_json=False)

def extract_single_stream(target, as_json=True):
    ydl_opts = {
        "quiet": True,
        "format": "best[height<=720][ext=mp4]/best[height<=720]",
        "js_runtimes": {"node": {"path": node_path}} if node_path else {},
        "remote_components": ["ejs:github"],
        "noplaylist": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(target, download=False)
            stream_url = info.get("url", "")
            if not as_json:
                return redirect(stream_url, code=302)
            return jsonify({
                "results": [{
                    "title": info.get("title", "Untitled"),
                    "thumbnail": info.get("thumbnail", ""),
                    "duration": info.get("duration_string", ""),
                    "stream_url": stream_url,
                }]
            })
    except Exception as e:
        if not as_json:
            return f"Extraction error: {str(e)}", 500
        return jsonify({"error": str(e)}), 500
