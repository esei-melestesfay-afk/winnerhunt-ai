import os
import re
import json
import sqlite3
import hashlib
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
from anthropic import Anthropic

app = Flask(__name__)
CORS(app)

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "winner2026")

client = Anthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else None

DB_NAME = "winnerhunt.db"


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def normalize_name(name):
    name = (name or "").lower().strip()
    name = re.sub(r"[^a-zåäö0-9\s-]", "", name)
    name = re.sub(r"\s+", " ", name)
    return name


def product_key(name):
    clean = normalize_name(name)
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:24]


def safe_int(value, default=0):
    try:
        return int(value)
    except Exception:
        return default


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS scanned_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_key TEXT UNIQUE NOT NULL,
            product_name TEXT NOT NULL,
            country TEXT NOT NULL,
            niche TEXT NOT NULL,
            score INTEGER NOT NULL,
            problem_strength INTEGER NOT NULL,
            ad_signal INTEGER NOT NULL,
            need_score INTEGER NOT NULL,
            eu_fit INTEGER NOT NULL,
            risk TEXT NOT NULL,
            product_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS scan_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country TEXT NOT NULL,
            niche TEXT NOT NULL,
            keywords TEXT NOT NULL,
            result_count INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


init_db()


SYSTEM_PROMPT = """
Du är WinnerHunt AI, en extremt skarp produktresearcher för dropshipping och e-handel.

Ditt mål:
Hitta potentiella winning products för personer över 45 år.

Viktigaste principen:
Vi letar INTE efter slumpmässiga trendprodukter.
Vi letar efter produkter som löser starka vardagsproblem och som människor 45+ känner:
"Den här behöver jag i mitt liv."

Högsta prioritet:
1. Produkten löser ett starkt vardagsproblem.
2. Produkten passar personer över 45 år.
3. Produkten har stark köpdrivande motivation: smärta, komfort, trygghet, enklare vardag, sömn, rörlighet, hemhjälp.
4. Produkten har tydliga annonssignaler:
   - många aktiva annonser
   - lång aktiv tid
   - flera creatives/vinklar
   - samma produkt syns från samma brand
   - one-product-store-känsla
5. Produkten går rimligt att sälja i Sverige/EU.
6. Produkten är fysisk och enkel att förstå på 3 sekunder.

Viktigt om data:
Om riktig annonsdata inte finns i prompten ska du INTE låtsas att du har exakt Meta-data.
Du ska då skriva annonssignaler som research-estimat:
"Hög", "Medium" eller "Låg" baserat på typiska winning-product-mönster.
Om användaren har klistrat in riktig ad evidence ska du använda det.

Undvik alltid:
- kosttillskott
- medicinska claims
- läkemedel
- CBD
- nikotin
- alkohol
- vapen
- farliga produkter
- produkter som kräver starka hälsolöften
- produkter med hög reklamationsrisk
- produkter som bara är roliga/trendiga utan starkt problem

Svara alltid på svenska.
Returnera alltid ren JSON när du blir ombedd.
"""


HTML = """
<!DOCTYPE html>
<html lang="sv">
<head>
  <meta charset="UTF-8">
  <title>WinnerHunt AI</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">

  <style>
    * { box-sizing: border-box; }

    :root {
      --bg: #f4f7fb;
      --white: #ffffff;
      --text: #0f172a;
      --muted: #64748b;
      --line: #e2e8f0;
      --blue: #2563eb;
      --purple: #7c3aed;
      --green: #16a34a;
      --orange: #f97316;
      --red: #dc2626;
      --soft: #f1f5f9;
      --soft2: #f8fafc;
      --shadow: 0 18px 45px rgba(15, 23, 42, 0.08);
    }

    body {
      margin: 0;
      font-family: Arial, sans-serif;
      background:
        radial-gradient(circle at 10% 0%, rgba(37,99,235,0.12), transparent 30%),
        radial-gradient(circle at 90% 0%, rgba(124,58,237,0.12), transparent 30%),
        linear-gradient(180deg, #ffffff 0%, var(--bg) 55%, #eef2f7 100%);
      color: var(--text);
    }

    .login-wrap {
      min-height: 100vh;
      display: flex;
      justify-content: center;
      align-items: center;
      padding: 24px;
    }

    .login {
      width: 100%;
      max-width: 560px;
      background: white;
      border: 1px solid var(--line);
      border-radius: 34px;
      padding: 38px;
      box-shadow: var(--shadow);
    }

    .logo {
      width: 70px;
      height: 70px;
      border-radius: 24px;
      background: linear-gradient(135deg, var(--blue), var(--purple));
      color: white;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 34px;
      margin-bottom: 18px;
    }

    h1, h2, h3, p { margin-top: 0; }

    h1 {
      font-size: 36px;
      letter-spacing: -1.2px;
      margin-bottom: 8px;
    }

    p {
      color: var(--muted);
      line-height: 1.55;
    }

    input, select, textarea {
      width: 100%;
      border: 1px solid var(--line);
      background: white;
      color: var(--text);
      border-radius: 16px;
      padding: 14px 15px;
      font-size: 15px;
      outline: none;
      font-family: Arial, sans-serif;
    }

    textarea { resize: vertical; }

    input:focus, select:focus, textarea:focus {
      border-color: var(--blue);
      box-shadow: 0 0 0 4px rgba(37,99,235,0.12);
    }

    label {
      display: block;
      margin-bottom: 8px;
      font-size: 14px;
      font-weight: 900;
    }

    button {
      border: none;
      border-radius: 16px;
      padding: 13px 16px;
      background: linear-gradient(135deg, var(--blue), var(--purple));
      color: white;
      font-weight: 900;
      cursor: pointer;
      transition: 0.18s;
      box-shadow: 0 12px 28px rgba(37,99,235,0.20);
    }

    button:hover { transform: translateY(-1px); }

    .secondary {
      background: white;
      color: var(--text);
      border: 1px solid var(--line);
      box-shadow: none;
    }

    .danger-btn {
      background: #fee2e2;
      color: #991b1b;
      border: 1px solid #fecaca;
      box-shadow: none;
    }

    .login button {
      width: 100%;
      margin-top: 14px;
    }

    .error {
      color: var(--red);
      min-height: 22px;
      margin-top: 12px;
      font-size: 14px;
    }

    .app {
      display: none;
      padding: 18px;
      max-width: 1720px;
      margin: 0 auto;
    }

    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      margin-bottom: 16px;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 13px;
    }

    .brand-logo {
      width: 54px;
      height: 54px;
      border-radius: 19px;
      background: linear-gradient(135deg, var(--blue), var(--purple));
      color: white;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 26px;
    }

    .brand h1 {
      font-size: 28px;
      margin: 0;
    }

    .brand p {
      margin: 3px 0 0;
      font-size: 13px;
    }

    .top-actions {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }

    .pill {
      border-radius: 999px;
      background: #dcfce7;
      color: #166534;
      border: 1px solid #bbf7d0;
      padding: 10px 14px;
      font-size: 13px;
      font-weight: 900;
    }

    .layout {
      display: grid;
      grid-template-columns: 410px 1fr;
      gap: 14px;
    }

    .panel {
      background: white;
      border: 1px solid var(--line);
      border-radius: 28px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }

    .panel-head {
      padding: 18px;
      border-bottom: 1px solid var(--line);
      background: linear-gradient(180deg, #ffffff, #fbfdff);
    }

    .panel-head h2 {
      margin-bottom: 5px;
      font-size: 21px;
    }

    .panel-body {
      padding: 18px;
    }

    .form-grid {
      display: grid;
      gap: 13px;
    }

    .hint {
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      color: #1e3a8a;
      border-radius: 18px;
      padding: 13px;
      font-size: 13px;
      line-height: 1.45;
      margin-top: 12px;
      font-weight: 800;
    }

    .warning {
      background: #fff7ed;
      border-color: #fed7aa;
      color: #9a3412;
    }

    .result-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 14px;
    }

    .result-head h2 {
      margin: 0;
    }

    .products {
      display: grid;
      gap: 13px;
    }

    .product-card {
      border: 1px solid var(--line);
      border-radius: 24px;
      padding: 17px;
      background: white;
      box-shadow: 0 8px 20px rgba(15,23,42,0.04);
    }

    .product-top {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 10px;
    }

    .product-top h3 {
      margin: 0;
      font-size: 19px;
      letter-spacing: -0.3px;
    }

    .score {
      min-width: 78px;
      text-align: center;
      padding: 10px 10px;
      border-radius: 18px;
      background: #dcfce7;
      color: #166534;
      font-weight: 900;
      font-size: 15px;
    }

    .score.medium {
      background: #ffedd5;
      color: #9a3412;
    }

    .score.low {
      background: #fee2e2;
      color: #991b1b;
    }

    .tags {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin: 11px 0;
    }

    .tag {
      font-size: 12px;
      font-weight: 900;
      padding: 6px 9px;
      border-radius: 999px;
      background: var(--soft);
      border: 1px solid var(--line);
      color: var(--muted);
    }

    .hot {
      background: #ffedd5;
      color: #9a3412;
      border-color: #fed7aa;
    }

    .good {
      background: #dcfce7;
      color: #166534;
      border-color: #bbf7d0;
    }

    .risk {
      background: #fee2e2;
      color: #991b1b;
      border-color: #fecaca;
    }

    .blue {
      background: #dbeafe;
      color: #1e40af;
      border-color: #bfdbfe;
    }

    .product-card p {
      margin-bottom: 9px;
    }

    .small-title {
      font-size: 12px;
      color: var(--muted);
      font-weight: 900;
      margin: 12px 0 5px;
      text-transform: uppercase;
      letter-spacing: 0.4px;
    }

    .score-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 8px;
      margin-top: 12px;
    }

    .mini-score {
      background: #f8fafc;
      border: 1px solid var(--line);
      border-radius: 15px;
      padding: 10px;
      font-size: 12px;
      color: var(--muted);
      font-weight: 900;
    }

    .mini-score strong {
      display: block;
      color: var(--text);
      font-size: 17px;
      margin-top: 4px;
    }

    .empty {
      border: 1px dashed #cbd5e1;
      border-radius: 24px;
      padding: 42px;
      text-align: center;
      color: var(--muted);
      background: #f8fafc;
    }

    .loading {
      opacity: 0.85;
    }

    .loading b {
      color: var(--blue);
    }

    @media (max-width: 980px) {
      .layout {
        grid-template-columns: 1fr;
      }

      .topbar {
        flex-direction: column;
        align-items: flex-start;
      }

      .score-grid {
        grid-template-columns: repeat(2, 1fr);
      }
    }

    @media (max-width: 600px) {
      .app {
        padding: 12px;
      }

      .score-grid {
        grid-template-columns: 1fr;
      }

      .product-top {
        flex-direction: column;
      }
    }
  </style>
</head>

<body>
  <div id="loginPage" class="login-wrap">
    <div class="login">
      <div class="logo">🏆</div>
      <h1>WinnerHunt AI</h1>
      <p>AI-produktjägare för att hitta problem-lösande produkter för 45+ målgruppen.</p>

      <label>Lösenord</label>
      <input id="password" type="password" placeholder="Skriv lösenord..." />
      <button onclick="login()">Logga in</button>
      <div id="loginError" class="error"></div>
    </div>
  </div>

  <div id="appPage" class="app">
    <div class="topbar">
      <div class="brand">
        <div class="brand-logo">🏆</div>
        <div>
          <h1>WinnerHunt AI</h1>
          <p>Hitta 10 produkter för 45+ med starka problem, one-product-potential och annonssignaler.</p>
        </div>
      </div>

      <div class="top-actions">
        <div class="pill">45+ Problem Solver Mode</div>
        <button class="danger-btn" onclick="clearShown()">Rensa tidigare produkter</button>
      </div>
    </div>

    <div class="layout">
      <div class="panel">
        <div class="panel-head">
          <h2>Scan-inställningar</h2>
          <p>Välj land, nisch och research-vinkel.</p>
        </div>

        <div class="panel-body">
          <div class="form-grid">
            <div>
              <label>Land/marknad</label>
              <select id="country">
                <option value="US">USA</option>
                <option value="GB">Storbritannien</option>
                <option value="SE">Sverige</option>
                <option value="DE">Tyskland</option>
                <option value="NL">Nederländerna</option>
                <option value="DK">Danmark</option>
                <option value="NO">Norge</option>
                <option value="FI">Finland</option>
                <option value="CA">Kanada</option>
                <option value="AU">Australien</option>
              </select>
            </div>

            <div>
              <label>Nisch</label>
              <select id="niche">
                <option>Smärta & rörlighet</option>
                <option>Sömn & komfort</option>
                <option>Hemkomfort</option>
                <option>Säkerhet hemma</option>
                <option>Enkel städning</option>
                <option>Kökshjälpmedel</option>
                <option>Syn & praktiska hjälpmedel</option>
                <option>Fotkomfort</option>
                <option>Rygg & hållning</option>
                <option>Allt för 45+</option>
              </select>
            </div>

            <div>
              <label>Sökord/research-vinkel</label>
              <textarea id="keywords" rows="5">back pain relief, knee support, neck comfort, foot comfort, easy cleaning, home safety, sleep comfort, posture support, daily comfort, mobility help</textarea>
            </div>

            <div>
              <label>Extra krav</label>
              <textarea id="extraRules" rows="4">Fokusera på produkter som verkar ha många aktiva annonser, lång aktiv tid, flera annonsvinklar och one-product-store-potential. Produkten ska lösa ett starkt vardagsproblem för 45+.</textarea>
            </div>

            <button onclick="scanProducts()">Hitta 10 nya produkter</button>
          </div>

          <div class="hint">
            Systemet sparar tidigare produkter och försöker visa nya vid nästa scan.
          </div>

          <div class="hint warning">
            Viktigt: Just nu är detta AI-research utan live Meta API. När vi kopplar Meta API senare kan annonssignalerna bli baserade på riktig ad data.
          </div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div class="result-head">
            <div>
              <h2>Resultat</h2>
              <p id="resultSub">Kör en scan för att hitta produkter.</p>
            </div>
          </div>
        </div>

        <div class="panel-body">
          <div id="products" class="products">
            <div class="empty">
              Inga produkter ännu. Tryck “Hitta 10 nya produkter”.
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

<script>
  let savedPassword = sessionStorage.getItem("winnerhunt_password") || "";

  async function login() {
    const password = document.getElementById("password").value;
    const error = document.getElementById("loginError");

    if (!password.trim()) {
      error.textContent = "Skriv lösenord först.";
      return;
    }

    const response = await fetch("/login", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({password})
    });

    const data = await response.json();

    if (!data.success) {
      error.textContent = "Fel lösenord.";
      return;
    }

    savedPassword = password;
    sessionStorage.setItem("winnerhunt_password", password);
    document.getElementById("loginPage").style.display = "none";
    document.getElementById("appPage").style.display = "block";
  }

  function scoreClass(score) {
    if (score >= 80) return "";
    if (score >= 65) return "medium";
    return "low";
  }

  async function scanProducts() {
    const box = document.getElementById("products");
    const resultSub = document.getElementById("resultSub");

    box.innerHTML = "<div class='empty loading'><b>AI scannar...</b><br>Letar efter 10 nya produkter med starkt 45+ problem, annonssignaler och one-product-potential.</div>";
    resultSub.textContent = "Scannar... detta kan ta 10–30 sekunder.";

    try {
      const response = await fetch("/scan", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          password: savedPassword,
          country: document.getElementById("country").value,
          niche: document.getElementById("niche").value,
          keywords: document.getElementById("keywords").value,
          extra_rules: document.getElementById("extraRules").value
        })
      });

      const data = await response.json();

      if (!data.success) {
        box.innerHTML = "<div class='empty'>" + data.error + "</div>";
        resultSub.textContent = "Kunde inte scanna.";
        return;
      }

      resultSub.textContent = "Hittade " + data.products.length + " produkter. Confidence: " + data.confidence;

      box.innerHTML = data.products.map((p, index) => `
        <div class="product-card">
          <div class="product-top">
            <div>
              <h3>${index + 1}. ${p.product_name}</h3>
              <p>${p.customer_problem}</p>
            </div>
            <div class="score ${scoreClass(p.score)}">${p.score}/100</div>
          </div>

          <div class="tags">
            <span class="tag hot">Aktiva ads: ${p.active_ads_signal}</span>
            <span class="tag hot">Ad age: ${p.longevity_signal}</span>
            <span class="tag good">One-product: ${p.one_product_store_signal}</span>
            <span class="tag blue">45+ fit: ${p.target_45_fit}</span>
            <span class="tag risk">Risk: ${p.risk}</span>
          </div>

          <div class="score-grid">
            <div class="mini-score">Problem <strong>${p.problem_strength}/10</strong></div>
            <div class="mini-score">Ad signal <strong>${p.ad_signal}/10</strong></div>
            <div class="mini-score">Need score <strong>${p.need_score}/10</strong></div>
            <div class="mini-score">EU fit <strong>${p.eu_fit}/10</strong></div>
          </div>

          <div class="small-title">Livsförändring</div>
          <p>${p.life_change}</p>

          <div class="small-title">Varför den kan sälja</div>
          <p>${p.why_it_can_win}</p>

          <div class="small-title">Annonsvinkel</div>
          <p>${p.ad_angle}</p>

          <div class="small-title">Rekommendation</div>
          <p><b>${p.recommendation}</b></p>
        </div>
      `).join("");

    } catch (error) {
      box.innerHTML = "<div class='empty'>Tekniskt fel: " + error + "</div>";
      resultSub.textContent = "Kunde inte scanna.";
    }
  }

  async function clearShown() {
    if (!confirm("Vill du rensa tidigare visade produkter?")) return;

    const response = await fetch("/clear", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({password: savedPassword})
    });

    const data = await response.json();

    if (data.success) {
      alert("Tidigare produkter rensade.");
    }
  }

  document.getElementById("password").addEventListener("keydown", function(event) {
    if (event.key === "Enter") login();
  });

  window.addEventListener("load", function() {
    if (savedPassword) {
      document.getElementById("loginPage").style.display = "none";
      document.getElementById("appPage").style.display = "block";
    }
  });
</script>
</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    password = data.get("password", "")
    return jsonify({"success": password == APP_PASSWORD})


def get_previous_products(limit=150):
    conn = get_db()
    rows = conn.execute("""
        SELECT product_name FROM scanned_products
        ORDER BY id DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [row["product_name"] for row in rows]


def product_exists(name):
    key = product_key(name)
    conn = get_db()
    row = conn.execute("SELECT id FROM scanned_products WHERE product_key = ?", (key,)).fetchone()
    conn.close()
    return row is not None


def save_products(products, country, niche):
    conn = get_db()
    cur = conn.cursor()

    saved = []

    for p in products:
        name = p.get("product_name", "Okänd produkt").strip()
        if not name:
            continue

        key = product_key(name)

        try:
            cur.execute("""
                INSERT OR IGNORE INTO scanned_products
                (product_key, product_name, country, niche, score, problem_strength,
                 ad_signal, need_score, eu_fit, risk, product_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                key,
                name,
                country,
                niche,
                safe_int(p.get("score"), 0),
                safe_int(p.get("problem_strength"), 0),
                safe_int(p.get("ad_signal"), 0),
                safe_int(p.get("need_score"), 0),
                safe_int(p.get("eu_fit"), 0),
                p.get("risk", "Medium"),
                json.dumps(p, ensure_ascii=False),
                now()
            ))

            if cur.rowcount > 0:
                saved.append(p)

        except Exception as e:
            print("SAVE PRODUCT ERROR:", e)

    conn.commit()
    conn.close()
    return saved


def extract_json_array(text):
    if not text:
        raise ValueError("Tomt AI-svar.")

    text = text.strip()

    text = re.sub(r"```json", "", text, flags=re.IGNORECASE)
    text = re.sub(r"```", "", text)

    start = text.find("[")
    end = text.rfind("]")

    if start == -1 or end == -1 or end <= start:
        raise ValueError("Hittade ingen JSON-lista i AI-svaret.")

    json_text = text[start:end + 1]
    return json.loads(json_text)


def repair_json_with_ai(raw_text):
    if not client:
        raise ValueError("AI saknas.")

    repair_prompt = f"""
Gör om texten nedan till ren JSON-lista.
Returnera endast JSON.
Ingen förklaring.
Ingen markdown.

Text:
{raw_text[:6000]}

Format:
[
  {{
    "product_name": "...",
    "customer_problem": "...",
    "life_change": "...",
    "target_45_fit": "...",
    "problem_strength": 1,
    "ad_signal": 1,
    "need_score": 1,
    "eu_fit": 1,
    "active_ads_signal": "Hög",
    "longevity_signal": "Hög",
    "one_product_store_signal": "Hög",
    "score": 80,
    "why_it_can_win": "...",
    "ad_angle": "...",
    "risk": "Låg",
    "recommendation": "Testa"
  }}
]
"""

    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=3000,
        temperature=0,
        system="Du reparerar JSON. Returnera endast giltig JSON.",
        messages=[{"role": "user", "content": repair_prompt}]
    )

    fixed = response.content[0].text.strip()
    return extract_json_array(fixed)


def normalize_product(p):
    product_name = str(p.get("product_name", "")).strip()
    if not product_name:
        product_name = "Okänd produkt"

    problem_strength = max(1, min(10, safe_int(p.get("problem_strength"), 5)))
    ad_signal = max(1, min(10, safe_int(p.get("ad_signal"), 5)))
    need_score = max(1, min(10, safe_int(p.get("need_score"), 5)))
    eu_fit = max(1, min(10, safe_int(p.get("eu_fit"), 5)))

    score = safe_int(p.get("score"), 0)
    if score <= 0:
        score = round((problem_strength * 3.0) + (ad_signal * 2.5) + (need_score * 2.5) + (eu_fit * 2.0))
        score = min(100, score)

    return {
        "product_name": product_name,
        "customer_problem": str(p.get("customer_problem", p.get("problem", "Löser ett vardagsproblem."))).strip(),
        "life_change": str(p.get("life_change", "Kan göra vardagen enklare, bekvämare eller tryggare.")).strip(),
        "target_45_fit": str(p.get("target_45_fit", p.get("target_fit", "Passar 45+ målgruppen."))).strip(),
        "problem_strength": problem_strength,
        "ad_signal": ad_signal,
        "need_score": need_score,
        "eu_fit": eu_fit,
        "active_ads_signal": str(p.get("active_ads_signal", "Medium")).strip(),
        "longevity_signal": str(p.get("longevity_signal", "Medium")).strip(),
        "one_product_store_signal": str(p.get("one_product_store_signal", "Medium")).strip(),
        "score": max(0, min(100, score)),
        "why_it_can_win": str(p.get("why_it_can_win", p.get("reason", "Har tydligt problem och bra produktvinkel."))).strip(),
        "ad_angle": str(p.get("ad_angle", "Problem → enkel lösning → tryggare vardag.")).strip(),
        "risk": str(p.get("risk", "Medium")).strip(),
        "recommendation": str(p.get("recommendation", "Vänta")).strip()
    }


def build_scan_prompt(country, niche, keywords, extra_rules, previous_names, already_found):
    previous_text = ", ".join(previous_names[-150:]) if previous_names else "Inga tidigare produkter."
    found_text = ", ".join(already_found) if already_found else "Inga produkter hittade i denna scan ännu."

    return f"""
Du ska hitta exakt 10 NYA potentiella winning products.

Målgrupp:
Personer över 45 år.

Land/marknad:
{country}

Nisch:
{niche}

Sökord/research-vinkel:
{keywords}

Extra krav från användaren:
{extra_rules}

Produkter som redan visats tidigare och INTE får upprepas:
{previous_text}

Produkter som redan hittats i denna scan och INTE får upprepas:
{found_text}

Huvuduppgift:
Hitta produkter som skulle kunna säljas som one-product-store till personer 45+.

De bästa produkterna ska:
- lösa ett STARKT vardagsproblem
- kännas nödvändiga
- passa 45+ målgruppen
- vara fysiska produkter
- vara enkla att förstå på 3 sekunder
- ha stark potential för många aktiva annonser
- ha potential för lång aktiv annonsperiod
- ha potential för flera kreativa annonsvinklar
- ha one-product-store-känsla
- kunna säljas i Sverige/EU utan hög risk

Annonssignaler:
Du ska poängsätta som om vi letar efter:
- 100+ aktiva annonser eller tydlig hög ad-density
- annonser som varit aktiva länge
- många creatives
- samma produkt från samma brand
- one product store

Om du inte har riktig Meta-data, skriv signalerna som "Hög", "Medium" eller "Låg" baserat på research-mönster.
Ljug inte om exakta siffror.

Undvik:
- kosttillskott
- läkemedel
- medicinska löften
- CBD
- nikotin
- alkohol
- farliga produkter
- produkter som är för unga/trendiga
- produkter utan starkt problem

Returnera ENDAST giltig JSON.
Ingen markdown.
Ingen extra text.

JSON-format exakt:
[
  {{
    "product_name": "Produktnamn",
    "customer_problem": "Vilket starkt vardagsproblem den löser",
    "life_change": "Hur produkten kan förändra/förenkla vardagen",
    "target_45_fit": "Varför den passar personer 45+",
    "problem_strength": 1-10,
    "ad_signal": 1-10,
    "need_score": 1-10,
    "eu_fit": 1-10,
    "active_ads_signal": "Hög / Medium / Låg",
    "longevity_signal": "Hög / Medium / Låg",
    "one_product_store_signal": "Hög / Medium / Låg",
    "score": 0-100,
    "why_it_can_win": "Varför produkten kan sälja",
    "ad_angle": "Bästa annonsvinkel/hook",
    "risk": "Låg / Medium / Hög",
    "recommendation": "Testa / Vänta / Skippa"
  }}
]
"""


def call_ai_for_products(country, niche, keywords, extra_rules, previous_names, already_found):
    prompt = build_scan_prompt(country, niche, keywords, extra_rules, previous_names, already_found)

    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=4500,
        temperature=0.4,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}]
    )

    raw_text = response.content[0].text.strip()
    print("AI RAW RESPONSE START:")
    print(raw_text[:1200])
    print("AI RAW RESPONSE END")

    try:
        products = extract_json_array(raw_text)
    except Exception:
        products = repair_json_with_ai(raw_text)

    if not isinstance(products, list):
        raise ValueError("AI gav inte en lista.")

    cleaned = []
    for p in products:
        if isinstance(p, dict):
            cleaned.append(normalize_product(p))

    cleaned = sorted(cleaned, key=lambda x: x.get("score", 0), reverse=True)
    return cleaned


@app.route("/scan", methods=["POST"])
def scan():
    data = request.get_json() or {}
    password = data.get("password", "")

    if password != APP_PASSWORD:
        return jsonify({"success": False, "error": "Fel lösenord."})

    if not client:
        return jsonify({
            "success": False,
            "error": "ANTHROPIC_API_KEY saknas. Lägg in din riktiga Claude API key i PowerShell och starta om appen."
        })

    country = data.get("country", "US")
    niche = data.get("niche", "Allt för 45+")
    keywords = data.get("keywords", "")
    extra_rules = data.get("extra_rules", "")

    previous_names = get_previous_products()
    final_products = []
    found_names = []

    try:
        for attempt in range(2):
            batch = call_ai_for_products(country, niche, keywords, extra_rules, previous_names, found_names)

            for p in batch:
                name = p.get("product_name", "")
                if not name:
                    continue

                norm = normalize_name(name)

                if norm in [normalize_name(x) for x in found_names]:
                    continue

                if product_exists(name):
                    continue

                if p.get("score", 0) < 60:
                    continue

                final_products.append(p)
                found_names.append(name)

                if len(final_products) >= 10:
                    break

            if len(final_products) >= 10:
                break

        final_products = final_products[:10]
        saved = save_products(final_products, country, niche)

        conn = get_db()
        conn.execute("""
            INSERT INTO scan_history (country, niche, keywords, result_count, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (country, niche, keywords, len(saved), now()))
        conn.commit()
        conn.close()

        if len(saved) == 0:
            return jsonify({
                "success": False,
                "error": "AI hittade bara produkter som redan visats eller hade för låg score. Tryck 'Rensa tidigare produkter' eller byt nisch/sökord."
            })

        confidence = "Hög" if len(saved) >= 8 else "Medium"

        return jsonify({
            "success": True,
            "products": saved,
            "confidence": confidence
        })

    except Exception as e:
        print("SCAN ERROR:", str(e))
        return jsonify({
            "success": False,
            "error": "Fel: " + str(e)
        })


@app.route("/clear", methods=["POST"])
def clear():
    data = request.get_json() or {}
    password = data.get("password", "")

    if password != APP_PASSWORD:
        return jsonify({"success": False})

    conn = get_db()
    conn.execute("DELETE FROM scanned_products")
    conn.execute("DELETE FROM scan_history")
    conn.commit()
    conn.close()

    return jsonify({"success": True})


if __name__ == "__main__":
    app.run(debug=True)