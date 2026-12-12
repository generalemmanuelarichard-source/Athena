import re, time, requests, pandas as pd, streamlit as st
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
URL = "https://api.groq.com/openai/v1/chat/completions"
BAD = ("example.", "domain.com", "yourname", "sentry", "wixpress", "name@", "email@", "user@", "test@", "noreply", "no-reply", "@2x", "shopify.com")
BANNED = ("usually", "guarantee", "boost", "skyrocket", "game-changer", "game changer", "10x", "double your", "explode", "revolutionize", "limited time", "act now", "100%", "noticed a few", "quick look", "!")

def mx_ok(d):
    try:
        import dns.resolver
        dns.resolver.resolve(d, "MX", lifetime=5)
        return True
    except Exception as e:
        return type(e).__name__ not in ("NXDOMAIN", "NoAnswer")

def get(u):
    try:
        return requests.get(u, headers=UA, timeout=15)
    except Exception:
        return None

def grab(u):
    base = "/".join((u if u.startswith("http") else "https://" + u).split("/")[:3])
    pg = requests.get(base, headers=UA, timeout=15)
    assert pg.status_code == 200 and "just a moment" not in pg.text.lower()[:2000], "blocked by the store, HTTP " + str(pg.status_code)
    page = pg.text
    low = page.lower()
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[\s\S]*?</\1>", " ", page)))[:3000]
    raw = [e for e in set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]*[a-z]", page)) if not e.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"))]
    mails = [e for e in raw if not any(b in e.lower() for b in BAD) and mx_ok(e.split("@")[1])][:4]
    prices, items, handle = [], [], ""
    try:
        pj = requests.get(base + "/products.json?limit=50", headers=UA, timeout=15).json()["products"]
        for p in pj:
            prices.append(float(p["variants"][0]["price"]))
            items.append(p["title"])
        prices.sort()
        handle = pj[0]["handle"]
    except Exception:
        pass
    found = []
    codes = []
    for p in ["/policies/refund-policy", "/pages/refund-policy", "/pages/returns", "/pages/return-policy", "/pages/refund"]:
        x = get(base + p)
        codes.append(x.status_code if x else 0)
    if all(c == 404 for c in codes) and "refund" not in low and "return" not in low:
        found.append(("no refund or returns page", "five common policy addresses all returned not found, and the homepage never mentions refunds or returns"))
    if 'type="email"' not in low and "newsletter" not in low and "klaviyo" not in low and "subscribe" not in low:
        found.append(("no email signup on the homepage", "no email form or newsletter text found on the homepage"))
    if handle:
        pr = get(base + "/products/" + handle)
        pl = pr.text.lower() if pr else ""
        if pl and not any(k in pl for k in ["judge.me", "loox", "yotpo", "stamped", "reviews.io", "okendo", "trustpilot", "rating", "review"]):
            found.append(("no customer reviews on product pages", "no review app or rating found on the product page for " + items[0]))
    return base, text, mails, prices, items, found

def ask(prompt):
    for i in range(3):
        r = requests.post(URL, headers={"Authorization": "Bearer " + st.secrets["GROQ_API_KEY"]}, json={"model": "openai/gpt-oss-120b", "messages": [{"role": "user", "content": prompt}], "temperature": 0.3}, timeout=90)
        if r.ok:
            return r.json()["choices"][0]["message"]["content"]
        time.sleep(30)
    return ""

def when(tz):
    try:
        z = ZoneInfo(tz)
        t = datetime.now(z).replace(hour=10, minute=0, second=0, microsecond=0)
        while t < datetime.now(z) or t.weekday() > 4:
            t += timedelta(days=1)
        return t.strftime("%a %d %b 10:00") + " " + tz
    except Exception:
        return "unknown"

def field(j, k):
    m = re.search('"' + k + r'"\s*:\s*("(?:[^"\\]|\\.)*"|[\d.]+)', j)
    if not m:
        return ""
    v = m.group(1)
    return v[1:-1].replace("\\n", "\n").replace('\\"', '"') if v.startswith('"') else v

def tier(usd):
    for lim, lo, hi in [(20, 150, 250), (60, 200, 350), (150, 300, 500), (500, 500, 900)]:
        if usd < lim:
            return lo, hi
    return 900, 1500

def checks(e, used, items, mails, tz):
    bad = []
    low = e.lower()
    if not mails:
        bad.append("no valid email address")
    if not items:
        bad.append("no products found (locked or not a normal Shopify store)")
    elif used not in items or used.lower() not in low:
        bad.append("email must name one product copied exactly from the product list")
    for w in BANNED:
        if w in low:
            bad.append("banned word " + w)
    if "$" in e:
        bad.append("mentions money")
    if len(e.split()) > 95:
        bad.append("longer than 95 words")
    if "just reply no" not in low:
        bad.append("missing opt-out line")
    if when(tz) == "unknown":
        bad.append("unknown store timezone")
    return bad

def research(raw):
    urls = list(dict.fromkeys(re.sub(r"[.,;)]+$", "", u) for u in re.findall(r"[\w-]+(?:\.[\w-]+)+(?:/\S*)?", raw)))[:10]
    bar = st.progress(0, "Athena is studying the stores...")
    rows = []
    for i, u in enumerate(urls):
        try:
            base, text, mails, prices, items, found = grab(u)
            if found:
                prob, ev = found[0]
                guide = "VERIFIED PROBLEM (checked by code): " + prob + ". Evidence: " + ev + ". State it plainly in one sentence."
            else:
                prob = "none verified"
                guide = "NO verified problem. Claim no problem at all."
            p = "You are helping Emmanuel write one outreach email to an online store. STORE: " + base + ". PRODUCTS (real titles, copy exactly): " + " | ".join(items[:8]) + ". Number of products: " + str(len(items)) + ". Median product price in the store's currency: " + str(prices[len(prices) // 2] if prices else 0) + ". Homepage text: " + text + ". " + guide + " Reply with ONLY a JSON object with these keys: country (the STORE's own country, never the sender's), tz (IANA timezone of the store's country), median_price_usd (the median price converted to US dollars, a plain number), subject (under 7 words, includes the store name, no hype), product_used (ONE title copied exactly from the PRODUCTS list), email (60 to 90 words, casual, first person from Emmanuel. Start with Hi, the store's brand name and team, then a comma. Say he is Emmanuel, a Shopify specialist based in Lagos. Mention the product by its exact title and ask one genuine, specific question about it that a curious expert would ask, with no claims about results. If there is a verified problem, state it plainly with its evidence. Then offer a free 3-point mini review of their store and ask: Want me to send it over? End with exactly: If this isn't relevant, just reply no and I won't email again. Use words like could or may. No prices, no dollar signs, no hype, no exclamation marks, and never claim to have noticed anything that is not given above)."
            fix = ""
            for t in range(3):
                j = ask(p + fix)
                e, used, tz = field(j, "email"), field(j, "product_used"), field(j, "tz")
                bad = checks(e, used, items, mails, tz)
                if not bad:
                    break
                fix = " Your last draft failed these checks: " + ", ".join(bad) + ". Rewrite it and fix all of them."
            lo, hi = tier(float(field(j, "median_price_usd") or 0))
            rows.append({"status": "READY" if not bad else "REVIEW: " + ", ".join(bad), "store": base, "country": field(j, "country"), "best_time": when(tz), "product_used": used, "verified_problem": prob, "starting_price": "$" + str(lo) + " to $" + str(hi), "valid_emails": ", ".join(mails) or "NONE FOUND", "subject": field(j, "subject"), "email": e})
        except Exception as ex:
            rows.append({"status": "REVIEW: " + str(ex), "store": u})
        bar.progress((i + 1) / len(urls))
        time.sleep(12)
    bar.empty()
    rows.sort(key=lambda r: r["status"] != "READY")
    df = pd.DataFrame(rows)
    st.dataframe(df[[c for c in ["status", "store", "country", "best_time", "product_used", "verified_problem", "starting_price", "valid_emails"] if c in df]])
    for r in rows:
        with st.expander(r["status"][:6] + " - " + r["store"]):
            st.write(r.get("subject", ""))
            st.write(r.get("email", ""))
    ready = df[df["status"] == "READY"]
    st.download_button("Download READY emails only", ready.to_csv(index=False), "ready_to_send.csv")
    st.download_button("Download everything", df.to_csv(index=False), "leads.csv")
    return rows
