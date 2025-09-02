from flask import Flask, jsonify, request, Response
import requests
from datetime import datetime
from textwrap import dedent

app = Flask(__name__)

NAGER_BASE = "https://date.nager.at/api/v3"

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "GlobalHolidayCalendar/1.0"})
TIMEOUT = 12  # seconds


@app.get("/")
def index():
    # Minimal single-page UI with a dropdown, year field and results table.
    html = dedent("""
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8"/>
      <meta name="viewport" content="width=device-width, initial-scale=1"/>
      <title>Bank Holiday Calendar</title>
      <style>
        :root { --bg:#0b1220; --card:#121a2b; --txt:#e6eefc; --muted:#a9b3c9; --accent:#4ea1ff; }
        *{box-sizing:border-box} body{margin:0;background:var(--bg);color:var(--txt);font:16px/1.45 system-ui,Segoe UI,Roboto,Arial}
        .wrap{max-width:920px;margin:40px auto;padding:20px}
        .card{background:var(--card);border:1px solid #1d2a46;border-radius:16px;padding:20px;box-shadow:0 10px 30px rgba(0,0,0,.3)}
        h1{margin:0 0 14px;font-size:26px}
        .row{display:flex;gap:12px;flex-wrap:wrap;align-items:flex-end;margin:6px 0 18px}
        label{display:block;font-size:13px;color:var(--muted);margin-bottom:6px}
        select,input,button{height:42px;border-radius:10px;border:1px solid #273a63;background:#0d1629;color:var(--txt);padding:0 12px}
        select,input{min-width:220px}
        button{background:var(--accent);border:none;color:#00122b;font-weight:700;cursor:pointer;padding:0 16px}
        button:disabled{opacity:.6;cursor:not-allowed}
        .note{font-size:13px;color:var(--muted);margin-top:6px}
        table{width:100%;border-collapse:separate;border-spacing:0 8px;margin-top:14px}
        th,td{text-align:left;padding:12px 14px}
        th{font-size:12px;color:var(--muted);border-bottom:1px solid #223156}
        tr{background:#0c1528;border-radius:10px}
        tr td:first-child{border-top-left-radius:10px;border-bottom-left-radius:10px}
        tr td:last-child{border-top-right-radius:10px;border-bottom-right-radius:10px}
        .pill{display:inline-block;padding:4px 8px;border-radius:999px;font-size:12px;border:1px solid #284372;background:#0b1c37}
        .error{margin-top:12px;color:#ff8a8a}
        .spinner{display:inline-block;width:16px;height:16px;border:2px solid #fff;border-top-color:transparent;border-radius:50%;animation:spin 1s linear infinite}
        @keyframes spin {to{transform:rotate(360deg)}}
      </style>
    </head>
    <body>
      <div class="wrap">
        <div class="card">
          <h1>Bank Holiday Calendar</h1>
          <div class="row">
            <div>
              <label for="country">Country</label>
              <select id="country" aria-label="Country"></select>
            </div>
            <div>
              <label for="year">Year</label>
              <input id="year" type="number" min="1970" max="2100" />
            </div>
            <div>
              <button id="fetchBtn">
                <span id="btnText">Get Holiday Calendar</span>
                <span id="btnSpin" class="spinner" style="display:none;margin-left:8px"></span>
              </button>
            </div>
          </div>
          <div class="note">Powered by the free <a href="https://date.nager.at" target="_blank" rel="noreferrer" style="color:#9ad1ff">Nager.Date Public Holidays API</a>. We prefer “Bank” holidays; if unavailable we show “Public” holidays.</div>
          <div id="error" class="error" role="alert" style="display:none"></div>
          <table>
            <thead>
              <tr><th style="width:160px">Date</th><th>Name</th><th style="width:180px">Type</th><th style="width:140px">Local Name</th></tr>
            </thead>
            <tbody id="rows"></tbody>
          </table>
        </div>
      </div>

      <script>
        const countrySel = document.getElementById('country');
        const yearInput = document.getElementById('year');
        const btn = document.getElementById('fetchBtn');
        const btnText = document.getElementById('btnText');
        const btnSpin = document.getElementById('btnSpin');
        const rows = document.getElementById('rows');
        const err = document.getElementById('error');

        function setLoading(v){
          btn.disabled = v;
          btnSpin.style.display = v ? 'inline-block' : 'none';
          btnText.textContent = v ? 'Fetching…' : 'Get Holiday Calendar';
        }
        function setError(msg){ err.style.display = msg ? 'block':'none'; err.textContent = msg || ''; }

        async function loadCountries(){
          try{
            const res = await fetch('/api/countries');
            if(!res.ok) throw new Error('Failed to load countries');
            const data = await res.json();
            data.forEach(c=>{
              const opt = document.createElement('option');
              opt.value = c.countryCode; opt.textContent = c.name;
              countrySel.appendChild(opt);
            });
            // Sensible defaults
            const guess = ['US','GB','IE','IN','CA','AU','SG','JP'];
            const pick = data.find(x=>guess.includes(x.countryCode)) || data[0];
            if(pick) countrySel.value = pick.countryCode;
            const now = new Date();
            yearInput.value = now.getFullYear();
          }catch(e){
            setError('Could not load countries. Please refresh.');
          }
        }

        function renderRows(items){
          rows.innerHTML = '';
          if(!items.length){
            const tr = document.createElement('tr');
            tr.innerHTML = '<td colspan="4" style="color:#a9b3c9">No holidays found for the selected filters.</td>';
            rows.appendChild(tr); return;
          }
          for(const h of items){
            const tr = document.createElement('tr');
            const types = (h.types && h.types.length) ? h.types.join(', ') : (h.type || '');
            tr.innerHTML = `
              <td>${h.date}</td>
              <td>${h.name}</td>
              <td><span class="pill">${types || '—'}</span></td>
              <td>${h.localName || '—'}</td>
            `;
            rows.appendChild(tr);
          }
        }

        async function fetchHolidays(){
          setError('');
          setLoading(true);
          try{
            const country = countrySel.value;
            const year = parseInt(yearInput.value, 10);
            const res = await fetch(`/api/holidays?country=${encodeURIComponent(country)}&year=${encodeURIComponent(year)}`);
            if(!res.ok){
              const text = await res.text();
              throw new Error(text || 'Error fetching holidays');
            }
            const data = await res.json();
            renderRows(data);
          }catch(e){
            setError(e.message || 'Something went wrong fetching holidays.');
          }finally{
            setLoading(false);
          }
        }

        btn.addEventListener('click', fetchHolidays);
        loadCountries();
      </script>
    </body>
    </html>
    """).strip()
    return Response(html, mimetype="text/html")


@app.get("/api/countries")
def countries():
    """
    Proxies Nager 'AvailableCountries' and returns as-is (sorted by name).
    """
    try:
        r = SESSION.get(f"{NAGER_BASE}/AvailableCountries", timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
        data.sort(key=lambda x: x.get("name",""))
        return jsonify(data)
    except requests.RequestException as e:
        return jsonify({"error": "Failed to fetch countries", "detail": str(e)}), 502


@app.get("/api/holidays")
def holidays():
    """
    Fetch holidays for a country/year.
    Prefers 'Bank' holidays (Nager 'types' includes 'Bank').
    If none exist, falls back to 'Public' holidays to ensure the calendar is useful.
    """
    country = (request.args.get("country") or "").upper().strip()
    year = request.args.get("year")
    if not country or len(country) != 2:
        return jsonify({"error": "Invalid or missing 'country' (2-letter ISO code expected)"}), 400
    try:
        year = int(year) if year else datetime.now().year
    except ValueError:
        return jsonify({"error": "Invalid 'year'"}), 400

    try:
        r = SESSION.get(f"{NAGER_BASE}/PublicHolidays/{year}/{country}", timeout=TIMEOUT)
        r.raise_for_status()
        items = r.json()  # list of {date, localName, name, countryCode, fixed, global, counties, launchYear, types, ...}
        # Prefer BANK holidays
        bank = [h for h in items if "types" in h and isinstance(h["types"], list) and any(t.lower() == "bank" for t in h["types"])]
        if bank:
            chosen = bank
        else:
            # Fallback to PUBLIC holidays
            public = [h for h in items if "types" in h and any(t.lower() == "public" for t in h["types"])] or items
            chosen = public

        # Normalize shape for the UI
        out = []
        for h in chosen:
            out.append({
                "date": h.get("date"),
                "name": h.get("name"),
                "localName": h.get("localName"),
                "types": h.get("types") or ([] if h.get("type") is None else [h.get("type")]),
                "global": h.get("global"),
            })
        # Sort by date ascending
        out.sort(key=lambda x: x.get("date") or "")
        return jsonify(out)
    except requests.HTTPError as e:
        status = e.response.status_code if e.response is not None else 502
        return jsonify({"error": "Upstream API error", "status": status}), 502
    except requests.RequestException as e:
        return jsonify({"error": "Failed to reach upstream API", "detail": str(e)}), 502


if __name__ == "__main__":
    # Run the app: python app.py
    app.run(host="0.0.0.0", port=8000, debug=True)
