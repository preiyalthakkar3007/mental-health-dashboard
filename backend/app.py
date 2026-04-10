from flask import Flask, jsonify, request
from flask_cors import CORS
from groq import Groq
import requests
import os
from dotenv import load_dotenv
from functools import lru_cache
import time

load_dotenv()

app = Flask(__name__)
CORS(app)

WHO_BASE = "https://ghoapi.azureedge.net/api"

ISO3_LIST = [
    "USA","GBR","CAN","AUS","DEU","FRA","JPN","KOR","IND","CHN",
    "BRA","MEX","ZAF","NGA","KEN","SWE","NOR","FIN","DNK","NLD",
    "NZL","ARG","RUS","ITA","ESP","POL","UKR","PAK","BGD","IDN",
    "ETH","EGY","IRN","TUR","SAU","ISR","SGP","THA","VNM","PHL"
]

COUNTRY_NAMES = {
    "USA":"United States","GBR":"United Kingdom","CAN":"Canada","AUS":"Australia",
    "DEU":"Germany","FRA":"France","JPN":"Japan","KOR":"South Korea","IND":"India",
    "CHN":"China","BRA":"Brazil","MEX":"Mexico","ZAF":"South Africa","NGA":"Nigeria",
    "KEN":"Kenya","SWE":"Sweden","NOR":"Norway","FIN":"Finland","DNK":"Denmark",
    "NLD":"Netherlands","NZL":"New Zealand","ARG":"Argentina","RUS":"Russia",
    "ITA":"Italy","ESP":"Spain","POL":"Poland","UKR":"Ukraine","PAK":"Pakistan",
    "BGD":"Bangladesh","IDN":"Indonesia","ETH":"Ethiopia","EGY":"Egypt","IRN":"Iran",
    "TUR":"Turkey","SAU":"Saudi Arabia","ISR":"Israel","SGP":"Singapore",
    "THA":"Thailand","VNM":"Vietnam","PHL":"Philippines"
}

REGIONS = {
    "USA":"Americas","GBR":"Europe","CAN":"Americas","AUS":"Oceania","DEU":"Europe",
    "FRA":"Europe","JPN":"Asia","KOR":"Asia","IND":"Asia","CHN":"Asia",
    "BRA":"Americas","MEX":"Americas","ZAF":"Africa","NGA":"Africa","KEN":"Africa",
    "SWE":"Europe","NOR":"Europe","FIN":"Europe","DNK":"Europe","NLD":"Europe",
    "NZL":"Oceania","ARG":"Americas","RUS":"Europe","ITA":"Europe","ESP":"Europe",
    "POL":"Europe","UKR":"Europe","PAK":"Asia","BGD":"Asia","IDN":"Asia",
    "ETH":"Africa","EGY":"Africa","IRN":"Asia","TUR":"Asia","SAU":"Asia",
    "ISR":"Asia","SGP":"Asia","THA":"Asia","VNM":"Asia","PHL":"Asia"
}

FALLBACK = {
    "psychiatrists_per_100k": {"USA":16.0,"GBR":18.3,"CAN":15.4,"AUS":13.5,"DEU":27.0,"FRA":22.6,"JPN":12.1,"KOR":8.0,"IND":0.3,"CHN":2.2,"BRA":3.2,"MEX":1.6,"ZAF":0.3,"NGA":0.1,"KEN":0.2,"SWE":32.0,"NOR":48.0,"FIN":23.6,"DNK":20.0,"NLD":18.4,"NZL":13.8,"ARG":21.7,"RUS":14.6,"ITA":15.6,"ESP":12.0,"POL":10.0,"UKR":5.8,"PAK":0.4,"BGD":0.1,"IDN":0.3,"ETH":0.1,"EGY":0.9,"IRN":1.5,"TUR":1.9,"SAU":1.6,"ISR":7.8,"SGP":3.6,"THA":1.5,"VNM":0.6,"PHL":0.6},
    "suicide_rate": {"USA":14.2,"GBR":7.9,"CAN":12.0,"AUS":12.1,"DEU":12.3,"FRA":13.8,"JPN":15.3,"KOR":26.9,"IND":12.9,"CHN":8.0,"BRA":14.8,"MEX":8.2,"ZAF":23.5,"NGA":6.9,"KEN":6.6,"SWE":14.7,"NOR":12.2,"FIN":15.9,"DNK":10.9,"NLD":11.3,"NZL":13.0,"ARG":21.1,"RUS":26.5,"ITA":6.7,"ESP":7.9,"POL":16.2,"UKR":30.4,"PAK":9.8,"BGD":7.8,"IDN":4.3,"ETH":10.2,"EGY":3.6,"IRN":5.5,"TUR":4.4,"SAU":3.4,"ISR":5.2,"SGP":8.4,"THA":14.4,"VNM":8.2,"PHL":4.0},
    "mh_spending_pct": {"USA":5.5,"GBR":11.5,"CAN":7.2,"AUS":7.8,"DEU":11.3,"FRA":6.0,"JPN":5.9,"KOR":4.5,"IND":0.5,"CHN":2.2,"BRA":2.3,"MEX":2.0,"ZAF":1.5,"NGA":0.5,"KEN":0.6,"SWE":10.9,"NOR":10.0,"FIN":7.5,"DNK":10.5,"NLD":9.8,"NZL":8.0,"ARG":8.1,"RUS":3.5,"ITA":3.5,"ESP":5.5,"POL":5.5,"UKR":3.0,"PAK":0.4,"BGD":0.5,"IDN":0.8,"ETH":0.5,"EGY":1.6,"IRN":1.6,"TUR":2.6,"SAU":1.5,"ISR":6.8,"SGP":4.0,"THA":3.0,"VNM":2.5,"PHL":1.5},
    "depression_pct": {"USA":5.9,"GBR":4.5,"CAN":5.1,"AUS":5.5,"DEU":4.6,"FRA":5.0,"JPN":4.4,"KOR":6.7,"IND":4.5,"CHN":4.2,"BRA":5.8,"MEX":4.8,"ZAF":5.9,"NGA":4.1,"KEN":4.3,"SWE":4.9,"NOR":4.4,"FIN":5.1,"DNK":4.9,"NLD":4.7,"NZL":5.6,"ARG":7.8,"RUS":5.5,"ITA":4.8,"ESP":4.5,"POL":4.7,"UKR":6.3,"PAK":4.3,"BGD":4.4,"IDN":3.7,"ETH":3.9,"EGY":4.7,"IRN":4.6,"TUR":4.9,"SAU":4.1,"ISR":5.5,"SGP":4.1,"THA":4.7,"VNM":4.0,"PHL":4.5},
    "anxiety_pct": {"USA":7.7,"GBR":5.9,"CAN":6.4,"AUS":7.3,"DEU":5.6,"FRA":6.0,"JPN":4.3,"KOR":7.1,"IND":4.4,"CHN":4.5,"BRA":8.3,"MEX":5.3,"ZAF":5.6,"NGA":3.9,"KEN":4.1,"SWE":5.7,"NOR":5.4,"FIN":5.0,"DNK":5.5,"NLD":5.3,"NZL":7.5,"ARG":9.7,"RUS":5.2,"ITA":5.3,"ESP":5.0,"POL":4.6,"UKR":5.6,"PAK":4.1,"BGD":4.0,"IDN":3.5,"ETH":2.9,"EGY":4.1,"IRN":4.5,"TUR":5.0,"SAU":4.4,"ISR":6.1,"SGP":4.8,"THA":5.0,"VNM":3.7,"PHL":4.5},
    "treatment_gap_pct": {"USA":57,"GBR":38,"CAN":52,"AUS":45,"DEU":42,"FRA":60,"JPN":70,"KOR":65,"IND":92,"CHN":85,"BRA":78,"MEX":85,"ZAF":90,"NGA":95,"KEN":94,"SWE":30,"NOR":28,"FIN":35,"DNK":32,"NLD":35,"NZL":38,"ARG":55,"RUS":68,"ITA":55,"ESP":50,"POL":62,"UKR":72,"PAK":94,"BGD":95,"IDN":93,"ETH":96,"EGY":90,"IRN":88,"TUR":82,"SAU":80,"ISR":40,"SGP":48,"THA":80,"VNM":88,"PHL":88}
}

_cache = {"data": None, "timestamp": 0}
CACHE_TTL = 86400  # 24 hours

def fetch_who_indicator(indicator, sex_filter=None):
    try:
        resp = requests.get(f"{WHO_BASE}/{indicator}", timeout=10)
        if resp.status_code != 200:
            return {}
        rows = resp.json().get("value", [])
        best = {}
        for r in rows:
            iso = r.get("SpatialDim")
            if iso not in ISO3_LIST:
                continue
            val = r.get("NumericValue")
            if val is None:
                continue
            if sex_filter and r.get("Dim1") not in (sex_filter, None):
                continue
            yr = r.get("TimeDim", 0)
            if iso not in best or yr > best[iso][0]:
                best[iso] = (yr, round(val, 2))
        return {iso: v for iso, (_, v) in best.items()}
    except Exception:
        return {}

def get_global_data():
    now = time.time()
    if _cache["data"] and now - _cache["timestamp"] < CACHE_TTL:
        return _cache["data"]

    psych  = fetch_who_indicator("MH_6")
    suicide = fetch_who_indicator("MH_12", sex_filter="SEX_BTSX")
    spend  = fetch_who_indicator("MH_4")

    countries = []
    for iso in ISO3_LIST:
        p  = psych.get(iso)  or FALLBACK["psychiatrists_per_100k"].get(iso, 1.0)
        su = suicide.get(iso) or FALLBACK["suicide_rate"].get(iso, 8.0)
        sp = spend.get(iso)  or FALLBACK["mh_spending_pct"].get(iso, 2.0)
        gap = FALLBACK["treatment_gap_pct"].get(iso, 75)
        dep = FALLBACK["depression_pct"].get(iso, 4.5)
        anx = FALLBACK["anxiety_pct"].get(iso, 5.0)
        countries.append({
            "iso3": iso,
            "country": COUNTRY_NAMES[iso],
            "region": REGIONS[iso],
            "depression_pct": dep,
            "anxiety_pct": anx,
            "treatment_gap_pct": gap,
            "psychiatrists_per_100k": p,
            "suicide_rate": su,
            "mh_spending_pct": sp,
            "live_fields": [f for f, d in [("psychiatrists_per_100k", psych), ("suicide_rate", suicide), ("mh_spending_pct", spend)] if iso in d]
        })

    # Compute MHII
    vals = {f: [c[f] for c in countries] for f in ["psychiatrists_per_100k","treatment_gap_pct","mh_spending_pct","suicide_rate"]}
    def norm(lst, invert=False):
        mn, mx = min(lst), max(lst)
        r = [(v - mn) / (mx - mn) * 100 for v in lst]
        return [100 - x for x in r] if invert else r

    psych_s  = norm(vals["psychiatrists_per_100k"])
    gap_s    = norm(vals["treatment_gap_pct"], invert=True)
    spend_s  = norm(vals["mh_spending_pct"])
    suicide_s= norm(vals["suicide_rate"], invert=True)

    for i, c in enumerate(countries):
        c["mhii"] = round(psych_s[i]*0.40 + gap_s[i]*0.30 + spend_s[i]*0.20 + suicide_s[i]*0.10, 1)

    _cache["data"] = countries
    _cache["timestamp"] = now
    return countries


# ── ROUTES ────────────────────────────────────────────────────────────────────

@app.route("/api/global-data")
def global_data():
    return jsonify(get_global_data())


@app.route("/api/mirror", methods=["POST"])
def mirror():
    body = request.json
    role         = body.get("role", "")
    workload     = body.get("workload", "")
    financial    = body.get("financial", "")
    sleep        = body.get("sleep", "")
    social       = body.get("social", "")
    coping       = body.get("coping", "")
    pressure     = body.get("pressure", [])
    own_words    = body.get("own_words", "")
    score        = body.get("score", 50)

    is_student = "student" in role.lower()

    dynamic_context = []
    if is_student:
        dynamic_context.append("US adults 18–25 saw mental distress double from 12.1% → 24.4% (2011–2021) — steepest rise of any age group.")
    if workload in ["Completely unsustainable", "Very hard to manage"] and is_student:
        dynamic_context.append("Students who optimize self-care WITHOUT reducing workload show WORSE outcomes — failed self-optimization adds guilt on top of exhaustion.")
    if financial in ["Severe — daily decisions affected", "Significant — constant background noise"]:
        dynamic_context.append("Financial stress creates a chronic neurological threat state — it physically degrades emotional regulation and clear thinking.")
    if social in ["Isolated — no one to really talk to", "Surface level — people around but not connected"]:
        dynamic_context.append("Weak social support makes ALL stressors 1.5–2× harder to process physiologically — the brain requires external co-regulation.")
    if coping in ["Push through and ignore it", "Distract myself (phone, content, anything)"]:
        dynamic_context.append("Push-through and distraction coping work short-term while making the underlying state progressively worse.")
    if "Academic performance" in pressure and "Career/job uncertainty" in pressure:
        dynamic_context.append("Academic + career pressure simultaneously = double bind: evaluated on today while anxious about an uncontrollable future.")
    if "Social comparison" in pressure:
        dynamic_context.append("US 18–25 distress doubled in the same decade as smartphone saturation — curated feeds create a false reference group.")
    if "Family expectations" in pressure or "Immigration/cultural adjustment" in pressure:
        dynamic_context.append("Family/cultural pressure creates a pattern where the struggle can't be named externally — so it becomes harder to name internally.")

    modifiers = []
    if workload in ["Completely unsustainable", "Very hard to manage"]:
        modifiers.append("workload that's objectively unsustainable")
    if financial in ["Severe — daily decisions affected", "Significant — constant background noise"]:
        modifiers.append("financial stress that's always in the background")
    if social in ["Isolated — no one to really talk to", "Surface level — people around but not connected"]:
        modifiers.append("social support that's too thin to offload to")
    if sleep in ["Under 5 hrs — no real choice", "5–6 hrs — hard to do better"]:
        modifiers.append("sleep deprivation degrading everything else")
    if "Social comparison" in pressure:
        modifiers.append("a false reference group making your struggle feel like personal failure")
    if "Family expectations" in pressure or "Immigration/cultural adjustment" in pressure:
        modifiers.append("pressure you can't name out loud without it feeling like betrayal")
    modifier_str = "; ".join(modifiers) if modifiers else "multiple overlapping stressors"

    if coping == "Push through and ignore it":
        pattern_seed = f"Pushing through is the trap — not the solution. Given {modifier_str}, stress never gets processed, just accumulates under a functional surface. What's the belief that makes stopping feel like losing?"
        archetype = "Identity fused with output. Rest feels unsafe. Hidden cost: tolerance builds to distress signals until something breaks suddenly. LEVER: A scheduled non-productive block — training the nervous system that stopping ≠ failing."
    elif coping == "Distract myself (phone, content, anything)":
        pattern_seed = f"Distraction is the symptom. With {modifier_str}, engaging feels worse than not engaging. When did the to-do list stop feeling doable?"
        archetype = "Overwhelm past the action threshold. Every avoidance hour adds guilt on top. LEVER: Make the first action so small the brain can't argue against it."
    elif coping == "Shut down / withdraw":
        pattern_seed = f"Shutdown is conservation mode — not laziness. Running on {modifier_str} long enough that the system is protecting what's left."
        archetype = "Depleted. Withdrawal cuts off the co-regulation that would actually help recovery. LEVER: Low-demand presence — borrow regulation from a calm nervous system without needing vulnerability."
    elif coping == "Talk to someone":
        pattern_seed = f"Talking processes the feeling but doesn't change the load. With {modifier_str}, the load is the actual problem. How many times have you had the same conversation and felt temporarily better but nothing changed?"
        archetype = "Right instinct, structural problem. LEVER: Distinguish emotional support from problem-solving support — find someone who's navigated the exact situation."
    else:
        pattern_seed = f"No consistent pattern is itself a pattern — stress is managing you. With {modifier_str}, days feel fine until they suddenly don't."
        archetype = "Situational/reactive. Stress accumulates unevenly. LEVER: One consistent anchor — a single signal marking the boundary between work mode and off mode."

    context_str = "\n".join(f"• {c}" for c in dynamic_context)
    own_words_str = f'\nIn their own words: "{own_words.strip()}"' if own_words.strip() else ""

    prompt = f"""You are doing a personal mental health mirror analysis. Write in SECOND PERSON throughout.

PROFILE:
- Situation: {role}
- Workload: {workload}
- Financial stress: {financial}
- Sleep: {sleep}
- Social support: {social}
- Coping style: {coping}
- Pressures: {', '.join(pressure) if pressure else 'none specified'}
- Stress load: {score}%{own_words_str}

RELEVANT DATA:
{context_str}

HIDDEN PATTERN SEED: {pattern_seed}
ARCHETYPE: {archetype}

Write exactly 3 sections:

THE HIDDEN PATTERN:
[2-3 sentences. Specific to this exact combination.]

THE MIRROR:
[2-3 sentences. Name an interior experience they haven't articulated — something that makes them think "that's exactly it."]

THE REAL LEVER:
[2-3 sentences. Specific to their constraints. Explain the mechanism.]

RULES: Second person only. Plain language. No therapy-speak. No wellness clichés. Write like a sharp honest person."""

    try:
        client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=900,
            temperature=0.75
        )
        raw = response.choices[0].message.content

        import re
        cleaned = re.sub(r'#+\s*', '', raw)
        cleaned = re.sub(r'\*\*([^*]+)\*\*', r'\1', cleaned)
        parts = re.split(
            r'\n?\s*(THE HIDDEN PATTERN|THE MIRROR|THE REAL LEVER)\s*:?\s*\n?',
            cleaned, flags=re.IGNORECASE
        )
        sections = {"THE HIDDEN PATTERN": "", "THE MIRROR": "", "THE REAL LEVER": ""}
        current = None
        for chunk in parts:
            chunk = chunk.strip()
            if not chunk: continue
            if chunk.upper() in sections:
                current = chunk.upper()
            elif current:
                sections[current] += chunk

        return jsonify({
            "hidden_pattern": sections["THE HIDDEN PATTERN"] or raw,
            "mirror": sections["THE MIRROR"],
            "lever": sections["THE REAL LEVER"]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
