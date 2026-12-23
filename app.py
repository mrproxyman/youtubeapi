import shutil
import yt_dlp
from flask import Flask, request, jsonify, redirect
from flask_cors import CORS

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

node_path = shutil.which("node")

@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response

@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "node_found": bool(node_path)})

@app.route("/search", methods=["GET"])
def search_youtube():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Missing query parameter 'q'"}), 400

    search_target = query if query.startswith("http") else f"ytsearch5:{query}"

    ydl_opts = {
        "quiet": True,
        "format": "best[height<=720][ext=mp4]/best[height<=720]",
        "js_runtimes": {"node": {"path": node_path}} if node_path else {},
        "remote_components": ["ejs:github"],
        "noplaylist": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(search_target, download=False)
            entries = info.get("entries", [info])
            results = []
            for entry in entries:
                if not entry:
                    continue
                results.append({
                    "title": entry.get("title", "Untitled"),
                    "thumbnail": entry.get("thumbnail", ""),
                    "duration": entry.get("duration_string", ""),
                    "stream_url": entry.get("url", ""),
                    "webpage_url": entry.get("webpage_url", ""),
                })
            return jsonify({"results": results})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
