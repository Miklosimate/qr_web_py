from flask import Flask, render_template_string, request
import qrcode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image, ImageDraw, ImageFont
import io
import base64
import textwrap

app = Flask(__name__)
application = app  # <-- Passenger WSGI entry point

# Security-related configuration
# Limit maximum request size to 5 MB to avoid DoS via huge uploads
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

# Limit description length to avoid excessive memory/CPU usage
MAX_DESCRIPTION_LENGTH = 500

# Limit logo image dimensions
MAX_LOGO_WIDTH = 2000
MAX_LOGO_HEIGHT = 2000


HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>QR Code Generator</title>
    <style>
        :root {
            --bg0: #071226;
            --bg1: #0b2147;
            --surface: rgba(255, 255, 255, 0.06);
            --surface-2: rgba(255, 255, 255, 0.10);
            --text: #eaf2ff;
            --muted: rgba(234, 242, 255, 0.72);
            --border: rgba(255, 255, 255, 0.14);
            --shadow: 0 18px 55px rgba(0,0,0,0.35);
            --primary: #60a5fa;
            --primary-hover: #93c5fd;
            --ring: rgba(96, 165, 250, 0.28);
            --link: #7dd3fc;
        }
        * { box-sizing: border-box; }
        body {
            font-family: Arial, sans-serif;
            margin:0;
            color:var(--text);
            background:
                radial-gradient(900px 520px at 20% 0%, rgba(96,165,250,0.14), transparent 60%),
                linear-gradient(180deg, var(--bg1), var(--bg0));
        }
        .container {
            max-width: 1100px;
            margin: 0 auto;
            padding: 22px;
            background: transparent;
            min-height: 100vh;
        }
        h1 { text-align:center; font-size:1.75rem; margin: 12px 0 22px; letter-spacing:0.2px; }
        a { color: var(--link); }

        .flex { display:grid; grid-template-columns: 1fr 1fr; gap: 22px; align-items:start; }
        .form-section, .preview-section { min-width: 0; }

        .form-section form { max-width: 560px; }
        .preview-section { position: sticky; top: 18px; align-self: start; }

        .window {
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 18px;
            box-shadow: var(--shadow);
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            overflow: hidden;
        }
        .window-header {
            display:flex;
            align-items:center;
            justify-content: center;
            padding: 12px 14px;
            background: rgba(255,255,255,0.04);
            border-bottom: 1px solid rgba(255,255,255,0.10);
        }
        .window-title { font-weight: 800; font-size: 0.95rem; color: var(--muted); letter-spacing:0.2px; }
        .window-body { padding: 14px; }

        label { font-weight: 700; font-size: 0.92rem; display:block; margin: 0 0 6px; color: var(--muted); }
        input[type="text"], input[type="password"], select, textarea {
            width:100%;
            padding: 11px 12px;
            margin: 0 0 14px 0;
            font-size: 1rem;
            border: 1px solid rgba(255,255,255,0.14);
            border-radius: 10px;
            background: rgba(3, 10, 26, 0.55);
            color: var(--text);
            outline: none;
        }
        input[type="text"]:focus, input[type="password"]:focus, select:focus, textarea:focus {
            border-color: var(--primary);
            box-shadow: 0 0 0 4px var(--ring);
        }
        input[type="file"] { color: var(--muted); }
        select { color: var(--text); }
        option { color: #0b1324; }
        textarea { height:90px; resize:vertical; }

        .qr-preview { text-align:center; margin-top: 10px; }
        .preview-section h3 { text-align:center; margin: 0 0 12px; color: var(--muted); font-weight: 800; }
        img { max-width:100%; height:auto; }

        button {
            padding: 12px 16px;
            background: rgba(96,165,250,0.92);
            color: #061127;
            border: 1px solid rgba(255,255,255,0.18);
            border-radius: 10px;
            cursor: pointer;
            font-size: 1rem;
            font-weight: 700;
            width: 100%;
            max-width: 320px;
        }
        button:hover { background: rgba(147,197,253,0.95); }
        button:active { transform: translateY(1px); }

        .button-row { display:flex; flex-wrap:wrap; gap:10px; justify-content:center; margin-top: 12px; }
        .button-row a { text-decoration:none; }
        .button-row button { width: auto; max-width: none; }

        .mode-toggle { display:flex; gap:10px; margin: 0 0 12px; flex-wrap: wrap; }
        .toggle-option {
            display:flex;
            align-items:center;
            gap: 8px;
            padding: 8px 12px;
            border: 1px solid rgba(255,255,255,0.14);
            border-radius: 999px;
            cursor:pointer;
            font-size: 0.95rem;
            user-select: none;
            background: rgba(3, 10, 26, 0.35);
        }
        .toggle-option input { margin:0; }

        .qr-preview img { border: 1px solid rgba(255,255,255,0.14) !important; border-radius: 14px; padding: 12px !important; background: rgba(255,255,255,0.08); box-shadow: 0 18px 55px rgba(0,0,0,0.35); }

        .field-stack { position: relative; padding-left: 14px; }
        .field { position: relative; padding-left: 0; }
        .field::before {
            content: "";
            position: absolute;
            left: -14px;
            top: 16px;
            width: 6px;
            height: 6px;
            border-radius: 999px;
            background: rgba(234,242,255,0.55);
        }
        .field::after {
            content: "";
            position: absolute;
            left: -11px;
            top: 28px;
            bottom: -10px;
            width: 2px;
            background: linear-gradient(180deg, rgba(234,242,255,0.22), rgba(234,242,255,0.0));
        }
        .field:last-child::after { display:none; }
        .field input[type="text"], .field input[type="password"], .field select, .field textarea, .field input[type="file"] { margin-bottom: 16px; }
        @media (max-width: 768px) {
            .flex { grid-template-columns: 1fr; }
            .container { min-height:auto; padding: 16px; }
            .preview-section { position: static; }
            .form-section form { max-width: none; }
        }
    </style>
</head>
<body>
<div class="container">
    <h1>QR Code Generator</h1>

    <div class="flex">
        <div class="form-section">
            <div class="window">
                <div class="window-header">
                    <div class="window-title">Settings</div>
                </div>
                <div class="window-body">
                    <form method="post" enctype="multipart/form-data">
                        <div class="field-stack">
                            <div class="field">
                                <label>Mode</label>
                                <div class="mode-toggle">
                                    <label class="toggle-option">
                                        <input type="radio" name="mode_choice" value="link" {% if mode == 'link' %}checked{% endif %} onclick="setMode('link')">
                                        <span>Link / Text</span>
                                    </label>
                                    <label class="toggle-option">
                                        <input type="radio" name="mode_choice" value="wifi" {% if mode == 'wifi' %}checked{% endif %} onclick="setMode('wifi')">
                                        <span>WiFi</span>
                                    </label>
                                </div>
                                <input type="hidden" name="mode" id="mode-input" value="{{ mode or 'link' }}">
                            </div>

                            <div class="field" id="content-field">
                                <label>QR Content</label>
                                <input type="text" name="content" placeholder="URL / text" value="{{ content or '' }}">
                            </div>

                            <div id="wifi-fields">
                                <div class="field">
                                    <label>WiFi SSID</label>
                                    <input type="text" name="ssid" placeholder="Optional" value="{{ ssid or '' }}">
                                </div>

                                <div class="field">
                                    <label>WiFi Password</label>
                                    <input type="password" name="wifi_password" value="{{ wifi_password or '' }}">
                                </div>

                                <div class="field">
                                    <label>WiFi Security</label>
                                    <select name="security">
                                        <option value="WPA" {% if security == 'WPA' %}selected{% endif %}>WPA/WPA2</option>
                                        <option value="WEP" {% if security == 'WEP' %}selected{% endif %}>WEP</option>
                                        <option value="nopass" {% if security == 'nopass' %}selected{% endif %}>No password</option>
                                    </select>
                                </div>
                            </div>

                            <div class="field">
                                <label>Logo / image in the middle</label>
                                <input type="file" name="logo" accept="image/*">
                            </div>
                        </div>

                        <button type="submit">Generate QR</button>
                    </form>
                </div>
            </div>
        </div>

        <div class="preview-section">
            <div class="window">
                <div class="window-header">
                    <div class="window-title">Preview</div>
                </div>
                <div class="window-body">
                    {% if img_data %}
                        <div class="qr-preview">
                            <img src="data:image/png;base64,{{ img_data }}" style="max-width:100%; border:1px solid #ddd; padding:8px; background:#fff;">
                            <div class="button-row">
                                <a href="data:image/png;base64,{{ img_data }}" download="qr.png">
                                    <button type="button">Save as PNG</button>
                                </a>
                                <button type="button" onclick="copyQrImage()">Copy QR to clipboard</button>
                            </div>
                        </div>
                    {% else %}
                        <p style="margin:0; color: var(--muted); text-align:center;">No QR generated yet.</p>
                    {% endif %}
                </div>
            </div>
        </div>
    </div>
</div>
<script>
    function updateModeUI(mode) {
        var wifiFields = document.getElementById('wifi-fields');
        if (wifiFields) {
            wifiFields.style.display = (mode === 'wifi') ? 'block' : 'none';
        }
        var contentField = document.getElementById('content-field');
        if (contentField) {
            contentField.style.display = (mode === 'wifi') ? 'none' : 'block';
        }
    }

    function setMode(mode) {
        var hidden = document.getElementById('mode-input');
        if (hidden) {
            hidden.value = mode;
        }
        updateModeUI(mode);
    }

    window.addEventListener('DOMContentLoaded', function() {
        var hidden = document.getElementById('mode-input');
        var initialMode = hidden && hidden.value ? hidden.value : 'link';
        var radio = document.querySelector('input[name="mode_choice"][value="' + initialMode + '"]');
        if (radio) {
            radio.checked = true;
        }
        updateModeUI(initialMode);
    });

    function dataUrlToBlob(dataUrl) {
        var parts = dataUrl.split(',');
        if (parts.length < 2) {
            return null;
        }
        var mimeMatch = parts[0].match(/:(.*?);/);
        var mime = mimeMatch && mimeMatch[1] ? mimeMatch[1] : 'image/png';
        var bstr = atob(parts[1]);
        var n = bstr.length;
        var u8 = new Uint8Array(n);
        while (n--) {
            u8[n] = bstr.charCodeAt(n);
        }
        return new Blob([u8], { type: mime });
    }

    function copyQrImage() {
        var img = document.querySelector('.qr-preview img');
        if (!img || !img.src) {
            alert('No QR code to copy.');
            return;
        }

        if (!navigator.clipboard || !navigator.clipboard.write) {
            alert('Your browser does not support copying images to the clipboard. Try right-click → Copy Image instead.');
            return;
        }

        var src = img.src;
        var copyPromise;

        if (src.startsWith('data:')) {
            var blob = dataUrlToBlob(src);
            if (!blob) {
                alert('Could not read QR image for copying.');
                return;
            }
            try {
                var item = new ClipboardItem({ [blob.type]: blob });
                copyPromise = navigator.clipboard.write([item]);
            } catch (e) {
                console.error('Clipboard image copy failed', e);
                alert('Copy to clipboard failed in this browser.');
                return;
            }
        } else {
            copyPromise = fetch(src)
                .then(function (res) { return res.blob(); })
                .then(function (blob) {
                    var item = new ClipboardItem({ [blob.type]: blob });
                    return navigator.clipboard.write([item]);
                });
        }

        copyPromise.then(function () {
            // You can uncomment this if you want a visible confirmation:
            // alert('QR image copied to clipboard.');
        }).catch(function (err) {
            console.error('Clipboard write failed', err);
            alert('Copy to clipboard failed: ' + err);
        });
    }
</script>
</body>
</html>
"""


def generate_qr(content: str, logo: Image.Image | None = None) -> Image.Image:
    qr = qrcode.QRCode(
        error_correction=ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(content)
    qr.make(fit=True)

    base = qr.make_image(fill_color="black", back_color="white").convert("RGBA")
    w, h = base.size

    if logo:
        try:
            # Ensure logo is a reasonable size
            if logo.width > MAX_LOGO_WIDTH or logo.height > MAX_LOGO_HEIGHT:
                logo.thumbnail((MAX_LOGO_WIDTH, MAX_LOGO_HEIGHT))

            logo = logo.convert("RGBA")
            logo.thumbnail((int(w * 0.25), int(h * 0.25)))
            lw, lh = logo.size
            base.paste(logo, ((w - lw) // 2, (h - lh) // 2), logo)
        except Exception:
            # In case of any issue with the uploaded image, just skip the logo
            logo = None

    return base


def img_to_b64(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


@app.route("/", methods=["GET", "POST"])
def index():
    content = ''
    ssid = ''
    pwd = ''
    security = 'WPA'
    mode = 'link'

    img_data = None
    qr_content = ""

    if request.method == "POST":
        content = request.form.get("content", "").strip()
        ssid = request.form.get("ssid", "").strip()
        pwd = request.form.get("wifi_password", "")
        security = request.form.get("security", "WPA")
        mode = request.form.get('mode', 'link')

        # Prepare content automatically
        if mode == 'wifi':
            if ssid:
                t = "nopass" if security == "nopass" else security
                wifi = f"WIFI:T:{t};S:{ssid};"
                if security != "nopass":
                    wifi += f"P:{pwd};"
                wifi += ";;"
                content = wifi
        # else mode == 'link' → content stays as typed

        qr_content = content

        # Logo file (defensive handling)
        logo_file = request.files.get("logo")
        logo = None
        if logo_file and logo_file.filename:
            try:
                # Read into Pillow and verify it's a valid image
                logo = Image.open(logo_file.stream)
                logo.verify()
                # Re-open after verify because verify() can leave the file in an unusable state
                logo_file.stream.seek(0)
                logo = Image.open(logo_file.stream)
            except Exception:
                logo = None

        if content:
            try:
                qr = generate_qr(content, logo)
                img_data = img_to_b64(qr)
            except Exception:
                img_data = None

    return render_template_string(
        HTML_TEMPLATE,
        img_data=img_data,
        qr_content=qr_content,
        content=content if request.method == 'POST' else '',
        ssid=ssid if request.method == 'POST' else '',
        wifi_password=pwd if request.method == 'POST' else '',
        security=security if request.method == 'POST' else 'WPA',
        mode=mode if request.method == 'POST' else 'link',
    )


if __name__ == "__main__":
    app.run()
