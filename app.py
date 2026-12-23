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

    # Build your Render base URL dynamically (e.g., https://onrender.com)
    base_url = request.host_url.replace("http://", "https://")

    # Fast keyword search without solving 5 JS challenges at once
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
                        "stream_url": f"{base_url}watch?v={vid_id}",
                    })
                return jsonify({"results": results})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    # Direct URL pasted: extract single video stream
    return extract_single_stream(query, as_json=True)

@app.route("/watch", methods=["GET"])
def watch_video():
    vid_id = request.args.get("v", "").strip()
    if not vid_id:
        return "Missing video ID", 400
    # Pass just the 11-character video ID directly to yt-dlp (no URL needed)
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
