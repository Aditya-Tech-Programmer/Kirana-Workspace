



"""Kirana Workspace (Streamlit): a complete back office for the shop owner.
Orders, counter billing, inventory with expiry, khata, suppliers, risk monitoring, audit trail, reports, settings,
plus insights, customers, day close, bill history, credit control, wastage and finance, AI tools and a Growth engine.
Run:  pip install streamlit pandas  &&  streamlit run app.py
"""
import html, json, math, os, sqlite3, urllib.parse
from datetime import date, timedelta
import pandas as pd
import streamlit as st

SHOP = {"name": os.getenv("SHOP_NAME", "Sai Kirana & General Store"), "area": os.getenv("SHOP_AREA", "Chinchpada, Pen"),
        "address": os.getenv("SHOP_ADDRESS", "Chinchpada, Pen, Raigad, Maharashtra"), "phone": os.getenv("SHOP_PHONE", "919999999999"),
        "hours": "Mon–Sun, 8:00 am – 10:00 pm", "upi": os.getenv("SHOP_UPI", ""), "gstin": "", "fee": 30, "free_above": 300}
TAGLINE = "Daily groceries, fair prices, delivered to your door"
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shop.db")
STATUSES = ["New", "Packed", "Delivered", "Cancelled"]
SLOT_EN = {"morning": "Morning 8–12", "afternoon": "Afternoon 12–4", "evening": "Evening 4–9"}
NAV = [("WORKSPACE", ["Overview", "Online orders", "Counter billing", "Inventory", "Khata / Udhaar"]),
       ("BUSINESS", ["Suppliers", "Expenses", "Reports"]), ("SAFETY", ["Risk monitoring", "Audit trail"]), ("SYSTEM PREFERENCES", ["Settings"])]
SEED = [("Aashirvaad Atta", "Atta & Rice", 285, 262, "5 kg"), ("Basmati Rice", "Atta & Rice", 120, 104, "1 kg"),
        ("Toor Dal", "Dal & Pulses", 165, 148, "1 kg"), ("Moong Dal", "Dal & Pulses", 130, 114, "1 kg"),
        ("Sunflower Oil", "Oil & Masala", 145, 132, "1 L"), ("Turmeric Powder", "Oil & Masala", 45, 36, "100 g"),
        ("Red Chilli Powder", "Oil & Masala", 60, 48, "100 g"), ("Sugar", "Staples", 48, 43, "1 kg"),
        ("Tata Salt", "Staples", 28, 24, "1 kg"), ("Tata Tea Gold", "Tea & Biscuits", 140, 124, "250 g"),
        ("Parle-G", "Tea & Biscuits", 10, 8.5, "pack"), ("Amul Butter", "Dairy", 58, 53, "100 g"),
        ("Amul Milk", "Dairy", 33, 31, "500 ml"), ("Surf Excel", "Home Care", 130, 112, "1 kg"),
        ("Vim Dishwash Bar", "Home Care", 20, 16, "pack"), ("Lux Soap", "Home Care", 38, 31, "pack")]

st.set_page_config(page_title=SHOP["name"], page_icon="🛒", layout="wide")

# ---------------- database ----------------
def run(sql, args=()):
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    try:
        cur = c.execute(sql, args); c.commit()
        return [dict(r) for r in cur.fetchall()] if cur.description else cur.lastrowid
    finally:
        c.close()

def scalar(sql, args=()):
    r = run(sql, args); return (list(r[0].values())[0] or 0) if r else 0

@st.cache_resource
def init_db():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL, unit TEXT,
        in_stock INTEGER DEFAULT 1, stock INTEGER DEFAULT 20, low_at INTEGER DEFAULT 5, cost REAL DEFAULT 0, expiry TEXT, gst REAL DEFAULT 0, img BLOB);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, name TEXT, phone TEXT, address TEXT, items TEXT,
        total REAL, status TEXT DEFAULT 'New', created TEXT DEFAULT CURRENT_TIMESTAMP, slot TEXT);
    CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, name TEXT, phone TEXT);
    CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, customer_id INTEGER, amount REAL, note TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS bills(id INTEGER PRIMARY KEY, customer_id INTEGER, total REAL, mode TEXT, items TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS suppliers(id INTEGER PRIMARY KEY, name TEXT, phone TEXT, deals_in TEXT);
    CREATE TABLE IF NOT EXISTS purchases(id INTEGER PRIMARY KEY, supplier_id INTEGER, product_id INTEGER, qty INTEGER, unit_cost REAL,
        total REAL, paid REAL, created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, actor TEXT, action TEXT, detail TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY, title TEXT, category TEXT, amount REAL, created TEXT DEFAULT CURRENT_TIMESTAMP);""")
    for tbl, col in (("products", "stock INTEGER DEFAULT 20"), ("products", "low_at INTEGER DEFAULT 5"), ("products", "cost REAL DEFAULT 0"),
                     ("products", "expiry TEXT"), ("products", "gst REAL DEFAULT 0"), ("products", "img BLOB"), ("orders", "slot TEXT")):   # upgrade older shop.db
        try: c.execute("ALTER TABLE " + tbl + " ADD COLUMN " + col)
        except sqlite3.OperationalError: pass
    if not c.execute("SELECT 1 FROM products").fetchone():
        c.executemany("INSERT INTO products(name,category,price,cost,unit) VALUES(?,?,?,?,?)", SEED)
        soon = (date.today() + timedelta(days=12)).isoformat()
        c.execute("UPDATE products SET stock=3 WHERE name='Sugar'"); c.execute("UPDATE products SET stock=0 WHERE name='Amul Butter'")
        c.execute("UPDATE products SET expiry=? WHERE name='Amul Milk'", (soon,))
        c.execute("UPDATE products SET gst=18 WHERE category='Home Care'"); c.execute("UPDATE products SET gst=5 WHERE category='Tea & Biscuits'")
    if not c.execute("SELECT 1 FROM customers").fetchone():       # demo data so the dashboard is not empty
        c.executemany("INSERT INTO customers(name,phone) VALUES(?,?)", [("Ramesh Patil", "9876500001"), ("Sunita Devi", "9876500002"), ("Amit Shah", "9876500003")])
        c.executemany("INSERT INTO ledger(customer_id,amount,note) VALUES(?,?,?)", [(1, 1850, "Monthly ration"), (2, 2400, "Festival shopping"), (3, 600, "Milk & bread")])
        c.executemany("INSERT INTO suppliers(name,phone,deals_in) VALUES(?,?,?)", [("Shree Wholesale Traders", "9876511111", "Atta, rice, dal, sugar"), ("Amul Dairy Agency", "9876522222", "Milk, butter")])
        c.execute("INSERT INTO purchases(supplier_id,product_id,qty,unit_cost,total,paid) VALUES(1,1,20,262,5240,3000)")
    if not c.execute("SELECT 1 FROM expenses").fetchone():
        c.executemany("INSERT INTO expenses(title,category,amount) VALUES(?,?,?)", [("Shop rent", "Rent", 8000), ("Electricity bill", "Utilities", 1450)])
    c.commit(); c.close()

OLD_ADDR, OLD_AREA = "Shop 4, Main Road, Pimpri, Maharashtra", "Pimpri, Pune"

def load_settings():
    for r in run("SELECT k,v FROM settings"):
        v = r["v"]
        if (r["k"], v) in (("address", OLD_ADDR), ("area", OLD_AREA)):   # move old default to the new shop location
            v = "Chinchpada, Pen, Raigad, Maharashtra" if r["k"] == "address" else "Chinchpada, Pen"
            run("UPDATE settings SET v=? WHERE k=?", (v, r["k"]))
        SHOP[r["k"]] = int(v) if r["k"] in ("fee", "free_above") else v

def sync_stock(): run("UPDATE products SET in_stock = CASE WHEN stock>0 THEN 1 ELSE 0 END")
def log(action, detail=""):
    run("INSERT INTO audit(actor,action,detail) VALUES(?,?,?)", ("owner" if st.session_state.get("admin") else "customer", action, detail))
def wa(phone, text):
    p = "".join(ch for ch in phone if ch.isdigit()); p = "91" + p if len(p) == 10 else p
    return f"https://wa.me/{p}?text=" + urllib.parse.quote(text)
def inr(x): return f"₹{x:,.0f}"
def goto(page): st.session_state.page = page
def days_left(s):
    try: return (date.fromisoformat(str(s)[:10]) - date.today()).days
    except (ValueError, TypeError): return None

# ---------------- look and feel ----------------
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');
html,body,[class*="css"],.stApp{font-family:Inter,system-ui,sans-serif}
.block-container{padding-top:1rem;max-width:1240px}header[data-testid="stHeader"]{background:transparent}
[data-testid="stSidebar"]{background:#070a07;border-right:1px solid #232c1d}[data-testid="stSidebar"] .block-container{padding-top:1rem}
[data-testid="stSidebar"] .stButton button{justify-content:flex-start;border:0;background:transparent;box-shadow:none;font-weight:500;padding:.35rem .8rem;color:#c9d1c0}
[data-testid="stSidebar"] .stButton button[data-testid="stBaseButton-primary"]{background:#0f140d;border:1px solid #232c1d;color:#c5f43d;font-weight:600;box-shadow:inset -3px 0 0 #c5f43d}
.stButton button[data-testid="stBaseButton-primary"],.stFormSubmitButton button[data-testid="stBaseButton-primary"]{background:#c5f43d;color:#0b1005;border:0;font-weight:700}
.stButton button[data-testid="stBaseButton-secondary"]{background:#0f140d;border:1px solid #232c1d;color:#eef1e9}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px;background:#0f140d;border-color:#232c1d}
h1{font-weight:800!important;letter-spacing:-.03em;font-size:2.7rem!important;line-height:1.05!important}
.mono,.eyebrow,.num{font-family:'JetBrains Mono',ui-monospace,monospace}
.eyebrow{font-size:.78rem;color:#c5f43d;margin-bottom:-.7rem}
.sec{font-family:'JetBrains Mono',monospace;font-size:.66rem;letter-spacing:.08em;color:#6b755f;margin:16px 4px 2px}
.top{display:flex;justify-content:space-between;align-items:center;font-size:.8rem;color:#8a9484;margin-bottom:6px}.top b{color:#fff}
.pill{border:1px solid #232c1d;background:#0f140d;border-radius:99px;padding:3px 12px;font-size:.75rem;margin-left:8px;color:#eef1e9}.pill i{display:inline-block;width:7px;height:7px;border-radius:50%;background:#c5f43d;margin-right:6px}
.tag{font-size:.64rem;font-weight:700;letter-spacing:.05em;border-radius:99px;padding:2px 9px;background:#2c3a12;color:#d4f77a;text-transform:uppercase;white-space:nowrap}
.tag.r{background:#4a2420;color:#ff9b8d}.tag.a{background:#4a3a18;color:#f5c26b}
.logo{display:flex;align-items:center;gap:10px;font-weight:800;font-size:1.05rem;color:#fff}.mark{width:30px;height:30px;border-radius:50%;background:#c5f43d;color:#0b1005;display:grid;place-items:center}
.cols{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid #232c1d;border-bottom:1px solid #232c1d;margin:14px 0 18px}
.col{padding:22px 24px;border-left:1px solid #232c1d}.col:first-child{border-left:0}
.num{color:#c5f43d;font-size:1.25rem;margin-bottom:26px}.col h3{font-size:1.45rem;font-weight:800;line-height:1.15;margin:0 0 10px;color:#fff}
.col p{color:#8a9484;font-size:.98rem;line-height:1.5;margin:0}
.hero{background:#0e130d;color:#fff;border:1px solid #232c1d;border-radius:16px;padding:30px 34px;margin-bottom:6px}
.hero h1{color:#fff;font-size:2.9rem!important;margin:0;max-width:18ch}.hero p{color:#8a9484;margin:12px 0 0;font-size:1.1rem}
.price{font-size:1.25rem;font-weight:800;color:#c5f43d}.muted{color:#8a9484;font-size:.84rem}
.attn{background:#2a2a1c;border:1px solid #4a4326;border-radius:14px;padding:12px 16px;margin:12px 0 8px}
@media(max-width:900px){.cols{grid-template-columns:1fr 1fr}.col{border-top:1px solid #232c1d}}
</style>""", unsafe_allow_html=True)

def head(eyebrow, title, sub=""):
    st.markdown(f"<div class='top'><div class='brand'><span class='mark'>K</span><b>{html.escape(SHOP['name'].split('&')[0].strip())}</b><span class='mono dim'>Shop laboratory</span></div>"
                f"<div><span class='pill'><i></i>Store open</span><span class='pill'>Database · Connected</span><span class='pill'>{html.escape(str(st.session_state.get('page', '')))}</span></div></div>", unsafe_allow_html=True)
    w = html.escape(title).split(); big, last = " ".join(w[:-1]), w[-1]
    st.markdown(f"<div class='eyebrow'>— {html.escape(eyebrow)}</div><h1 class='big'>{big} <em>{last}</em></h1>", unsafe_allow_html=True)
    if sub: st.caption(sub)

def stat(col, label, val, tag, cls=""):
    with col.container(border=True):
        st.markdown(f"<span class='muted'>{label}</span> <span class='tag {cls}'>{tag}</span>", unsafe_allow_html=True)
        st.markdown(f"## {val}")

# ---------------- risk engine (feeds Overview and Risk monitoring) ----------------
def balances(): return {r["cid"]: r["b"] for r in run("SELECT customer_id cid, SUM(amount) b FROM ledger GROUP BY customer_id")}

def risks():
    out, b = [], balances()
    for o in run("SELECT * FROM orders WHERE status IN ('New','Packed') ORDER BY id"):
        out.append(("HIGH" if o["status"] == "New" else "MEDIUM", "Orders", f"ORDER-{o['id']}", f"{o['name']} • ₹{o['total']:g} • {o['status']}", "Online orders", "Open"))
    for c in run("SELECT * FROM customers"):
        if b.get(c["id"], 0) >= 1000: out.append(("HIGH", "Udhaar", c["name"], f"Udhaar pending • ₹{b[c['id']]:g}", "Khata / Udhaar", "Remind"))
    for p in run("SELECT * FROM products WHERE stock<=low_at ORDER BY stock"):
        out.append(("HIGH" if p["stock"] <= 0 else "MEDIUM", "Stock", p["name"], f"{'Out of stock' if p['stock'] <= 0 else 'Running low'} • {p['stock']} left", "Inventory", "Restock"))
    for p in run("SELECT * FROM products WHERE expiry IS NOT NULL AND expiry<>'' AND stock>0"):
        d = days_left(p["expiry"])
        if d is not None and d <= 30: out.append(("HIGH" if d <= 7 else "MEDIUM", "Expiry", p["name"], "Expired" if d < 0 else f"Expires in {d} days • {p['stock']} in stock", "Inventory", "Review"))
    for s in run("SELECT s.*, (SELECT SUM(total-paid) FROM purchases WHERE supplier_id=s.id) owed FROM suppliers s"):
        if (s["owed"] or 0) >= 2000: out.append(("MEDIUM", "Supplier", s["name"], f"You owe ₹{s['owed']:g}", "Suppliers", "Pay"))
    out.sort(key=lambda r: r[0] != "HIGH"); return out

def risk_rows(rows, prefix):
    if not rows: st.success("All clear. Nothing needs attention right now.")
    for k, (lv, kind, title, meta, page, cta) in enumerate(rows):
        with st.container(border=True):
            a, b, c, d = st.columns([1, 2, 5, 1.3], vertical_alignment="center")
            a.markdown(f"<span class='tag {'r' if lv == 'HIGH' else 'a'}'>{lv}</span>", unsafe_allow_html=True)
            b.markdown(f"**{title}**"); c.markdown(f"<span class='muted'>{kind} · {meta}</span>", unsafe_allow_html=True)
            d.button(cta, key=f"{prefix}{k}", on_click=goto, args=(page,))

def pending_orders(): return scalar("SELECT COUNT(*) FROM orders WHERE status IN ('New','Packed')")

def profit_of(rows):
    return sum((i["price"] - i.get("cost", 0)) * i["qty"] for r in rows for i in json.loads(r["items"]))

# ---------------- owner pages ----------------
def overview():
    head("SHOP OVERVIEW", "Today at your shop", "Review orders, verify stock and chase credit. Nothing slips through.")
    st.markdown("""<div class='cols'>
    <div class='col'><div class='num'>01</div><h3>Take orders</h3><p>Phone orders and counter bills in one place.</p></div>
    <div class='col'><div class='num'>02</div><h3>Pack and deliver</h3><p>Move orders to Packed, then Delivered.</p></div>
    <div class='col'><div class='num'>03</div><h3>Keep stock right</h3><p>Every bill and purchase updates stock.</p></div>
    <div class='col'><div class='num'>04</div><h3>Collect and reconcile</h3><p>Khata, suppliers, expenses and audit trail.</p></div></div>""", unsafe_allow_html=True)
    day = "date(created,'localtime')=date('now','localtime')"
    sales = scalar(f"SELECT SUM(total) FROM bills WHERE {day}") + scalar(f"SELECT SUM(total) FROM orders WHERE status='Delivered' AND {day}")
    prof = profit_of(run(f"SELECT items FROM bills WHERE {day}")) + profit_of(run(f"SELECT items FROM orders WHERE status='Delivered' AND {day}"))
    rk = risks(); exp = sum(1 for r in rk if r[1] == "Expiry")
    c = st.columns(4)
    stat(c[0], "Sales today", inr(sales), "Bills + deliveries"); stat(c[1], "Profit today (est.)", inr(prof), "Price − cost")
    stat(c[2], "Orders to handle", f"{pending_orders():02d}", "Needs action", "a")
    stat(c[3], "Udhaar to collect", inr(scalar("SELECT SUM(amount) FROM ledger")), "Outstanding", "r")
    c = st.columns(4)
    stat(c[0], "Low or empty stock", f"{scalar('SELECT COUNT(*) FROM products WHERE stock<=low_at'):02d}", "Restock", "r")
    stat(c[1], "Expiring in 30 days", f"{exp:02d}", "Check shelves", "a")
    stat(c[2], "Owed to suppliers", inr(scalar("SELECT SUM(total-paid) FROM purchases")), "Payable", "a")
    stat(c[3], "Registered customers", f"{scalar('SELECT COUNT(*) FROM customers'):02d}", "Khata book")
    st.markdown(f"<div class='attn'><b>Needs your attention · High priority queue</b> &nbsp;<span class='tag a'>{len(rk)} items flagged</span></div>", unsafe_allow_html=True)
    risk_rows(rk[:8], "q")
    if len(rk) > 8: st.button(f"See all {len(rk)} in Risk monitoring", on_click=goto, args=("Risk monitoring",))

def orders_page():
    head("ORDERS", "Phone and WhatsApp orders", "Add an order, track it, and mark Delivered to cut the stock automatically.")
    with st.expander("Add an order taken on phone or WhatsApp"):
        cat = pd.DataFrame(run("SELECT id,name,unit,price,cost,stock FROM products WHERE stock>0 ORDER BY name"))
        if cat.empty: st.info("No products in stock.")
        else:
            cat["qty"] = 0
            ed = st.data_editor(cat, hide_index=True, use_container_width=True, key="mo", disabled=["id", "name", "unit", "price", "cost", "stock"],
                                column_config={"id": None, "cost": None, "qty": st.column_config.NumberColumn("Qty", min_value=0, step=1)})
            a, b, c = st.columns(3); nm = a.text_input("Customer name", key="mon"); ph = b.text_input("Phone (10 digits)", key="mop"); sl = c.selectbox("Time slot", list(SLOT_EN.values()), key="mos")
            ad = st.text_input("Delivery address", key="moa"); pk = ed[ed.qty > 0]
            sub = float((pk.price * pk.qty).sum()); fee = 0 if sub >= SHOP["free_above"] or pk.empty else SHOP["fee"]
            st.markdown(f"Items **{len(pk)}** · Total **{inr(sub + fee)}** (delivery {inr(fee)})")
            if st.button("Save order", type="primary", disabled=pk.empty):
                dg = "".join(ch for ch in ph if ch.isdigit())
                if not nm.strip() or len(dg) < 10 or not ad.strip(): st.error("Enter the name, a 10-digit phone number and the address.")
                elif (pk.qty > pk.stock).any(): st.error("One of the quantities is more than the stock available.")
                else:
                    its = [{"name": r["name"], "unit": r["unit"], "qty": int(r["qty"]), "price": r["price"], "cost": r["cost"]} for r in pk.to_dict("records")]
                    oid = run("INSERT INTO orders(name,phone,address,items,total,slot) VALUES(?,?,?,?,?,?)", (nm.strip(), dg, ad.strip(), json.dumps(its), sub + fee, sl))
                    log("Order added", f"#{oid} {nm.strip()} ₹{sub + fee:g}"); del st.session_state["mo"]; st.rerun()
    rows = run("SELECT * FROM orders ORDER BY id DESC LIMIT 60")
    if not rows: st.info("No orders yet. Add one above.")
    for o in rows:
        items = json.loads(o["items"])
        with st.container(border=True):
            a, b, c = st.columns([3, 3, 2], vertical_alignment="center")
            a.markdown(f"**#{o['id']} · {o['name']}**<br><span class='muted'>{o['phone']} · {o['address']}<br>{o['created'][:16]} · {o.get('slot') or 'any time'}</span>", unsafe_allow_html=True)
            b.markdown("<br>".join(f"{i['name']} × {i['qty']}" for i in items) + f"<br>**₹{o['total']:g}**", unsafe_allow_html=True)
            new = c.selectbox("Status", STATUSES, index=STATUSES.index(o["status"]), key=f"s{o['id']}", label_visibility="collapsed")
            if new != o["status"] and c.button("Update", key=f"u{o['id']}", type="primary"):
                if new == "Delivered":
                    for i in items: run("UPDATE products SET stock=MAX(0,stock-?) WHERE name=?", (i["qty"], i["name"]))
                run("UPDATE orders SET status=? WHERE id=?", (new, o["id"])); sync_stock(); log("Order status", f"#{o['id']} {o['status']} → {new}"); st.rerun()
            c.link_button("Message customer", wa(o["phone"], f"Namaste {o['name']}, your order #{o['id']} from {SHOP['name']} is now: {o['status']}."))

def billing():
    head("COUNTER BILLING", "New bill", "Pick items. Stock reduces when you save the bill.")
    bill = st.session_state.setdefault("bill", {}); prods = {p["id"]: p for p in run("SELECT * FROM products WHERE stock>0 ORDER BY name")}
    left, right = st.columns([3, 2])
    with left.container(border=True):
        if not prods: st.warning("Everything is out of stock. Restock in Inventory first.")
        else:
            pid = st.selectbox("Item", list(prods), format_func=lambda i: f"{prods[i]['name']} ({prods[i]['unit']}) — ₹{prods[i]['price']:g} · {prods[i]['stock']} left")
            qty = st.number_input("Quantity", 1, 50, 1)
            if st.button("Add to bill"): bill[pid] = bill.get(pid, 0) + qty; st.rerun()
    with right.container(border=True):
        st.subheader("Bill"); sub = 0
        for i, q in list(bill.items()):
            p = prods.get(i)
            if not p: continue
            sub += p["price"] * q; a, b = st.columns([4, 1], vertical_alignment="center")
            a.write(f"{p['name']} × {q} — ₹{p['price'] * q:g}")
            if b.button("✕", key=f"rm{i}"): del bill[i]; st.rerun()
        if not bill: st.caption("Add an item to start.")
        disc = st.number_input("Discount ₹", 0.0, float(max(sub, 0)), 0.0, step=1.0) if sub else 0.0
        total = sub - disc; st.markdown(f"### Total ₹{total:g}")
        mode = st.radio("Payment", ["Cash", "UPI", "Khata"], horizontal=True)
        if mode == "UPI" and bill and total > 0: show_upi_qr(total, f"Bill payment {SHOP['name']}")
        custs = {c["id"]: c["name"] for c in run("SELECT * FROM customers ORDER BY name")}
        cid = st.selectbox("Customer (needed for khata)", [None] + list(custs), format_func=lambda i: "—" if i is None else custs[i])
        if st.button("Save bill", type="primary", disabled=not bill):
            if mode == "Khata" and not cid: st.error("Choose a customer to put this on khata.")
            elif any(q > prods[i]["stock"] for i, q in bill.items()): st.error("Not enough stock for one of the items.")
            else:
                f = disc / sub if sub else 0      # spread discount across items so profit stays correct
                items = [{"id": i, "name": prods[i]["name"], "unit": prods[i]["unit"], "qty": q, "price": round(prods[i]["price"] * (1 - f), 2), "cost": prods[i]["cost"], "gst": prods[i]["gst"] or 0} for i, q in bill.items()]
                bid = run("INSERT INTO bills(customer_id,total,mode,items) VALUES(?,?,?,?)", (cid, total, mode, json.dumps(items)))
                for i in items: run("UPDATE products SET stock=stock-? WHERE id=?", (i["qty"], i["id"]))
                if mode == "Khata": run("INSERT INTO ledger(customer_id,amount,note) VALUES(?,?,?)", (cid, total, f"Bill #{bid}"))
                sync_stock(); log("Bill saved", f"#{bid} ₹{total:g} {mode}"); st.session_state.receipt = (bid, items, total, mode); bill.clear(); st.rerun()
    if st.session_state.get("receipt"):
        bid, items, total, mode = st.session_state.receipt
        tax = sum(i["price"] * i["qty"] * i.get("gst", 0) / (100 + i.get("gst", 0)) for i in items)
        lines = [SHOP["name"], SHOP["address"]] + ([f"GSTIN: {SHOP['gstin']}"] if SHOP["gstin"] else []) + [f"Bill #{bid}", ""]
        lines += [f"{i['name']} x {i['qty']}   Rs {i['price'] * i['qty']:g}" for i in items]
        lines += ["", f"GST included: Rs {tax:.2f}", f"Total: Rs {total:g} ({mode})", "Thank you! Visit again."]
        with st.container(border=True):
            st.code("\n".join(lines), language=None)
            st.download_button("Download bill", "\n".join(lines), f"bill_{bid}.txt")
            st.download_button("Download GST invoice (print / PDF)", invoice_for_bill(bid), f"invoice_{bid}.html", "text/html", key="auto_inv", type="primary")

def inventory():
    head("INVENTORY", "Stock, cost and expiry", "Edit the table and click Save. Items that reach 0 hide from the shop. Expiry format: YYYY-MM-DD.")
    df = pd.DataFrame(run("SELECT id,name,category,unit,price,cost,gst,stock,low_at,expiry FROM products ORDER BY (stock<=low_at) DESC, category, name"))
    ed = st.data_editor(df, hide_index=True, use_container_width=True, disabled=["id"], key="inv", column_config={
        "price": st.column_config.NumberColumn("Sell ₹", min_value=0), "cost": st.column_config.NumberColumn("Cost ₹", min_value=0),
        "stock": st.column_config.NumberColumn("Stock", min_value=0, step=1), "low_at": st.column_config.NumberColumn("Alert at", min_value=0, step=1),
        "expiry": st.column_config.TextColumn("Expiry"), "gst": st.column_config.NumberColumn("GST %", min_value=0, max_value=28)})
    if st.button("Save changes", type="primary"):
        bad = [r["name"] for r in ed.to_dict("records") if r["expiry"] and days_left(r["expiry"]) is None]
        if bad: st.error("Fix the expiry date for: " + ", ".join(bad) + " (use YYYY-MM-DD)")
        else:
            for r in ed.to_dict("records"):
                run("UPDATE products SET name=?,category=?,unit=?,price=?,cost=?,gst=?,stock=?,low_at=?,expiry=? WHERE id=?",
                    (r["name"], r["category"], r["unit"], float(r["price"]), float(r["cost"] or 0), float(r["gst"] or 0), int(r["stock"]), int(r["low_at"]), r["expiry"] or None, int(r["id"])))
            sync_stock(); log("Inventory edited", "Stock/price/cost/expiry table saved"); st.success("Saved."); st.rerun()
    c1, c2 = st.columns(2)
    with c1.expander("Add a new product"):
        with st.form("addp", clear_on_submit=True):
            n = st.text_input("Name"); cat = st.text_input("Category"); u = st.text_input("Unit (e.g. 1 kg)")
            pr = st.number_input("Sell price ₹", 0.0, step=0.5); co = st.number_input("Cost price ₹", 0.0, step=0.5)
            stk = st.number_input("Opening stock", 0, step=1, value=10); la = st.number_input("Alert at", 0, step=1, value=5)
            if st.form_submit_button("Add product", type="primary") and n and cat and u:
                run("INSERT INTO products(name,category,price,cost,unit,stock,low_at) VALUES(?,?,?,?,?,?,?)", (n.strip(), cat.strip(), pr, co, u.strip(), stk, la))
                sync_stock(); log("Product added", n.strip()); st.rerun()
    with c2.expander("Delete a product"):
        names = {r["id"]: r["name"] for r in run("SELECT id,name FROM products ORDER BY name")}
        d = st.selectbox("Product", list(names), format_func=lambda i: names[i])
        if st.button("Delete"): run("DELETE FROM products WHERE id=?", (d,)); log("Product deleted", names[d]); st.rerun()
    with st.expander("Add a product photo"):
        names2 = {r["id"]: r["name"] for r in run("SELECT id,name FROM products ORDER BY name")}
        pid2 = st.selectbox("Product ", list(names2), format_func=lambda i: names2[i]); up = st.file_uploader("Photo (jpg or png, small file)", type=["jpg", "jpeg", "png"])
        if up and st.button("Save photo", type="primary"):
            run("UPDATE products SET img=? WHERE id=?", (up.getvalue(), pid2)); log("Photo added", names2[pid2]); st.success("Photo saved."); st.rerun()

def khata():
    b = balances(); custs = run("SELECT * FROM customers")
    head("KHATA / UDHAAR", "Customer credit ledger", f"Total to collect: {inr(sum(b.values()))}")
    left, right = st.columns([2, 3])
    with left:
        with st.expander("Add customer"):
            with st.form("addc", clear_on_submit=True):
                n = st.text_input("Name"); ph = st.text_input("Phone (10 digits)")
                if st.form_submit_button("Add customer", type="primary") and n and ph:
                    run("INSERT INTO customers(name,phone) VALUES(?,?)", (n.strip(), ph.strip())); log("Customer added", n.strip()); st.rerun()
        if not custs: st.info("No customers yet."); return
        custs.sort(key=lambda c: -b.get(c["id"], 0))
        cid = st.radio("Customer", [c["id"] for c in custs], label_visibility="collapsed",
                       format_func=lambda i: next(f"{c['name']} — {inr(b.get(i, 0))}" for c in custs if c["id"] == i))
    c = next(x for x in custs if x["id"] == cid); bal = b.get(cid, 0)
    with right.container(border=True):
        st.subheader(c["name"]); st.caption(c["phone"]); st.markdown(f"Balance: **{inr(bal)}**")
        if bal > 0: st.link_button("Send WhatsApp reminder", wa(c["phone"], f"Namaste {c['name']}, your pending balance at {SHOP['name']} is ₹{bal:g}. Please pay when convenient. Thank you!"))
        with st.form("entry", clear_on_submit=True):
            kind = st.radio("Entry", ["Gave on credit", "Received payment"], horizontal=True)
            amt = st.number_input("Amount ₹", 0.0, step=10.0); note = st.text_input("Note (optional)")
            if st.form_submit_button("Save entry", type="primary") and amt > 0:
                run("INSERT INTO ledger(customer_id,amount,note) VALUES(?,?,?)", (cid, amt if kind == "Gave on credit" else -amt, note))
                log("Khata entry", f"{c['name']} {kind} ₹{amt:g}"); st.rerun()
        led = run("SELECT created,note,amount FROM ledger WHERE customer_id=? ORDER BY id DESC", (cid,))
        if led: st.dataframe(pd.DataFrame(led).rename(columns={"created": "Date", "note": "Note", "amount": "Amount ₹ (+credit, −paid)"}), hide_index=True, use_container_width=True)

def suppliers():
    head("SUPPLIER RECORDS", "Suppliers and purchases", "Record stock you buy. Stock and cost price update automatically.")
    owed = {r["sid"]: r["o"] for r in run("SELECT supplier_id sid, SUM(total-paid) o FROM purchases GROUP BY supplier_id")}
    sup = run("SELECT * FROM suppliers"); prods = {p["id"]: p for p in run("SELECT id,name,unit,cost FROM products ORDER BY name")}
    stat_cols = st.columns(3)
    stat(stat_cols[0], "Suppliers", f"{len(sup):02d}", "Trusted vendors"); stat(stat_cols[1], "You owe", inr(sum(owed.values())), "Payable", "a")
    stat_cols[2].link_button("Add suppliers below", "#add-supplier", disabled=True)
    left, right = st.columns([3, 2])
    with left:
        for s in sup:
            with st.container(border=True):
                a, b = st.columns([3, 2], vertical_alignment="center")
                a.markdown(f"**{s['name']}**<br><span class='muted'>{s['phone']} · {s['deals_in'] or '—'}</span>", unsafe_allow_html=True)
                o = owed.get(s["id"], 0); b.markdown(f"<span class='tag {'a' if o > 0 else ''}'>You owe {inr(o)}</span>", unsafe_allow_html=True)
                b.link_button("Order on WhatsApp", wa(s["phone"], f"Namaste, this is {SHOP['name']}. Please share rates and send stock: "))
        if not sup: st.info("No suppliers yet. Add one on the right.")
    with right:
        with st.expander("Add supplier"):
            with st.form("adds", clear_on_submit=True):
                n = st.text_input("Name"); ph = st.text_input("Phone"); d = st.text_input("Deals in")
                if st.form_submit_button("Add supplier", type="primary") and n:
                    run("INSERT INTO suppliers(name,phone,deals_in) VALUES(?,?,?)", (n.strip(), ph.strip(), d.strip())); log("Supplier added", n.strip()); st.rerun()
        if sup and prods:
            with st.expander("Record a purchase", expanded=True):
                with st.form("buy", clear_on_submit=True):
                    sid = st.selectbox("Supplier", [s["id"] for s in sup], format_func=lambda i: next(s["name"] for s in sup if s["id"] == i))
                    pid = st.selectbox("Product", list(prods), format_func=lambda i: f"{prods[i]['name']} ({prods[i]['unit']})")
                    qty = st.number_input("Quantity bought", 1, 10000, 10); cost = st.number_input("Cost per unit ₹", 0.0, step=0.5); paid = st.number_input("Paid now ₹", 0.0, step=10.0)
                    if st.form_submit_button("Save purchase", type="primary"):
                        run("INSERT INTO purchases(supplier_id,product_id,qty,unit_cost,total,paid) VALUES(?,?,?,?,?,?)", (sid, pid, qty, cost, qty * cost, paid))
                        run("UPDATE products SET stock=stock+?, cost=? WHERE id=?", (qty, cost or prods[pid]["cost"], pid)); sync_stock()
                        log("Purchase", f"{qty} × {prods[pid]['name']} @ ₹{cost:g}, paid ₹{paid:g}"); st.rerun()
            with st.expander("Pay a supplier"):
                with st.form("pays", clear_on_submit=True):
                    sid = st.selectbox("Supplier ", [s["id"] for s in sup], format_func=lambda i: next(s["name"] for s in sup if s["id"] == i)); amt = st.number_input("Amount paid ₹", 0.0, step=100.0)
                    if st.form_submit_button("Record payment") and amt > 0:
                        run("INSERT INTO purchases(supplier_id,product_id,qty,unit_cost,total,paid) VALUES(?,?,?,?,?,?)", (sid, None, 0, 0, 0, amt)); log("Supplier paid", f"₹{amt:g}"); st.rerun()
    low = run("SELECT name,unit,stock,low_at FROM products WHERE stock<=low_at ORDER BY stock")
    if low and sup:
        with st.expander(f"Smart reorder list · {len(low)} items to buy", expanded=True):
            lines = [f"• {p['name']} ({p['unit']}) × {max(p['low_at'] * 3 - p['stock'], p['low_at'])}" for p in low]
            st.code("\n".join(lines), language=None)
            for s_, col in zip(sup[:4], st.columns(min(len(sup), 4))):
                col.link_button("Send to " + s_["name"].split()[0], wa(s_["phone"], "Namaste, " + SHOP["name"] + " needs:\n" + "\n".join(lines)))
    hist = run("SELECT p.created, s.name supplier, pr.name product, p.qty, p.unit_cost, p.total, p.paid FROM purchases p JOIN suppliers s ON s.id=p.supplier_id LEFT JOIN products pr ON pr.id=p.product_id ORDER BY p.id DESC LIMIT 30")
    if hist: st.subheader("Recent purchases"); st.dataframe(pd.DataFrame(hist), hide_index=True, use_container_width=True)

def risk_page():
    head("RISK MONITORING", "What could cost you money", "Stock-outs, expiring goods, unpaid khata, unfinished orders and supplier dues.")
    rk = risks()
    kinds = ["All"] + sorted({r[1] for r in rk}); pick = st.radio("Filter", kinds, horizontal=True, label_visibility="collapsed")
    risk_rows([r for r in rk if pick == "All" or r[1] == pick], "r")
    day = "date(created,'localtime')=date('now','localtime')"
    sales = scalar(f"SELECT SUM(total) FROM bills WHERE {day}") + scalar(f"SELECT SUM(total) FROM orders WHERE status='Delivered' AND {day}")
    text = (f"{SHOP['name']} — daily summary\nSales today: ₹{sales:g}\nOrders pending: {pending_orders()}\n"
            f"Udhaar to collect: ₹{scalar('SELECT SUM(amount) FROM ledger'):g}\nItems needing attention: {len(rk)}")
    with st.expander("Daily summary for the owner"):
        st.code(text); st.link_button("Send to my WhatsApp", wa(SHOP["phone"], text))

def audit_page():
    head("AUDIT TRAIL", "Every change, recorded", "Who did what and when. Entries cannot be edited from the app.")
    rows = run("SELECT created Time, actor Who, action Action, detail Details FROM audit ORDER BY id DESC LIMIT 300")
    if not rows: st.info("No activity yet."); return
    df = pd.DataFrame(rows); st.dataframe(df, hide_index=True, use_container_width=True)
    st.download_button("Download as CSV", df.to_csv(index=False).encode(), "audit_trail.csv", "text/csv")

def reports():
    head("REPORTS", "How your shop is doing", "Sales, profit, best sellers and money tied up in stock.")
    days = run("""SELECT d, SUM(t) t FROM (SELECT date(created,'localtime') d, total t FROM bills
                  UNION ALL SELECT date(created,'localtime'), total FROM orders WHERE status='Delivered') GROUP BY d ORDER BY d DESC LIMIT 7""")
    bills = run("SELECT items,mode,total FROM bills"); allprofit = profit_of(bills)
    c = st.columns(4)
    stat(c[0], "Stock value (selling)", inr(scalar("SELECT SUM(stock*price) FROM products")), "On shelf"); stat(c[1], "Stock value (cost)", inr(scalar("SELECT SUM(stock*cost) FROM products")), "Money tied up", "a")
    stat(c[2], "Profit from counter bills", inr(allprofit), "Estimated"); stat(c[3], "Udhaar outstanding", inr(scalar("SELECT SUM(amount) FROM ledger")), "To collect", "r")
    mon = "strftime('%Y-%m',created,'localtime')=strftime('%Y-%m','now','localtime')"
    gross = profit_of(run(f"SELECT items FROM bills WHERE {mon}")) + profit_of(run(f"SELECT items FROM orders WHERE status='Delivered' AND {mon}"))
    spend = scalar(f"SELECT SUM(amount) FROM expenses WHERE {mon}"); nc = st.columns(3)
    stat(nc[0], "Gross profit this month", inr(gross), "Price − cost"); stat(nc[1], "Expenses this month", inr(spend), "Rent, power, salary", "a")
    stat(nc[2], "Net profit this month", inr(gross - spend), "After expenses", "" if gross >= spend else "r")
    with st.container(border=True):
        st.subheader("Daily sales")
        if days: st.bar_chart(pd.DataFrame(days[::-1]).set_index("d")["t"], color="#c5f43d")
        else: st.caption("Make your first bill to see sales here.")
    c1, c2 = st.columns(2); top = {}
    for r in bills:
        for i in json.loads(r["items"]): top[i["name"]] = top.get(i["name"], 0) + i["qty"]
    with c1.container(border=True):
        st.subheader("Best sellers")
        if top: st.dataframe(pd.DataFrame(sorted(top.items(), key=lambda x: -x[1])[:6], columns=["Item", "Sold"]), hide_index=True, use_container_width=True)
        else: st.caption("No sales yet.")
    with c2.container(border=True):
        st.subheader("Payment mix"); modes = run("SELECT mode, COUNT(*) bills, SUM(total) amount FROM bills GROUP BY mode")
        if modes: st.dataframe(pd.DataFrame(modes), hide_index=True, use_container_width=True)
        else: st.caption("No bills yet.")

def expenses():
    head("BUSINESS COSTS", "Shop expenses", "Rent, electricity, salary and other costs. Reports subtracts them from profit.")
    mon = "strftime('%Y-%m',created,'localtime')=strftime('%Y-%m','now','localtime')"
    stat(st.columns(3)[0], "Spent this month", inr(scalar(f"SELECT SUM(amount) FROM expenses WHERE {mon}")), "Expenses", "a")
    with st.form("exp", clear_on_submit=True):
        c1, c2, c3 = st.columns([3, 2, 2]); t = c1.text_input("What for")
        cat = c2.selectbox("Type", ["Rent", "Utilities", "Salary", "Transport", "Packaging", "Other"]); amt = c3.number_input("Amount ₹", 0.0, step=50.0)
        if st.form_submit_button("Add expense", type="primary") and t and amt > 0:
            run("INSERT INTO expenses(title,category,amount) VALUES(?,?,?)", (t.strip(), cat, amt)); log("Expense", f"{t.strip()} ₹{amt:g}"); st.rerun()
    rows = run("SELECT created Date, title What, category Type, amount Amount FROM expenses ORDER BY id DESC LIMIT 100")
    if rows: st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    else: st.caption("No expenses recorded yet.")

def settings():
    head("SYSTEM PREFERENCES", "Shop settings", "These details show on your bills and WhatsApp messages.")
    with st.form("set"):
        a, b = st.columns(2)
        name = a.text_input("Shop name", SHOP["name"]); phone = b.text_input("WhatsApp number (with 91, no +)", SHOP["phone"])
        area = a.text_input("Area", SHOP["area"]); upi = b.text_input("UPI ID (for pay-by-UPI button)", SHOP["upi"], placeholder="shopname@upi")
        addr = st.text_input("Address", SHOP["address"]); hours = a.text_input("Opening hours", SHOP["hours"]); gstin = b.text_input("GSTIN (optional, printed on bills)", SHOP["gstin"])
        fee = a.number_input("Delivery fee ₹", 0, value=int(SHOP["fee"])); free = b.number_input("Free delivery above ₹", 0, value=int(SHOP["free_above"]))
        if st.form_submit_button("Save settings", type="primary") and _upi_ok(upi):
            for k, v in dict(name=name, phone=phone, area=area, upi=upi, address=addr, hours=hours, gstin=gstin, fee=fee, free_above=free).items():
                run("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))
            log("Settings saved", name); st.success("Saved."); st.rerun()
    with st.container(border=True):
        st.subheader("Backup and import")
        try: st.download_button("Download full backup (shop.db)", open(DB, "rb").read(), "shop_backup.db")
        except OSError: st.caption("No database file yet.")
        up = st.file_uploader("Import products from CSV (columns: name, category, unit, price, cost, stock)", type="csv")
        if up and st.button("Import products", type="primary"):
            df = pd.read_csv(up)
            if not {"name", "category", "unit", "price"} <= set(df.columns): st.error("CSV needs at least: name, category, unit, price.")
            else:
                for r in df.to_dict("records"):
                    run("INSERT INTO products(name,category,unit,price,cost,stock) VALUES(?,?,?,?,?,?)", (str(r["name"]), str(r["category"]), str(r["unit"]), float(r["price"]), float(r.get("cost", 0) or 0), int(r.get("stock", 10) or 0)))
                sync_stock(); log("CSV import", f"{len(df)} products"); st.success(f"Imported {len(df)} products.")

# ---------------- navigation ----------------
PAGES = {"Overview": overview, "Online orders": orders_page, "Counter billing": billing, "Inventory": inventory, "Khata / Udhaar": khata,
         "Suppliers": suppliers, "Expenses": expenses, "Reports": reports, "Risk monitoring": risk_page, "Audit trail": audit_page, "Settings": settings}

# ================= extra owner features: insights, customers, day close, bill history =================
CSS = """<style>
.stApp{background:radial-gradient(1200px 500px at 85% -10%,#12180e 0%,transparent 60%),#080b08}
[data-testid="stVerticalBlockBorderWrapper"]{transition:border-color .15s,transform .15s,box-shadow .15s}
[data-testid="stVerticalBlockBorderWrapper"]:hover{border-color:#3a4a2a;box-shadow:0 6px 22px rgba(0,0,0,.25)}
.stButton button,.stDownloadButton button,.stLinkButton a{border-radius:10px!important;transition:all .15s}
.stButton button:hover{transform:translateY(-1px)}
.stTabs [data-baseweb="tab-list"]{gap:6px;border-bottom:1px solid #232c1d}
.stTabs [data-baseweb="tab"]{border-radius:8px 8px 0 0;padding:8px 16px;font-weight:600}
.stTabs [aria-selected="true"]{color:#c5f43d}
[data-testid="stDataFrame"]{border:1px solid #232c1d;border-radius:12px;overflow:hidden}
h2{font-family:'JetBrains Mono',monospace;letter-spacing:-.02em}
.sec2{font-family:'JetBrains Mono',monospace;font-size:.7rem;letter-spacing:.1em;color:#6b755f;margin:22px 2px 8px}
.tip{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px dashed #232c1d;font-size:.92rem;color:#dfe9e5}
.tip:last-child{border-bottom:0}.tip b{color:#c5f43d}.dot{width:8px;height:8px;border-radius:50%;margin-top:7px;flex:none;background:#c5f43d}
.dot.r{background:#ff9b8d}.dot.a{background:#f5c26b}
.kpi-up{color:#c5f43d;font-weight:700}.kpi-down{color:#ff9b8d;font-weight:700}
</style>"""

st.markdown(CSS, unsafe_allow_html=True)
run("""CREATE TABLE IF NOT EXISTS day_close(id INTEGER PRIMARY KEY, day TEXT, opening REAL, expected REAL,
       counted REAL, diff REAL, note TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
DAY = "date(created,'localtime')=date('now','localtime')"

# ---------- shared helper: every item sold in the last N days (counter bills + delivered orders) ----------
def lines(days):
    out = []
    for src, extra in (("bills", ""), ("orders", " AND status='Delivered'")):
        q = (f"SELECT datetime(created,'localtime') w, items FROM {src} "
             f"WHERE date(created,'localtime')>=date('now','localtime',?){extra}")
        for r in run(q, (f"-{days} days",)):
            for i in json.loads(r["items"]):
                out.append({"when": r["w"], "name": i["name"], "qty": i["qty"], "rev": i["price"] * i["qty"],
                            "profit": (i["price"] - i.get("cost", 0)) * i["qty"]})
    return pd.DataFrame(out, columns=["when", "name", "qty", "rev", "profit"])

def tips(items):
    for lvl, html in items:
        st.markdown(f"<div class='tip'><span class='dot {lvl}'></span><div>{html}</div></div>", unsafe_allow_html=True)

# ---------- Overview add-on ----------

def overview_plus():
    overview()
    df = lines(14)
    st.markdown("<div class='sec2'>QUICK ACTIONS</div>", unsafe_allow_html=True)
    q = st.columns(4)
    for col, (label, page) in zip(q, [("＋ New bill", "Counter billing"), ("📦 Receive stock", "Suppliers"),
                                      ("📒 Collect udhaar", "Khata / Udhaar"), ("🧾 Close the day", "Day close")]):
        col.button(label, key="qa" + page, on_click=goto, args=(page,), use_container_width=True)
    left, right = st.columns([3, 2])
    with left.container(border=True):
        st.subheader("Sales, last 14 days")
        if df.empty: st.caption("Sales appear here after your first bill.")
        else:
            d = df.assign(day=df["when"].str[:10]).groupby("day")[["rev", "profit"]].sum().rename(columns={"rev": "Sales", "profit": "Profit"})
            st.area_chart(d, color=["#c5f43d", "#f5c26b"])
    with right.container(border=True):
        st.subheader("Smart suggestions")
        out = []
        bal = {r["n"]: r["b"] for r in run("SELECT c.name n, SUM(l.amount) b FROM ledger l JOIN customers c ON c.id=l.customer_id GROUP BY c.id HAVING b>=500 ORDER BY b DESC LIMIT 3")}
        for n, b in bal.items(): out.append(("r", f"Collect <b>{inr(b)}</b> from {n}"))
        daily = (df.groupby("name").qty.sum() / 14) if not df.empty else pd.Series(dtype=float)
        for p in run("SELECT name,stock FROM products WHERE stock>0"):
            d = daily.get(p["name"], 0)
            if d > 0 and p["stock"] / d <= 4: out.append(("a", f"<b>{p['name']}</b> lasts about {p['stock'] / d:.0f} more days. Reorder."))
        for p in run("SELECT name,expiry,stock FROM products WHERE expiry IS NOT NULL AND expiry<>'' AND stock>0"):
            dl = days_left(p["expiry"])
            if dl is not None and 0 <= dl <= 14: out.append(("a", f"Run a discount on <b>{p['name']}</b>. Expires in {dl} days."))
        dead = [p for p in run("SELECT name,stock,cost,price FROM products WHERE stock>0") if p["name"] not in daily.index]
        if dead and not df.empty: out.append(("", f"<b>{len(dead)}</b> items did not sell in 14 days, worth <b>{inr(sum(p['stock'] * (p['cost'] or p['price']) for p in dead))}</b>."))
        tips(out[:7] or [("", "Everything looks healthy. Nice work.")])

# ---------- Insights ----------
def insights():
    head("INSIGHTS", "Where your money is made", "Last 30 days of counter bills and delivered online orders.")
    df = lines(30)
    prods = pd.DataFrame(run("SELECT name,category,price,cost,stock FROM products"))
    t1, t2, t3 = st.tabs(["Performance", "Stock health", "Pricing"])
    with t1:
        if df.empty: st.info("Make some bills and this page fills up with trends.");
        else:
            df["category"] = df.name.map(dict(zip(prods.name, prods.category))).fillna("Other")
            df["day"], df["hour"] = df["when"].str[:10], df["when"].str[11:13].astype(int)
            rev, prof = df.rev.sum(), df.profit.sum()
            c = st.columns(4)
            stat(c[0], "Revenue (30 days)", inr(rev), "Sales"); stat(c[1], "Profit (30 days, est.)", inr(prof), "Before expenses")
            stat(c[2], "Margin", f"{prof / rev * 100:.1f}%" if rev else "0%", "Profit ÷ sales")
            stat(c[3], "Average counter bill", inr(scalar("SELECT AVG(total) FROM bills WHERE date(created,'localtime')>=date('now','localtime','-30 days')")), "Per bill")
            t = date.today(); a, b = (t - timedelta(7)).isoformat(), (t - timedelta(14)).isoformat()
            wk, pv = df[df.day > a].rev.sum(), df[(df.day <= a) & (df.day > b)].rev.sum()
            if pv:
                ch = (wk - pv) / pv * 100
                st.markdown(f"Last 7 days **{inr(wk)}** vs previous 7 days **{inr(pv)}** · <span class='{'kpi-up' if ch >= 0 else 'kpi-down'}'>{'▲' if ch >= 0 else '▼'} {abs(ch):.0f}%</span>", unsafe_allow_html=True)
            l, r = st.columns(2)
            with l.container(border=True):
                st.subheader("Profit by category")
                cat = df.groupby("category").agg(Sales=("rev", "sum"), Profit=("profit", "sum")).round(0)
                cat["Margin %"] = (cat.Profit / cat.Sales * 100).round(1); st.dataframe(cat.sort_values("Profit", ascending=False), use_container_width=True)
            with r.container(border=True):
                st.subheader("Busiest hours")
                st.bar_chart(df.groupby("hour").rev.sum().reindex(range(6, 23), fill_value=0), color="#c5f43d")
            with st.container(border=True):
                st.subheader("Top 8 items by profit")
                top = df.groupby("name").agg(Sold=("qty", "sum"), Sales=("rev", "sum"), Profit=("profit", "sum")).round(0).sort_values("Profit", ascending=False).head(8)
                st.dataframe(top, use_container_width=True)
    with t2:
        daily = (df.groupby("name").qty.sum() / 30) if not df.empty else pd.Series(dtype=float)
        rows = []
        for p in prods.itertuples():
            d = daily.get(p.name, 0)
            if d > 0 and p.stock / d <= 7:
                rows.append({"Item": p.name, "In stock": p.stock, "Sells / day": round(d, 1), "Days left": round(p.stock / d, 1), "Buy for 2 weeks": max(1, math.ceil(d * 14 - p.stock))})
        with st.container(border=True):
            st.subheader("Running out within a week")
            if rows: st.dataframe(pd.DataFrame(rows).sort_values("Days left"), hide_index=True, use_container_width=True)
            else: st.caption("Nothing is about to run out, based on recent sales.")
        dead = prods[(prods.stock > 0) & ~prods.name.isin(daily.index)].copy() if not prods.empty else prods
        with st.container(border=True):
            st.subheader("Dead stock: no sale in 30 days")
            if len(dead) and not df.empty:
                dead["Money tied up ₹"] = (dead.stock * dead.cost.where(dead.cost > 0, dead.price)).round(0)
                st.markdown(f"**{inr(dead['Money tied up ₹'].sum())}** is sitting on slow items. Consider a combo offer or a small discount.")
                st.dataframe(dead[["name", "stock", "Money tied up ₹"]].rename(columns={"name": "Item", "stock": "In stock"}), hide_index=True, use_container_width=True)
            else: st.caption("No dead stock found.")
    with t3:
        p2 = prods[prods.cost > 0].copy() if not prods.empty else prods
        if len(p2):
            p2["Margin %"] = ((p2.price - p2.cost) / p2.price * 100).round(1); p2["Profit / unit ₹"] = (p2.price - p2.cost).round(1)
            with st.container(border=True):
                st.subheader("Thin margins (under 10%)")
                thin = p2[p2["Margin %"] < 10]
                if len(thin): st.dataframe(thin[["name", "price", "cost", "Margin %"]].rename(columns={"name": "Item", "price": "Sell ₹", "cost": "Cost ₹"}), hide_index=True, use_container_width=True)
                else: st.caption("All items earn at least 10%.")
        miss = prods[prods.cost <= 0].name.tolist() if not prods.empty else []
        if miss: st.warning("Cost price missing for: " + ", ".join(miss) + ". Profit numbers are overstated until you fill it in Inventory.")

# ---------- Customers ----------
def customers_page():
    head("CUSTOMERS", "Know your regulars", "Top buyers, customers who stopped coming, and your online repeat buyers.")
    rows = []
    for c in run("SELECT * FROM customers"):
        ph = "".join(ch for ch in c["phone"] if ch.isdigit())[-10:]
        b = run("SELECT COUNT(*) n, COALESCE(SUM(total),0) s, MAX(created) l FROM bills WHERE customer_id=?", (c["id"],))[0]
        o = run("SELECT COUNT(*) n, COALESCE(SUM(total),0) s, MAX(created) l FROM orders WHERE phone LIKE ? AND status<>'Cancelled'", ("%" + ph,))[0]
        last = max([x for x in (b["l"], o["l"]) if x], default=None)
        rows.append({"Customer": c["name"], "Phone": c["phone"], "Visits": b["n"] + o["n"], "Spent ₹": b["s"] + o["s"], "Last seen": last[:10] if last else "", "name": c["name"]})
    t1, t2, t3 = st.tabs(["Top customers", "Win-back", "Online buyers"])
    with t1:
        if rows: st.dataframe(pd.DataFrame(rows).drop(columns="name").sort_values("Spent ₹", ascending=False), hide_index=True, use_container_width=True)
        else: st.info("Add customers in Khata / Udhaar to see them here.")
    with t2:
        gap = st.slider("Not seen for (days)", 7, 90, 30)
        offer = st.text_input("Offer to mention", "10% off on your next purchase this week")
        cold = [r for r in rows if r["Last seen"] and (date.today() - date.fromisoformat(r["Last seen"])).days >= gap]
        if not cold: st.success("No one has gone quiet. Great retention.")
        for r in cold:
            with st.container(border=True):
                a, b = st.columns([4, 1.6], vertical_alignment="center")
                a.markdown(f"**{r['Customer']}**<br><span class='muted'>Last seen {r['Last seen']} · lifetime ₹{r['Spent ₹']:g}</span>", unsafe_allow_html=True)
                b.link_button("WhatsApp offer", wa(r["Phone"], f"Namaste {r['Customer']}, we miss you at {SHOP['name']}! {offer}. Visit or order online anytime."))
    with t3:
        on = run("SELECT name, phone, COUNT(*) orders, SUM(total) spent, MAX(created) last FROM orders WHERE status<>'Cancelled' GROUP BY phone ORDER BY spent DESC LIMIT 50")
        if on: st.dataframe(pd.DataFrame(on).rename(columns={"name": "Name", "phone": "Phone", "orders": "Orders", "spent": "Spent ₹", "last": "Last order"}), hide_index=True, use_container_width=True)
        else: st.info("No online orders yet.")

# ---------- Day close (cash book) ----------
def day_close():
    head("DAY CLOSE", "Cash book", "Match the cash drawer with the app before you shut the shop.")
    cash = scalar(f"SELECT SUM(total) FROM bills WHERE mode='Cash' AND {DAY}")
    upi = scalar(f"SELECT SUM(total) FROM bills WHERE mode='UPI' AND {DAY}")
    kh = scalar(f"SELECT SUM(total) FROM bills WHERE mode='Khata' AND {DAY}")
    recv = -scalar(f"SELECT SUM(amount) FROM ledger WHERE amount<0 AND {DAY}")
    exp = scalar(f"SELECT SUM(amount) FROM expenses WHERE {DAY}")
    paid = scalar(f"SELECT SUM(paid) FROM purchases WHERE {DAY}")
    c = st.columns(4)
    stat(c[0], "Cash sales", inr(cash), "Counter"); stat(c[1], "UPI sales", inr(upi), "Counter"); stat(c[2], "Given on khata", inr(kh), "Credit", "a"); stat(c[3], "Khata received", inr(recv), "Collections")
    last = run("SELECT counted FROM day_close ORDER BY id DESC LIMIT 1")
    with st.container(border=True):
        a, b = st.columns(2)
        opening = a.number_input("Opening cash ₹ (yesterday's closing)", 0.0, value=float(last[0]["counted"]) if last else 0.0, step=100.0)
        cod = b.number_input("Cash collected on home deliveries ₹", 0.0, step=50.0)
        upi_k = a.number_input("Of khata received, how much came by UPI ₹", 0.0, max_value=float(max(recv, 0)), step=50.0)
        counted = b.number_input("Cash counted in drawer ₹", 0.0, step=50.0)
        expected = opening + cash + cod + recv - upi_k - exp - paid
        st.markdown(f"Expected in drawer: **{inr(expected)}**  =  opening + cash sales + deliveries + khata cash − expenses ({inr(exp)}) − supplier payments ({inr(paid)})")
        diff = counted - expected
        if counted:
            (st.success if abs(diff) < 1 else st.warning)("Cash matches." if abs(diff) < 1 else f"{'Excess' if diff > 0 else 'Short'} by {inr(abs(diff))}. Check bills, expenses and khata entries.")
        note = st.text_input("Note (optional)")
        if st.button("Save day close", type="primary", disabled=not counted):
            run("INSERT INTO day_close(day,opening,expected,counted,diff,note) VALUES(?,?,?,?,?,?)", (date.today().isoformat(), opening, expected, counted, diff, note))
            log("Day closed", f"Expected ₹{expected:g}, counted ₹{counted:g}, diff ₹{diff:g}"); st.success("Day close saved."); st.rerun()
    hist = run("SELECT day Date, opening Opening, expected Expected, counted Counted, diff Difference, note Note FROM day_close ORDER BY id DESC LIMIT 30")
    if hist: st.subheader("Previous closes"); st.dataframe(pd.DataFrame(hist), hide_index=True, use_container_width=True)

# ---------- Bill history ----------
def bill_history():
    head("BILL HISTORY", "Find, reprint or cancel a bill", "Voiding a bill puts the stock back and reverses any khata entry. The action is kept in the audit trail.")
    q = st.text_input("Search by bill number or customer", placeholder="e.g. 12 or Ramesh").strip().lower()
    for b in run("SELECT b.*, c.name cname FROM bills b LEFT JOIN customers c ON c.id=b.customer_id ORDER BY b.id DESC LIMIT 80"):
        if q and q not in str(b["id"]) and q not in (b["cname"] or "").lower(): continue
        items = json.loads(b["items"])
        with st.expander(f"#{b['id']} · {b['created'][:16]} · {inr(b['total'])} · {b['mode']}" + (f" · {b['cname']}" if b["cname"] else "")):
            st.dataframe(pd.DataFrame([{"Item": i["name"], "Qty": i["qty"], "Rate ₹": i["price"], "Amount ₹": round(i["price"] * i["qty"], 2)} for i in items]), hide_index=True, use_container_width=True)
            text = "\n".join([SHOP["name"], SHOP["address"], f"Bill #{b['id']}  {b['created'][:16]}", ""] + [f"{i['name']} x {i['qty']}   Rs {i['price'] * i['qty']:g}" for i in items] + ["", f"Total: Rs {b['total']:g} ({b['mode']})", "Thank you! Visit again."])
            a, c = st.columns(2)
            a.download_button("Download copy", text, f"bill_{b['id']}.txt", key=f"dl{b['id']}")
            ok = c.checkbox("Goods returned or bill entered by mistake", key=f"ok{b['id']}")
            if c.button("Void bill and restore stock", key=f"vd{b['id']}", disabled=not ok):
                for i in items:
                    if i.get("id"): run("UPDATE products SET stock=stock+? WHERE id=?", (i["qty"], i["id"]))
                if b["mode"] == "Khata": run("DELETE FROM ledger WHERE customer_id=? AND note=?", (b["customer_id"], f"Bill #{b['id']}"))
                run("DELETE FROM bills WHERE id=?", (b["id"],)); sync_stock(); log("Bill voided", f"#{b['id']} ₹{b['total']:g} {b['mode']}"); st.rerun()

PAGES.update({"Overview": overview_plus, "Insights": insights, "Customers": customers_page, "Day close": day_close, "Bill history": bill_history})
NAV.insert(2, ("ANALYTICS", ["Insights", "Customers", "Day close", "Bill history"]))

# ================= control features: credit control, wastage, finance =================
REASONS = ["Expired", "Damaged", "Spoiled", "Theft / loss", "Other"]

run("""CREATE TABLE IF NOT EXISTS wastage(id INTEGER PRIMARY KEY, product_id INTEGER, name TEXT, qty INTEGER,
       reason TEXT, loss REAL, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
run("CREATE TABLE IF NOT EXISTS credit_limits(customer_id INTEGER PRIMARY KEY, lim REAL)")
MON = "strftime('%Y-%m',created,'localtime')=?"

# ---------- Credit control ----------
def credit():
    head("CREDIT CONTROL", "Keep udhaar under control", "Set a limit per customer. Customers over the limit are flagged so you can stop new credit.")
    row = run("SELECT v FROM settings WHERE k='credit_default'")
    default = st.number_input("Default limit for customers without one (₹)", 0, value=int(float(row[0]["v"])) if row else 2000, step=500)
    if st.button("Save default"):
        run("INSERT INTO settings(k,v) VALUES('credit_default',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (str(default),)); st.rerun()
    bal = balances(); data = []
    for c in run("SELECT c.*, l.lim FROM customers c LEFT JOIN credit_limits l ON l.customer_id=c.id"):
        b, lim = bal.get(c["id"], 0), c["lim"] if c["lim"] is not None else default
        lp = run("SELECT MAX(created) m FROM ledger WHERE customer_id=? AND amount<0", (c["id"],))[0]["m"]
        used = b / lim * 100 if lim else (100 if b > 0 else 0)
        data.append({"id": c["id"], "phone": c["phone"], "Customer": c["name"], "Balance ₹": b, "Limit ₹": float(lim), "Used": min(100, max(0, used)),
                     "Days since last payment": (date.today() - date.fromisoformat(lp[:10])).days if lp else None,
                     "Status": "Over limit" if used >= 100 else "Near limit" if used >= 80 else "OK"})
    if not data: st.info("Add customers in Khata / Udhaar first."); return
    df = pd.DataFrame(data).sort_values("Used", ascending=False)
    over = df[df.Status != "OK"]
    c = st.columns(3)
    stat(c[0], "Customers over limit", f"{(df.Status == 'Over limit').sum():02d}", "Stop new credit", "r")
    stat(c[1], "Near limit (80%+)", f"{(df.Status == 'Near limit').sum():02d}", "Watch", "a")
    stat(c[2], "Total outstanding", inr(df["Balance ₹"].sum()), "Udhaar")
    ed = st.data_editor(df.drop(columns="phone"), hide_index=True, use_container_width=True, key="credit_ed",
                        disabled=[x for x in df.columns if x not in ("Limit ₹",) and x != "phone"],
                        column_config={"id": None, "Used": st.column_config.ProgressColumn("Limit used", min_value=0, max_value=100, format="%d%%"),
                                       "Limit ₹": st.column_config.NumberColumn("Limit ₹ (editable)", min_value=0, step=500)})
    if st.button("Save limits", type="primary"):
        for r in ed.to_dict("records"):
            run("INSERT INTO credit_limits(customer_id,lim) VALUES(?,?) ON CONFLICT(customer_id) DO UPDATE SET lim=excluded.lim", (int(r["id"]), float(r["Limit ₹"])))
        log("Credit limits", "Updated"); st.success("Saved."); st.rerun()
    for r in over.to_dict("records"):
        if r["Balance ₹"] > 0:
            st.link_button(f"Remind {r['Customer']} ({inr(r['Balance ₹'])})", wa(r["phone"], f"Namaste {r['Customer']}, your pending balance at {SHOP['name']} is ₹{r['Balance ₹']:g}, which has reached the credit limit. Please clear it soon. Thank you!"))

# ---------- Wastage ----------
def wastage():
    head("WASTAGE", "Record losses honestly", "Expired, damaged or lost goods reduce stock and show up as a loss in Finance.")
    prods = {p["id"]: p for p in run("SELECT id,name,unit,cost,price,stock,expiry FROM products WHERE stock>0 ORDER BY name")}
    month = date.today().strftime("%Y-%m")
    c = st.columns(3)
    stat(c[0], "Loss this month", inr(scalar(f"SELECT SUM(loss) FROM wastage WHERE {MON}", (month,))), "At cost", "r")
    stat(c[1], "Entries this month", f"{scalar(f'SELECT COUNT(*) FROM wastage WHERE {MON}', (month,)):02d}", "Records")
    expired = [p for p in prods.values() if p["expiry"] and (days_left(p["expiry"]) or 0) < 0 and days_left(p["expiry"]) is not None]
    stat(c[2], "Expired on shelf", f"{len(expired):02d}", "Write off", "r" if expired else "")
    if expired and st.button(f"Write off all {len(expired)} expired items", type="primary"):
        for p in expired:
            run("INSERT INTO wastage(product_id,name,qty,reason,loss) VALUES(?,?,?,?,?)", (p["id"], p["name"], p["stock"], "Expired", p["stock"] * (p["cost"] or 0)))
            run("UPDATE products SET stock=0, expiry=NULL WHERE id=?", (p["id"],)); log("Wastage", f"{p['stock']} × {p['name']} expired")
        sync_stock(); st.rerun()
    if prods:
        with st.form("waste", clear_on_submit=True):
            a, b, d = st.columns([3, 1, 2])
            pid = a.selectbox("Product", list(prods), format_func=lambda i: f"{prods[i]['name']} ({prods[i]['unit']}) · {prods[i]['stock']} in stock")
            qty = b.number_input("Qty", 1, 10000, 1); reason = d.selectbox("Reason", REASONS)
            if st.form_submit_button("Record wastage", type="primary"):
                p = prods[pid]; q = min(qty, p["stock"])
                run("INSERT INTO wastage(product_id,name,qty,reason,loss) VALUES(?,?,?,?,?)", (pid, p["name"], q, reason, q * (p["cost"] or 0)))
                run("UPDATE products SET stock=stock-? WHERE id=?", (q, pid)); sync_stock(); log("Wastage", f"{q} × {p['name']} ({reason})"); st.rerun()
    h = run("SELECT created Date, name Item, qty Qty, reason Reason, loss 'Loss ₹' FROM wastage ORDER BY id DESC LIMIT 100")
    if h:
        df = pd.DataFrame(h)
        l, r = st.columns([2, 3])
        with l.container(border=True):
            st.subheader("By reason"); st.bar_chart(df.groupby("Reason")["Loss ₹"].sum(), color="#ff9b8d")
        with r.container(border=True):
            st.subheader("History"); st.dataframe(df, hide_index=True, use_container_width=True)

# ---------- Finance ----------
def month_items(ym):
    out = []
    for src, extra in (("bills", ""), ("orders", " AND status='Delivered'")):
        for r in run(f"SELECT items FROM {src} WHERE {MON}{extra}", (ym,)): out += json.loads(r["items"])
    return out

def finance():
    head("FINANCE", "Profit & loss, GST and exports", "Monthly numbers you can hand to your accountant.")
    y, m, months = date.today().year, date.today().month, []
    for _ in range(6):
        months.append(f"{y}-{m:02d}"); m -= 1
        if m == 0: m, y = 12, y - 1
    ym = st.selectbox("Month", months)
    items = month_items(ym)
    t1, t2, t3 = st.tabs(["Profit & loss", "GST summary", "Exports"])
    with t1:
        rev = sum(i["price"] * i["qty"] for i in items); gross = sum((i["price"] - i.get("cost", 0)) * i["qty"] for i in items)
        exp = scalar(f"SELECT SUM(amount) FROM expenses WHERE {MON}", (ym,)); waste = scalar(f"SELECT SUM(loss) FROM wastage WHERE {MON}", (ym,))
        net = gross - exp - waste
        c = st.columns(4)
        stat(c[0], "Sales", inr(rev), "Items sold"); stat(c[1], "Gross profit", inr(gross), "Price − cost")
        stat(c[2], "Expenses + wastage", inr(exp + waste), "Costs", "a"); stat(c[3], "Net profit", inr(net), "Take-home", "" if net >= 0 else "r")
        with st.container(border=True):
            st.subheader("Statement")
            st.dataframe(pd.DataFrame([("Sales", rev), ("Cost of goods sold", -(rev - gross)), ("Gross profit", gross), ("Shop expenses", -exp),
                                       ("Wastage and losses", -waste), ("Net profit", net)], columns=["Line", "₹"]).round(0), hide_index=True, use_container_width=True)
            if rev: st.caption(f"Net margin {net / rev * 100:.1f}% of sales.")
    with t2:
        gmap = {p["name"]: p["gst"] or 0 for p in run("SELECT name,gst FROM products")}; by = {}
        for i in items:
            rate = i.get("gst") or gmap.get(i["name"], 0); amt = i["price"] * i["qty"]; tx = amt * 100 / (100 + rate)
            d = by.setdefault(rate, [0, 0]); d[0] += tx; d[1] += amt - tx
        if by:
            df = pd.DataFrame([{"GST rate %": r, "Taxable value ₹": v[0], "CGST ₹": v[1] / 2, "SGST ₹": v[1] / 2, "Total tax ₹": v[1]} for r, v in sorted(by.items())]).round(2)
            st.dataframe(df, hide_index=True, use_container_width=True)
            st.download_button("Download GST summary", df.to_csv(index=False).encode(), f"gst_{ym}.csv", "text/csv")
            st.caption("Assumes selling prices include GST, the same as your printed bills. Confirm with your accountant before filing.")
        else: st.info("No sales this month.")
    with t3:
        sets = {"Counter bills": "SELECT id,created,total,mode,customer_id FROM bills", "Online orders": "SELECT id,created,name,phone,total,status,slot FROM orders",
                "Khata ledger": "SELECT * FROM ledger", "Inventory": "SELECT id,name,category,unit,price,cost,gst,stock,expiry FROM products",
                "Expenses": "SELECT * FROM expenses", "Wastage": "SELECT * FROM wastage", "Audit trail": "SELECT * FROM audit"}
        cols = st.columns(3)
        for k, (name, q) in enumerate(sets.items()):
            rows = run(q)
            cols[k % 3].download_button(f"{name} (CSV)", pd.DataFrame(rows).to_csv(index=False).encode() if rows else b"", f"{name.lower().replace(' ', '_')}.csv", "text/csv", key="ex" + name, use_container_width=True, disabled=not rows)

PAGES.update({"Credit control": credit, "Wastage": wastage, "Finance": finance})
NAV.insert(3, ("CONTROL", ["Credit control", "Wastage", "Finance"]))


# ================= owner tools: delivery planner, price manager, stock count, tasks, notice board, security =================
import hashlib, hmac
run("CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, title TEXT, due TEXT, done INTEGER DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP)")

try:   # one-time dark theme file so charts, tables and inputs match the interface (applies from the next start)
    _cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".streamlit", "config.toml")
    if not os.path.exists(_cfg) or "c5f43d" not in open(_cfg).read():
        os.makedirs(os.path.dirname(_cfg), exist_ok=True)
        open(_cfg, "w").write('[theme]\nbase="dark"\nprimaryColor="#c5f43d"\nbackgroundColor="#080b08"\nsecondaryBackgroundColor="#0f140d"\ntextColor="#eef1e9"\n')
except OSError: pass

st.markdown("""<style>
/* readability: every label, caption, input and button stays clearly visible */
[data-testid="stMarkdownContainer"] p,[data-testid="stMarkdownContainer"] li,[data-testid="stWidgetLabel"] p,label p,[data-testid="stCheckbox"] p,[data-testid="stRadio"] p{color:#e8ece4}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p{color:#8a9484!important}
.stApp h1,.stApp h2,.stApp h3,.stApp h4{color:#fff}
input,textarea,[data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"]>div{background:#0b100a!important;color:#eef1e9!important;border-color:#34402a!important}
[data-baseweb="select"] *,[data-baseweb="popover"] li,[data-baseweb="menu"] li{color:#eef1e9}
[data-baseweb="popover"] ul,[data-baseweb="menu"]{background:#0f140d!important}
input::placeholder,textarea::placeholder{color:#6b755f!important}
[data-testid="stExpander"] details{background:#0f140d;border:1px solid #232c1d;border-radius:12px}
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary p{color:#eef1e9!important}
[data-testid="stAlert"] *{color:#eef1e9!important}
code,pre{color:#dfe9c8!important;background:#0a0e09!important}
a{color:#d4f77a}
.stButton button p,.stDownloadButton button p,.stLinkButton a p{color:inherit}
.stDownloadButton button,.stLinkButton a{background:#0f140d;border:1px solid #232c1d;color:#eef1e9!important}
button[kind^="primary"],button[data-testid^="stBaseButton-primary"],a[data-testid^="stBaseLinkButton-primary"]{background:#c5f43d!important;color:#0b1005!important;border:0!important}
button[kind^="primary"] p,button[data-testid^="stBaseButton-primary"] p,a[data-testid^="stBaseLinkButton-primary"] p{color:#0b1005!important}
[data-testid="stSidebar"] button[kind^="primary"],[data-testid="stSidebar"] button[data-testid^="stBaseButton-primary"]{background:#0f140d!important;color:#c5f43d!important;border:1px solid #232c1d!important}
[data-testid="stSidebar"] button[kind^="primary"] p,[data-testid="stSidebar"] button[data-testid^="stBaseButton-primary"] p{color:#c5f43d!important}
[data-testid="stSidebar"] button p{color:#c9d1c0}
.stTabs [data-baseweb="tab"]{color:#c9d1c0}
</style>""", unsafe_allow_html=True)

def put_setting(k, v): run("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))

def delivery_page():
    head("DELIVERY PLANNER", "Today's delivery run", "Pending orders grouped by time slot, with a combined pick list for packing.")
    rows = run("SELECT * FROM orders WHERE status IN ('New','Packed') ORDER BY slot, id")
    if not rows: st.success("No pending deliveries. Every order is delivered."); return
    c = st.columns(3)
    stat(c[0], "Orders to deliver", f"{len(rows):02d}", "Pending", "a"); stat(c[1], "Order value", inr(sum(r["total"] for r in rows)), "To collect or settle")
    stat(c[2], "Still to pack", f"{sum(r['status'] == 'New' for r in rows):02d}", "Status: New", "r")
    pick, sheet, groups = {}, [], {}
    for r in rows: groups.setdefault(r["slot"] or "Any time", []).append(r)
    for slot, grp in groups.items():
        st.subheader(slot)
        for o in grp:
            items = json.loads(o["items"])
            for i in items: pick[(i["name"], i["unit"])] = pick.get((i["name"], i["unit"]), 0) + i["qty"]
            sheet.append(f"[{slot}] #{o['id']} {o['name']} {o['phone']}\n   {o['address']}\n   " + ", ".join(f"{i['name']} x{i['qty']}" for i in items) + f"\n   Total Rs {o['total']:g} ({o['status']})")
            with st.container(border=True):
                a, b, d = st.columns([4, 4, 2], vertical_alignment="center")
                a.markdown(f"**#{o['id']} · {o['name']}**<br><span class='muted'>{o['phone']}<br>{o['address']}</span>", unsafe_allow_html=True)
                b.markdown("<br>".join(f"{i['name']} × {i['qty']}" for i in items) + f"<br>**₹{o['total']:g}** · {o['status']}", unsafe_allow_html=True)
                d.link_button("Open map", "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(o["address"]), use_container_width=True)
                d.link_button("WhatsApp customer", wa(o["phone"], f"Namaste {o['name']}, your order #{o['id']} from {SHOP['name']} is on the way."), use_container_width=True)
    with st.container(border=True):
        st.subheader("Pick list (all orders combined)")
        txt = "\n".join(f"• {n} ({u}) × {q}" for (n, u), q in sorted(pick.items()))
        st.code(txt, language=None)
        st.download_button("Download run sheet", "\n\n".join(sheet) + "\n\nPICK LIST\n" + txt, "delivery_run_sheet.txt")

def price_manager():
    head("PRICE MANAGER", "Change prices in bulk", "Pick a category, set a percentage, check the preview, then apply. Every change is logged.")
    cats = [r["category"] for r in run("SELECT DISTINCT category FROM products ORDER BY category")]
    a, b, c = st.columns(3)
    cat = a.selectbox("Category", ["All"] + cats); pct = b.number_input("Change %", -50.0, 100.0, 5.0, step=0.5); rnd = c.selectbox("Round to", ["₹1", "₹0.5", "No rounding"])
    rows = run("SELECT id,name,price,cost FROM products" + ("" if cat == "All" else " WHERE category=?"), () if cat == "All" else (cat,))
    step = {"₹1": 1, "₹0.5": 0.5}.get(rnd)
    def newp(p): v = p * (1 + pct / 100); return round(round(v / step) * step, 2) if step else round(v, 2)
    df = pd.DataFrame([{"id": r["id"], "Item": r["name"], "Old ₹": r["price"], "New ₹": newp(r["price"]), "Cost ₹": r["cost"],
                        "Margin after %": round((newp(r["price"]) - r["cost"]) / newp(r["price"]) * 100, 1) if r["cost"] and newp(r["price"]) > 0 else None} for r in rows])
    if df.empty: st.info("No products in this category."); return
    st.dataframe(df.drop(columns="id"), hide_index=True, use_container_width=True)
    loss = df[(df["Margin after %"].notna()) & (df["Margin after %"] < 0)]
    if len(loss): st.warning(f"{len(loss)} items would sell below cost: " + ", ".join(loss["Item"]))
    if st.button(f"Apply to {len(df)} items", type="primary"):
        for r in df.to_dict("records"): run("UPDATE products SET price=? WHERE id=?", (float(r["New ₹"]), int(r["id"])))
        log("Bulk price change", f"{cat} {pct:+g}% on {len(df)} items"); st.success("Prices updated."); st.rerun()

def stock_count():
    head("STOCK COUNT", "Match the shelf with the system", "Type what you physically counted. Differences are adjusted and shortages are recorded as wastage.")
    df = pd.DataFrame(run("SELECT id,name,category,unit,stock,cost FROM products ORDER BY category,name"))
    if df.empty: st.info("No products yet."); return
    df["counted"] = df["stock"]
    ed = st.data_editor(df, hide_index=True, use_container_width=True, key="sc", disabled=[x for x in df.columns if x != "counted"],
                        column_config={"id": None, "cost": None, "counted": st.column_config.NumberColumn("Counted on shelf", min_value=0, step=1)})
    d = ed[ed.counted != ed.stock].copy(); d["diff"] = d.counted - d.stock
    if d.empty: st.caption("No differences yet. Change the Counted column wherever the shelf differs."); return
    short = d[d["diff"] < 0]; loss = float((-short["diff"] * short["cost"]).sum())
    c = st.columns(3)
    stat(c[0], "Items that differ", f"{len(d):02d}", "To adjust", "a"); stat(c[1], "Shortage value", inr(loss), "At cost", "r"); stat(c[2], "Extra found", f"{int((d['diff'] > 0).sum()):02d}", "Items")
    st.dataframe(d[["name", "stock", "counted", "diff"]].rename(columns={"name": "Item", "stock": "System", "counted": "Counted", "diff": "Difference"}), hide_index=True, use_container_width=True)
    if st.button("Apply adjustments", type="primary"):
        for r in d.to_dict("records"):
            if r["diff"] < 0: run("INSERT INTO wastage(product_id,name,qty,reason,loss) VALUES(?,?,?,?,?)", (int(r["id"]), r["name"], int(-r["diff"]), "Stock count", float(-r["diff"] * r["cost"])))
            run("UPDATE products SET stock=? WHERE id=?", (int(r["counted"]), int(r["id"])))
        sync_stock(); log("Stock count", f"{len(d)} items adjusted, shortage ₹{loss:g}"); st.success("Stock updated."); st.rerun()

def _toggle(i): run("UPDATE tasks SET done=1-done WHERE id=?", (i,))
def _drop(i): run("DELETE FROM tasks WHERE id=?", (i,))

def tasks_page():
    head("OWNER TASKS", "Things not to forget", "Rent, supplier visits, licence renewals, bank deposits.")
    with st.form("tk", clear_on_submit=True):
        a, b = st.columns([4, 2]); t = a.text_input("Task"); d = b.date_input("Due date", value=date.today())
        if st.form_submit_button("Add task", type="primary") and t.strip(): run("INSERT INTO tasks(title,due) VALUES(?,?)", (t.strip(), d.isoformat())); st.rerun()
    rows = run("SELECT * FROM tasks ORDER BY done, due")
    if not rows: st.info("No tasks yet."); return
    for r in rows:
        late = not r["done"] and r["due"] < date.today().isoformat()
        a, b = st.columns([8, 1], vertical_alignment="center")
        a.checkbox(("⚠ Overdue · " if late else "") + f"{r['title']}  ·  due {r['due']}", value=bool(r["done"]), key=f"tk{r['id']}", on_change=_toggle, args=(r["id"],))
        b.button("✕", key=f"td{r['id']}", on_click=_drop, args=(r["id"],))

PAGES.update({"Delivery planner": delivery_page, "Price manager": price_manager, "Stock count": stock_count, "Owner tasks": tasks_page})
NAV.insert(4, ("TOOLS", ["Delivery planner", "Price manager", "Stock count", "Owner tasks"]))

# ================= hackathon layer: command center, forecast, assistant, anomaly watch, loyalty, UPI QR =================
import html, io, random
try: import qrcode
except ImportError: qrcode = None
run("CREATE TABLE IF NOT EXISTS upi_payments(id INTEGER PRIMARY KEY, amount REAL, note TEXT, utr TEXT, customer_id INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP)")

st.markdown("""<style>
.stApp{background:radial-gradient(900px 420px at 8% -8%,rgba(197,244,61,.10),transparent),radial-gradient(900px 420px at 100% 0,rgba(197,244,61,.05),transparent),#080b08}
[data-testid="stVerticalBlockBorderWrapper"]{background:rgba(29,51,45,.72);backdrop-filter:blur(8px)}
.hero{background:linear-gradient(135deg,#1b2410 0%,#0b100a 55%,#11160d 100%);border:1px solid #34402a;box-shadow:0 18px 50px rgba(0,0,0,.35)}
.ring{--p:70;width:150px;height:150px;border-radius:50%;background:conic-gradient(#c5f43d calc(var(--p)*1%),#232c1d 0);display:grid;place-items:center;margin:6px auto}
.ring span{width:116px;height:116px;border-radius:50%;background:#0a0e09;display:grid;place-items:center;font:800 2.4rem 'JetBrains Mono',monospace;color:#fff}
.ring.a{background:conic-gradient(#f5c26b calc(var(--p)*1%),#232c1d 0)}.ring.r{background:conic-gradient(#ff9b8d calc(var(--p)*1%),#232c1d 0)}
.grade{text-align:center;font-weight:700;color:#c9d1c0;margin-top:4px}
.bubble{background:#0b100a;border:1px solid #232c1d;border-radius:14px;padding:12px 16px;margin:6px 0;color:#e8ece4}
</style>""", unsafe_allow_html=True)
# ---------- health score ----------
ADVICE = {"Stock availability": "Restock empty and low items. Use Forecast & PO.", "Expiry safety": "Discount items expiring soon, or write them off.",
          "Credit control": "Collect udhaar. Send reminders from Credit control.", "Profit margin": "Review thin margins in Insights and use Price manager.",
          "Digital payments": "Push UPI at the counter. Use Collect payment for QR."}
WEIGHTS = {"Stock availability": .25, "Expiry safety": .15, "Credit control": .25, "Profit margin": .20, "Digital payments": .15}

def health():
    n = max(scalar("SELECT COUNT(*) FROM products"), 1); low = scalar("SELECT COUNT(*) FROM products WHERE stock<=low_at")
    exp = sum(1 for p in run("SELECT expiry FROM products WHERE expiry IS NOT NULL AND expiry<>'' AND stock>0") if days_left(p["expiry"]) is not None and days_left(p["expiry"]) <= 30)
    df = lines(30); rev, prof = df.rev.sum(), df.profit.sum(); ud = scalar("SELECT SUM(amount) FROM ledger")
    w = "date(created,'localtime')>=date('now','localtime','-30 days')"; nb = scalar(f"SELECT COUNT(*) FROM bills WHERE {w}"); up = scalar(f"SELECT COUNT(*) FROM bills WHERE mode='UPI' AND {w}")
    comp = {"Stock availability": 100 - 100 * low / n, "Expiry safety": 100 - 100 * min(1, exp / n * 2),
            "Credit control": 100 - min(100, ud / max(rev, 1) * 100) if rev else 70, "Profit margin": min(100, prof / rev * 400) if rev else 60,
            "Digital payments": min(100, up / nb / 0.6 * 100) if nb else 50}
    comp = {k: max(0, v) for k, v in comp.items()}
    return sum(comp[k] * WEIGHTS[k] for k in comp), comp, df

# ---------- demo data ----------
DEMO_TABLES = ["bills", "ledger", "customers", "suppliers", "purchases", "orders", "expenses", "wastage", "upi_payments", "tasks", "day_close"]

def ensure_demo_cols():
    for t in DEMO_TABLES:
        try: run(f"ALTER TABLE {t} ADD COLUMN demo INTEGER DEFAULT 0")
        except sqlite3.OperationalError: pass

def seed_demo():
    ensure_demo_cols()
    if scalar("SELECT COUNT(*) FROM bills WHERE demo=1"): return False
    random.seed(7); today = date.today()
    def ts(back, h=None): return f"{(today - timedelta(days=back)).isoformat()} {random.randint(4, 15) if h is None else h:02d}:{random.randint(0, 59):02d}:00"
    prods = run("SELECT id,name,unit,price,cost,gst FROM products")
    new = [("Meena Kulkarni", "9876500011"), ("Rahul Joshi", "9876500012"), ("Fatima Sheikh", "9876500013"), ("Vikram Singh", "9876500014"), ("Anita Deshmukh", "9876500015"), ("Suresh Pawar", "9876500016")]
    new_ids = [run("INSERT INTO customers(name,phone,demo) VALUES(?,?,1)", n) for n in new]
    custs = run("SELECT id,name,phone FROM customers")
    for back in range(60, -1, -1):
        d = today - timedelta(days=back)
        for _ in range(random.randint(6, 14) + (6 if d.weekday() >= 5 else 0)):
            items = [{"id": p["id"], "name": p["name"], "unit": p["unit"], "qty": random.randint(1, 3), "price": p["price"], "cost": p["cost"], "gst": p["gst"] or 0, "demo": True} for p in random.sample(prods, random.randint(1, 4))]
            total = sum(i["price"] * i["qty"] for i in items); mode = random.choices(["Cash", "UPI", "Khata"], [.4, .5, .1])[0]; cid = random.choice(custs)["id"]
            t = f"{d.isoformat()} {random.randint(4, 15):02d}:{random.randint(0, 59):02d}:00"
            bid = run("INSERT INTO bills(customer_id,total,mode,items,created,demo) VALUES(?,?,?,?,?,1)", (cid if mode == "Khata" else None, total, mode, json.dumps(items), t))
            if mode == "Khata": run("INSERT INTO ledger(customer_id,amount,note,created,demo) VALUES(?,?,?,?,1)", (cid, total, f"Bill #{bid}", t))
    for k, cid in enumerate(new_ids):
        run("INSERT INTO ledger(customer_id,amount,note,created,demo) VALUES(?,?,?,?,1)", (cid, [450, 900, 1300, 2100, 1750, 600][k], "Monthly ration", ts(random.randint(8, 25))))
        if k % 2: run("INSERT INTO ledger(customer_id,amount,note,created,demo) VALUES(?,?,?,?,1)", (cid, -300, "Part payment", ts(random.randint(1, 6))))
    sids = [run("INSERT INTO suppliers(name,phone,deals_in,demo) VALUES(?,?,?,1)", x) for x in [("Gupta Oil Depot", "9876533333", "Oil, masala"), ("Fresh Dairy Co.", "9876544444", "Milk, curd, paneer")]]
    sup = [r["id"] for r in run("SELECT id FROM suppliers")]
    for _ in range(5):
        p = random.choice(prods); q = random.randint(10, 40); c = p["cost"] or 10; tot = q * c
        run("INSERT INTO purchases(supplier_id,product_id,qty,unit_cost,total,paid,created,demo) VALUES(?,?,?,?,?,?,?,1)", (random.choice(sup), p["id"], q, c, tot, round(tot * random.choice([.4, .7, 1])), ts(random.randint(2, 28))))
    slots = list(SLOT_EN.values())
    for k, stt in enumerate(["New", "New", "Packed", "Delivered", "Delivered", "Delivered", "Cancelled", "Packed"]):
        c = random.choice(new); its = [{"name": p["name"], "unit": p["unit"], "qty": random.randint(1, 3), "price": p["price"], "cost": p["cost"]} for p in random.sample(prods, random.randint(2, 4))]
        sub = sum(i["price"] * i["qty"] for i in its); tot = sub + (0 if sub >= SHOP["free_above"] else SHOP["fee"])
        run("INSERT INTO orders(name,phone,address,items,total,status,created,slot,demo) VALUES(?,?,?,?,?,?,?,?,1)", (c[0], c[1], f"Flat {k + 4}, Shivaji Nagar, {SHOP['area']}", json.dumps(its), tot, stt, ts(0 if k < 3 else random.randint(1, 9)), slots[k % 3]))
    for k, (t, cat, amt) in enumerate([("Shop rent", "Rent", 8000), ("Electricity bill", "Utilities", 1450), ("Helper salary", "Salary", 6000), ("Delivery fuel", "Transport", 900), ("Carry bags", "Packaging", 350), ("Tea for staff", "Other", 220)]):
        run("INSERT INTO expenses(title,category,amount,created,demo) VALUES(?,?,?,?,1)", (t, cat, amt, ts(k * 3)))
    for nm, q, r in [("Amul Milk", 4, "Expired"), ("Parle-G", 6, "Damaged"), ("Tata Tea Gold", 1, "Spoiled"), ("Lux Soap", 2, "Theft / loss")]:
        p = next((x for x in prods if x["name"] == nm), prods[0]); run("INSERT INTO wastage(product_id,name,qty,reason,loss,created,demo) VALUES(?,?,?,?,?,?,1)", (p["id"], p["name"], q, r, q * (p["cost"] or 0), ts(random.randint(1, 20))))
    for k, a in enumerate([250, 480, 1200, 90, 760, 330]):
        run("INSERT INTO upi_payments(amount,note,utr,customer_id,created,demo) VALUES(?,?,?,?,?,1)", (a, "Shop bill", f"4{random.randint(10000000, 99999999)}", random.choice(new_ids) if k % 2 else None, ts(k)))
    for t, dd in [("Pay Shree Wholesale invoice", -2), ("Renew FSSAI licence", 20), ("Deposit cash in bank", 0), ("Call Amul agent for milk rate", 3)]:
        run("INSERT INTO tasks(title,due,demo) VALUES(?,?,1)", (t, (today + timedelta(days=dd)).isoformat()))
    for k in (1, 2, 3):
        run("INSERT INTO day_close(day,opening,expected,counted,diff,note,created,demo) VALUES(?,?,?,?,?,?,?,1)", ((today - timedelta(days=k)).isoformat(), 5000, 9200 + k * 100, 9200 + k * 100 - (k == 2) * 80, -(k == 2) * 80, "", ts(k, 22)))
    log("Sample data", "Customers, suppliers, 61 days of bills, orders, expenses, wastage, UPI and tasks loaded"); return True

def clear_demo():
    ensure_demo_cols()
    for b in run("SELECT id FROM bills WHERE demo=1 OR items LIKE '%\"demo\": true%'"): run("DELETE FROM ledger WHERE note=?", (f"Bill #{b['id']}",))
    run("DELETE FROM bills WHERE items LIKE '%\"demo\": true%'")
    for t in DEMO_TABLES: run(f"DELETE FROM {t} WHERE demo=1")
    log("Sample data", "Sample records removed")

def command_center():
    head("COMMAND CENTER", "Your shop at a glance", "Live health score, money position and the next best actions.")
    score, comp, df = health(); cls = "" if score >= 70 else "a" if score >= 45 else "r"
    left, right = st.columns([1, 2])
    with left.container(border=True):
        st.markdown(f"<div class='ring {cls}' style='--p:{score:.0f}'><span>{score:.0f}</span></div><div class='grade'>Shop health · {'Excellent' if score >= 80 else 'Good' if score >= 65 else 'Needs care' if score >= 45 else 'At risk'}</div>", unsafe_allow_html=True)
    with right.container(border=True):
        for k, v in comp.items(): st.progress(int(v) / 100, text=f"{k} · {v:.0f}/100")
        weak = min(comp, key=comp.get); st.markdown(f"**Biggest lever:** {weak}. {ADVICE[weak]}")
    day = "date(created,'localtime')=date('now','localtime')"; mon = "strftime('%Y-%m',created,'localtime')=strftime('%Y-%m','now','localtime')"
    c = st.columns(4)
    stat(c[0], "Sales today", inr(scalar(f"SELECT SUM(total) FROM bills WHERE {day}") + scalar(f"SELECT SUM(total) FROM orders WHERE status='Delivered' AND {day}")), "Live")
    stat(c[1], "Revenue (30 days)", inr(df.rev.sum()), "Sales"); stat(c[2], "Profit (30 days)", inr(df.profit.sum()), "Estimated")
    stat(c[3], "Udhaar outstanding", inr(scalar("SELECT SUM(amount) FROM ledger")), "To collect", "r")
    l2, r2 = st.columns([3, 2])
    with l2.container(border=True):
        st.subheader("Sales trend, 30 days")
        if df.empty: st.caption("No sales yet.")
        else:
            d = df.assign(day=df["when"].str[:10]).groupby("day").rev.sum()
            st.line_chart(pd.DataFrame({"Sales": d, "7-day average": d.rolling(7, min_periods=1).mean()}), color=["#c5f43d", "#f5c26b"])
    with r2.container(border=True):
        st.subheader("Impact this month")
        nb = scalar(f"SELECT COUNT(*) FROM bills WHERE {mon}"); up = scalar(f"SELECT COUNT(*) FROM bills WHERE mode='UPI' AND {mon}")
        st.metric("Digital payment share", f"{up / nb * 100:.0f}%" if nb else "—")
        st.metric("Udhaar recovered", inr(-scalar(f"SELECT SUM(amount) FROM ledger WHERE amount<0 AND {mon}")))
        st.metric("Online orders served", scalar(f"SELECT COUNT(*) FROM orders WHERE status<>'Cancelled' AND {mon}"))
        st.metric("Wastage recorded", inr(scalar(f"SELECT SUM(loss) FROM wastage WHERE {mon}")))
    st.markdown("<div class='attn'><b>Do these next</b></div>", unsafe_allow_html=True); risk_rows(risks()[:3], "cc")
    with st.expander("Demo mode for presentations"):
        st.caption("Loads sample customers, suppliers, 60 days of bills, orders, expenses, wastage, UPI payments and tasks. Your own records and stock levels are never touched, and one click removes the samples.")
        a, b = st.columns(2)
        if a.button("Load sample data", type="primary"):
            if not seed_demo(): st.toast("Sample data is already loaded")
            st.rerun()
        if b.button("Remove sample data"): clear_demo(); st.rerun()

# ---------- forecast and purchase order ----------
def forecast_page():
    head("FORECAST & PURCHASE ORDER", "Buy what will sell, not what you guess", "7-day demand forecast from recent sales, trend and weekday pattern, with a 20% safety buffer.")
    df = lines(60)
    if df.empty or df["when"].str[:10].nunique() < 7: st.info("Needs at least a week of sales. Load sample data from Command center to try it."); return
    df["day"] = pd.to_datetime(df["when"].str[:10]); idx = pd.date_range(df.day.min(), pd.Timestamp(date.today()))
    daily = df.groupby(["day", "name"]).qty.sum().unstack(fill_value=0).reindex(idx, fill_value=0)
    tot = daily.sum(axis=1); wf = (tot.groupby(tot.index.weekday).mean() / max(tot.mean(), 0.01)).to_dict()
    fut = [date.today() + timedelta(days=k) for k in range(1, 8)]; stock = {p["name"]: p for p in run("SELECT name,stock,cost,unit FROM products")}
    rows, per_day = [], [0.0] * 7
    for name in daily.columns:
        col = daily[name]; base = col.tail(14).mean(); tr = min(1.4, max(0.7, col.tail(7).mean() / max(col.iloc[-14:-7].mean(), 0.05)))
        f = [base * tr * wf.get(d.weekday(), 1) for d in fut]; per_day = [a + b for a, b in zip(per_day, f)]
        p = stock.get(name)
        if p: need = sum(f); buy = max(0, math.ceil(need * 1.2 - p["stock"])); rows.append({"Item": name, "Unit": p["unit"], "In stock": p["stock"], "7-day demand": round(need, 1), "Suggested buy": buy, "Est. cost ₹": round(buy * (p["cost"] or 0))})
    t = pd.DataFrame(rows).sort_values("Suggested buy", ascending=False); buy = t[t["Suggested buy"] > 0]
    c = st.columns(3); stat(c[0], "Items to buy", f"{len(buy):02d}", "This week", "a"); stat(c[1], "Estimated spend", inr(buy["Est. cost ₹"].sum()), "At cost"); stat(c[2], "Forecast units (7 days)", f"{sum(per_day):.0f}", "All items")
    with st.container(border=True):
        st.subheader("Units sold: last 14 days and next 7")
        hist = tot.tail(14); fc = pd.Series(per_day, index=pd.to_datetime(fut))
        st.line_chart(pd.DataFrame({"Actual": hist, "Forecast": fc}), color=["#c5f43d", "#f5c26b"])
    st.dataframe(t, hide_index=True, use_container_width=True)
    sup = run("SELECT * FROM suppliers")
    if len(buy) and sup:
        text = "\n".join(f"• {r['Item']} ({r['Unit']}) × {r['Suggested buy']}" for r in buy.to_dict("records"))
        with st.container(border=True):
            st.subheader("Purchase order"); st.code(text, language=None)
            s = st.selectbox("Send to", [x["id"] for x in sup], format_func=lambda i: next(x["name"] for x in sup if x["id"] == i))
            ph = next(x["phone"] for x in sup if x["id"] == s)
            st.link_button("Send purchase order on WhatsApp", wa(ph, f"Namaste, this is {SHOP['name']}. Please supply:\n{text}\nPlease confirm rates and delivery date."), type="primary")
            st.download_button("Download purchase order", f"PURCHASE ORDER · {SHOP['name']} · {date.today()}\n\n{text}", "purchase_order.txt")

# ---------- anomaly watch ----------
def anomaly_page():
    head("ANOMALY WATCH", "Catch leakage before it hurts", "Automatic checks for unusual sales days, below-cost billing, repeated voids and off-hours activity.")
    flags, df = [], lines(30)
    if len(df):
        d = df.groupby(df["when"].str[:10]).rev.sum()
        if len(d) >= 7 and d.std(ddof=0) > 0:
            for k, z in ((d - d.mean()) / d.std(ddof=0)).items():
                if abs(z) >= 2: flags.append(("HIGH" if z < 0 else "MEDIUM", "Sales", k, f"₹{d[k]:g} vs average ₹{d.mean():.0f} ({'unusual drop' if z < 0 else 'unusual spike'})", "Insights", "Investigate"))
    below = [(b["id"], i["name"]) for b in run("SELECT id,items FROM bills WHERE date(created,'localtime')>=date('now','localtime','-30 days')") for i in json.loads(b["items"]) if i.get("cost", 0) > 0 and i["price"] < i["cost"]]
    if below: flags.append(("HIGH", "Billing", f"{len(below)} items sold below cost", f"e.g. bill #{below[0][0]}, {below[0][1]}", "Bill history", "Review"))
    v = scalar("SELECT COUNT(*) FROM audit WHERE action='Bill voided' AND date(created,'localtime')>=date('now','localtime','-7 days')")
    if v >= 3: flags.append(("MEDIUM", "Voids", f"{v} bills voided this week", "Frequent voids can hide cash leakage", "Audit trail", "Review"))
    oh = scalar("SELECT COUNT(*) FROM bills WHERE date(created,'localtime')>=date('now','localtime','-30 days') AND (CAST(strftime('%H',created,'localtime') AS INTEGER)<6 OR CAST(strftime('%H',created,'localtime') AS INTEGER)>=23)")
    if oh: flags.append(("MEDIUM", "Hours", f"{oh} bills outside 6am to 11pm", "Check who billed and why", "Bill history", "Review"))
    sh = scalar("SELECT SUM(loss) FROM wastage WHERE reason='Stock count' AND date(created,'localtime')>=date('now','localtime','-30 days')")
    if sh > 0: flags.append(("HIGH" if sh > 1000 else "MEDIUM", "Shrinkage", f"₹{sh:g} lost in stock counts", "Shelf count was lower than the system", "Stock count", "Recount"))
    flags.sort(key=lambda r: r[0] != "HIGH"); st.markdown(f"<div class='attn'><b>{len(flags)} anomalies found</b> in the last 30 days</div>", unsafe_allow_html=True); risk_rows(flags, "an")

# ---------- ask your shop ----------
def _rules(q):
    t = q.lower(); day = "date(created,'localtime')=date('now','localtime')"
    if any(w in t for w in ("owe", "udhaar", "khata", "credit")):
        b = balances(); names = {c["id"]: c["name"] for c in run("SELECT id,name FROM customers")}
        top = sorted(b.items(), key=lambda x: -x[1])[:5]; return f"Total udhaar is {inr(sum(b.values()))}. Top: " + ", ".join(f"{names.get(i, '?')} {inr(v)}" for i, v in top if v > 0)
    if "profit" in t:
        it = month_items(date.today().strftime("%Y-%m")); p = sum((i["price"] - i.get("cost", 0)) * i["qty"] for i in it); return f"Estimated gross profit this month is {inr(p)} on sales of {inr(sum(i['price'] * i['qty'] for i in it))}."
    if "today" in t and any(w in t for w in ("sale", "sold", "revenue", "earn")):
        s = scalar(f"SELECT SUM(total) FROM bills WHERE {day}") + scalar(f"SELECT SUM(total) FROM orders WHERE status='Delivered' AND {day}"); return f"Sales today: {inr(s)}."
    if any(w in t for w in ("top", "best", "popular")):
        d = lines(30)
        return "No sales yet." if d.empty else "Best sellers (30 days): " + ", ".join(f"{n} ({int(q)})" for n, q in d.groupby("name").qty.sum().sort_values(ascending=False).head(5).items())
    if any(w in t for w in ("reorder", "low", "stock", "buy")):
        low = run("SELECT name,stock FROM products WHERE stock<=low_at ORDER BY stock LIMIT 8"); return "Low or empty: " + (", ".join(f"{p['name']} ({p['stock']})" for p in low) or "nothing, stock looks fine") + ". Open Forecast & PO for quantities."
    if "expir" in t:
        e = [f"{p['name']} ({days_left(p['expiry'])}d)" for p in run("SELECT name,expiry FROM products WHERE expiry IS NOT NULL AND expiry<>'' AND stock>0") if days_left(p["expiry"]) is not None and days_left(p["expiry"]) <= 30]; return "Expiring within 30 days: " + (", ".join(e) or "none")
    if "supplier" in t or "payable" in t: return f"You owe suppliers {inr(scalar('SELECT SUM(total-paid) FROM purchases'))}."
    if "health" in t or "score" in t: s, comp, _ = health(); return f"Shop health is {s:.0f}/100. Weakest area: {min(comp, key=comp.get)}."
    return "I can answer: sales today, profit this month, who owes money, best sellers, low stock, expiring items, supplier dues, shop health. Add a Gemini API key in AI settings to ask anything."

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")

def gemini_key(): return st.session_state.get("gemini_key") or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or SHOP.get("gemini_key", "")

def snapshot():
    s, comp, _ = health(); df = lines(30); b = balances(); names = {c["id"]: c["name"] for c in run("SELECT id,name FROM customers")}
    low = [p["name"] for p in run("SELECT name FROM products WHERE stock<=low_at LIMIT 10")]
    top = ", ".join(f"{n} {int(q)}" for n, q in df.groupby("name").qty.sum().sort_values(ascending=False).head(5).items()) if len(df) else "none"
    debtors = ", ".join(f"{names.get(i, '?')} {inr(v)}" for i, v in sorted(b.items(), key=lambda x: -x[1])[:3] if v > 0) or "none"
    return (f"Shop: {SHOP['name']}, {SHOP['area']}. Health {s:.0f}/100 {({k: round(v) for k, v in comp.items()})}. Revenue 30d {inr(df.rev.sum())}, profit 30d {inr(df.profit.sum())}. "
            f"Udhaar total {inr(sum(b.values()))}, top debtors: {debtors}. Low stock: {', '.join(low) or 'none'}. Best sellers 30d: {top}. Supplier dues {inr(scalar('SELECT SUM(total-paid) FROM purchases'))}.")

@st.cache_resource
def _gclient(key):
    from google import genai
    return genai.Client(api_key=key)      # kept alive; a throw-away client gets closed before the request is sent

def _err(e): return f"{e.__class__.__name__}: {str(e)[:180]}"

def ask_gemini(q, key):
    from google import genai
    from google.genai import types
    resp = _gclient(key).models.generate_content(
        model=GEMINI_MODEL, contents=snapshot() + "\nQuestion: " + q,
        config=types.GenerateContentConfig(system_instruction="You advise an Indian kirana store owner. Use only the shop data provided. Be brief and practical. Use rupees.",
                                           max_output_tokens=500, temperature=0.4))
    return resp.text or "Gemini returned an empty answer. Please rephrase the question."

def answer(q):
    key, note = gemini_key(), ""
    if key and st.session_state.get("ai_mode", True):
        try: return ask_gemini(q, key)
        except Exception as e: note = f"\n(Gemini unavailable: {_err(e)}. Showing built-in answer.)"
    return _rules(q) + note

def ask_page():
    head("ASK YOUR SHOP", "Ask in plain English", "Try: who owes me money, best sellers, what should I reorder, profit this month, shop health.")
    with st.expander("AI settings", expanded=not gemini_key()):
        k = st.text_input("Gemini API key (kept for this session only)", type="password", placeholder="Paste key from aistudio.google.com")
        if k: st.session_state.gemini_key = k.strip()
        if k and st.button("Remember this key on this device"): put_setting("gemini_key", k.strip()); st.success("Saved. You will not need to paste it again.")
        st.toggle("Answer with Gemini", value=True, key="ai_mode", disabled=not gemini_key())
        st.caption(f"Model: {GEMINI_MODEL} (Gemini Flash Lite, latest). You can also set GEMINI_API_KEY as an environment variable. Without a key the built-in assistant answers.")
    st.markdown(f"<span class='tag {'' if gemini_key() and st.session_state.get('ai_mode', True) else 'a'}'>{'Gemini Flash Lite active' if gemini_key() and st.session_state.get('ai_mode', True) else 'Built-in assistant'}</span>", unsafe_allow_html=True)
    hist = st.session_state.setdefault("chat", [])
    for role, msg in hist: st.markdown(f"<div class='bubble'><b>{'You' if role == 'u' else 'Shop assistant'}</b><br>{html.escape(msg).replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    cols = st.columns(4)
    for col, ex in zip(cols, ["Who owes me money?", "Best sellers", "What should I reorder?", "Profit this month"]):
        if col.button(ex, use_container_width=True): hist += [("u", ex), ("a", answer(ex))]; st.rerun()
    q = st.chat_input("Ask about your shop…")
    if q: hist += [("u", q), ("a", answer(q))]; st.rerun()
    if gemini_key():
        v = st.audio_input("🎙 Ask by voice in Hindi, Marathi or English")
        if v and st.button("Answer my voice question", type="primary"):
            try:
                from google.genai import types
                txt = gen([types.Part.from_bytes(data=v.getvalue(), mime_type="audio/wav"), snapshot() + "\nThe shop owner asked the question above by voice. Answer it briefly in the same language they spoke."], "You advise an Indian kirana store owner. Use only the shop data provided.")
                hist += [("u", "🎙 (voice question)"), ("a", txt)]; st.rerun()
            except Exception as e: st.error(f"Could not process the audio ({_err(e)}).")

# ---------- loyalty ----------
def loyalty_page():
    head("LOYALTY", "Reward your regulars", "1 point per ₹100 spent at the counter or online. Bronze, Silver from ₹2,000, Gold from ₹5,000.")
    rows = []
    for c in run("SELECT * FROM customers"):
        ph = "".join(ch for ch in c["phone"] if ch.isdigit())[-10:]
        sp = scalar("SELECT SUM(total) FROM bills WHERE customer_id=?", (c["id"],)) + scalar("SELECT SUM(total) FROM orders WHERE phone LIKE ? AND status<>'Cancelled'", ("%" + ph,))
        rows.append({"Customer": c["name"], "Phone": c["phone"], "Spent ₹": sp, "Points": int(sp // 100), "Tier": "Gold" if sp >= 5000 else "Silver" if sp >= 2000 else "Bronze"})
    if not rows: st.info("Add customers in Khata / Udhaar first."); return
    df = pd.DataFrame(rows).sort_values("Spent ₹", ascending=False); st.dataframe(df, hide_index=True, use_container_width=True)
    for r in df[df.Tier != "Bronze"].to_dict("records"):
        st.link_button(f"Reward {r['Customer']} ({r['Tier']}, {r['Points']} pts)", wa(r["Phone"], f"Namaste {r['Customer']}, you are a {r['Tier']} member at {SHOP['name']} with {r['Points']} points! Enjoy a special discount on your next visit."))

# ---------- UPI QR and staff access ----------
def collect_page():
    head("COLLECT PAYMENT", "Show a UPI QR at the counter", "Enter the amount, the customer scans and pays.")
    if not SHOP["upi"]:
        with st.container(border=True):
            st.subheader("Set up your UPI ID")
            nu = st.text_input("Your UPI ID", placeholder="shopname@oksbi", key="upi_setup")
            if st.button("Save UPI ID", type="primary", key="upi_setup_save") and nu.strip() and _upi_ok(nu):
                put_setting("upi", nu.strip()); SHOP["upi"] = nu.strip(); log("UPI ID saved", nu.strip()); st.rerun()
        return
    a, b = st.columns(2); amt = a.number_input("Amount ₹", 1.0, step=10.0, value=100.0); note = b.text_input("Note", "Shop bill")
    link = f"upi://pay?pa={SHOP['upi']}&pn={urllib.parse.quote(SHOP['name'])}&am={amt:g}&cu=INR&tn={urllib.parse.quote(note)}"
    with st.container(border=True):
        if qrcode:
            buf = io.BytesIO(); qrcode.make(link).save(buf, format="PNG"); st.image(buf.getvalue(), width=280)
        else: st.info("Install the QR library to see the code: pip install qrcode[pil]"); st.code(link)
        st.markdown(f"### Pay {inr(amt)} to {SHOP['name']}")
    custs = {c["id"]: c["name"] for c in run("SELECT id,name FROM customers ORDER BY name")}
    with st.form("upi_rec", clear_on_submit=True):
        st.subheader("After the customer pays")
        a2, b2 = st.columns(2); utr = a2.text_input("UPI reference / UTR (optional)")
        cid = b2.selectbox("Customer (optional)", [None] + list(custs), format_func=lambda i: "Walk-in" if i is None else custs[i])
        cut = st.checkbox("Reduce this customer's udhaar by this amount")
        if st.form_submit_button("Mark payment received", type="primary"):
            run("INSERT INTO upi_payments(amount,note,utr,customer_id) VALUES(?,?,?,?)", (amt, note, utr.strip(), cid))
            if cut and cid: run("INSERT INTO ledger(customer_id,amount,note) VALUES(?,?,?)", (cid, -amt, ("UPI payment " + utr.strip()).strip()))
            log("UPI received", f"₹{amt:g} {note}"); st.toast("Payment recorded in UPI history"); st.rerun()

def upi_page():
    head("UPI HISTORY", "Every UPI rupee, accounted for", "Counter bills paid by UPI and payments collected with the QR code, in one list.")
    rows = [{"Time": b["t"], "Source": f"Counter bill #{b['id']}", "Customer": b["c"] or "Walk-in", "Reference": "", "Amount ₹": b["total"]}
            for b in run("SELECT id, datetime(created,'localtime') t, total, (SELECT name FROM customers WHERE id=customer_id) c FROM bills WHERE mode='UPI'")]
    rows += [{"Time": r["t"], "Source": "QR payment", "Customer": r["c"] or "Walk-in", "Reference": r["utr"] or "", "Amount ₹": r["amount"]}
             for r in run("SELECT datetime(created,'localtime') t, amount, utr, (SELECT name FROM customers WHERE id=customer_id) c FROM upi_payments")]
    if not rows: st.info("No UPI payments yet. Save a bill with UPI, or use Collect payment and click Mark payment received."); return
    df = pd.DataFrame(rows).sort_values("Time", ascending=False); df["Day"] = df.Time.str[:10]
    today = date.today().isoformat(); m = df[df.Day.str[:7] == today[:7]]
    mb = scalar("SELECT COUNT(*) FROM bills WHERE strftime('%Y-%m',created,'localtime')=strftime('%Y-%m','now','localtime')")
    mu = scalar("SELECT COUNT(*) FROM bills WHERE mode='UPI' AND strftime('%Y-%m',created,'localtime')=strftime('%Y-%m','now','localtime')")
    c = st.columns(4)
    stat(c[0], "UPI today", inr(df[df.Day == today]["Amount ₹"].sum()), "Received"); stat(c[1], "UPI this month", inr(m["Amount ₹"].sum()), "Received")
    stat(c[2], "Payments this month", f"{len(m):02d}", "Count"); stat(c[3], "UPI share of bills", f"{mu / mb * 100:.0f}%" if mb else "—", "This month")
    with st.container(border=True):
        st.subheader("Daily UPI, last 30 days")
        st.bar_chart(df[df.Day >= (date.today() - timedelta(days=30)).isoformat()].groupby("Day")["Amount ₹"].sum(), color="#c5f43d")
    q = st.text_input("Search by customer, bill or reference", placeholder="e.g. Ramesh or 4821").strip().lower()
    v = df if not q else df[df.apply(lambda r: q in f"{r['Customer']} {r['Source']} {r['Reference']}".lower(), axis=1)]
    st.dataframe(v.drop(columns="Day"), hide_index=True, use_container_width=True)
    st.download_button("Download UPI history (CSV)", v.drop(columns="Day").to_csv(index=False).encode(), "upi_history.csv", "text/csv")

PAGES.update({"Command center": command_center, "Forecast & PO": forecast_page, "Anomaly watch": anomaly_page, "Ask your shop": ask_page,
              "Loyalty": loyalty_page, "Collect payment": collect_page, "UPI history": upi_page})
NAV.insert(0, ("COMMAND CENTER", ["Command center", "Ask your shop", "Forecast & PO", "Anomaly watch"]))
for _s, _its in NAV:
    if _s == "TOOLS": _its += ["Collect payment", "UPI history", "Loyalty"]

# ================= Track 03 layer: Gemini vision scan, AI studio, voice, AI basket, pitch & demo =================
import difflib

def need_key():
    if gemini_key(): return True
    st.warning("Add your Gemini API key first: Ask your shop → AI settings."); return False

def gen(contents, system="", json_mode=False):
    from google import genai
    from google.genai import types
    cfg = dict(temperature=0.2, max_output_tokens=2500)
    if system: cfg["system_instruction"] = system
    if json_mode: cfg["response_mime_type"] = "application/json"
    r = _gclient(gemini_key()).models.generate_content(model=GEMINI_MODEL, contents=contents, config=types.GenerateContentConfig(**cfg))
    return r.text or ""

def gen_json(contents, system=""):
    t = gen(contents, system, True).strip().removeprefix("```json").removesuffix("```").strip()
    return json.loads(t)

def img_part(up):
    from google.genai import types
    return types.Part.from_bytes(data=up.getvalue(), mime_type=up.type or "image/jpeg")

def _num(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

# ---------- AI scan: supplier bill -> stock, notebook -> khata ----------
def scan_page():
    head("AI SCAN", "Turn paper into records", "Photograph a supplier bill or a handwritten khata page. Gemini reads it, you confirm, the app updates.")
    if not need_key(): return
    t1, t2 = st.tabs(["Supplier bill → stock", "Khata notebook → ledger"])
    with t1:
        up = st.file_uploader("Photo of a supplier bill", type=["jpg", "jpeg", "png", "webp"], key="bill_up")
        if up and st.button("Read bill with Gemini", type="primary"):
            try:
                rows = gen_json([img_part(up), "Read this supplier invoice. Return a JSON list of objects with keys item (string), qty (number), unit_cost (number, rupees per unit). Include only product lines."], "You extract data from Indian shop bills accurately.")
                st.session_state.scan_bill = [{"item": str(r.get("item", "")), "qty": int(round(_num(r.get("qty"), 1))) or 1, "unit_cost": _num(r.get("unit_cost"))} for r in rows]
            except Exception as e: st.error(f"Could not read the bill ({_err(e)}). Try a clearer photo.")
        rows = st.session_state.get("scan_bill")
        if rows:
            prods = {p["name"]: p["id"] for p in run("SELECT id,name FROM products")}; opts = list(prods) + ["(new product)"]
            for r in rows: m = difflib.get_close_matches(r["item"], list(prods), n=1, cutoff=0.5); r["match"] = m[0] if m else "(new product)"
            ed = st.data_editor(pd.DataFrame(rows)[["item", "match", "qty", "unit_cost"]], hide_index=True, use_container_width=True, key="bill_ed",
                                column_config={"match": st.column_config.SelectboxColumn("Stock item", options=opts), "qty": st.column_config.NumberColumn("Qty", min_value=1, step=1), "unit_cost": st.column_config.NumberColumn("Cost ₹", min_value=0)})
            sup = run("SELECT * FROM suppliers"); a, b = st.columns(2)
            sid = a.selectbox("Supplier", [s["id"] for s in sup], format_func=lambda i: next(s["name"] for s in sup if s["id"] == i)) if sup else None
            paid = b.number_input("Paid now ₹", 0.0, step=100.0)
            if not sup: st.info("Add a supplier first in Suppliers.")
            if sid and st.button("Save to stock", type="primary"):
                recs = ed.to_dict("records"); grand = sum(r["qty"] * r["unit_cost"] for r in recs) or 1
                for r in recs:
                    pid = prods.get(r["match"])
                    if pid is None: pid = run("INSERT INTO products(name,category,price,cost,unit,stock,low_at) VALUES(?,?,?,?,?,?,?)", (r["item"].strip() or "New item", "New items", round(r["unit_cost"] * 1.15, 1), r["unit_cost"], "pack", 0, 5))
                    tot = r["qty"] * r["unit_cost"]
                    run("INSERT INTO purchases(supplier_id,product_id,qty,unit_cost,total,paid) VALUES(?,?,?,?,?,?)", (sid, pid, int(r["qty"]), float(r["unit_cost"]), tot, paid * tot / grand))
                    run("UPDATE products SET stock=stock+?, cost=? WHERE id=?", (int(r["qty"]), float(r["unit_cost"]) or 0, pid))
                sync_stock(); log("AI scan", f"Supplier bill: {len(recs)} lines added to stock"); st.session_state.pop("scan_bill"); st.success("Stock and purchases updated."); st.rerun()
    with t2:
        up2 = st.file_uploader("Photo of a khata / udhaar notebook page", type=["jpg", "jpeg", "png", "webp"], key="khata_up")
        if up2 and st.button("Read notebook with Gemini", type="primary"):
            try:
                rows = gen_json([img_part(up2), "Read this handwritten udhaar notebook page. Return a JSON list of objects with keys name (customer), amount (number, rupees), type ('credit' if goods were given on credit, 'payment' if money was received), note (short text)."], "You read handwritten Indian shop ledgers. Names may be in Hindi, Marathi or English.")
                st.session_state.scan_khata = [{"name": str(r.get("name", "")), "amount": _num(r.get("amount")), "type": "payment" if str(r.get("type", "")).lower().startswith("pay") else "credit", "note": str(r.get("note", ""))} for r in rows]
            except Exception as e: st.error(f"Could not read the page ({_err(e)}). Try a clearer photo.")
        rows = st.session_state.get("scan_khata")
        if rows:
            custs = {c["name"]: c["id"] for c in run("SELECT id,name FROM customers")}
            for r in rows: m = difflib.get_close_matches(r["name"], list(custs), n=1, cutoff=0.5); r["customer"] = m[0] if m else "(new customer)"
            ed = st.data_editor(pd.DataFrame(rows)[["name", "customer", "amount", "type", "note"]], hide_index=True, use_container_width=True, key="khata_ed",
                                column_config={"customer": st.column_config.SelectboxColumn("Customer", options=list(custs) + ["(new customer)"]), "type": st.column_config.SelectboxColumn("Type", options=["credit", "payment"])})
            if st.button("Save to khata", type="primary"):
                for r in ed.to_dict("records"):
                    if r["amount"] <= 0: continue
                    key = r["name"] if r["customer"] == "(new customer)" else r["customer"]
                    cid = custs.get(key) or run("INSERT INTO customers(name,phone) VALUES(?,?)", (r["name"].strip() or "Unknown", ""))
                    custs[key] = cid
                    run("INSERT INTO ledger(customer_id,amount,note) VALUES(?,?,?)", (cid, r["amount"] if r["type"] == "credit" else -r["amount"], (r["note"] or "From notebook scan")))
                log("AI scan", "Khata notebook entries saved"); st.session_state.pop("scan_khata"); st.success("Khata updated."); st.rerun()

# ---------- AI marketing studio ----------
def studio_page():
    head("AI MARKETING STUDIO", "Offers customers actually read", "Gemini writes the message in your customers' language from your real stock and expiry data.")
    if not need_key(): return
    exp = [p["name"] for p in run("SELECT name,expiry FROM products WHERE expiry IS NOT NULL AND expiry<>'' AND stock>0") if days_left(p["expiry"]) is not None and 0 <= days_left(p["expiry"]) <= 14]
    sold = set(lines(30).name); slow = [p["name"] for p in run("SELECT name FROM products WHERE stock>0") if p["name"] not in sold][:6]
    a, b = st.columns(2); goal = a.selectbox("Goal", ["Clear expiring stock", "Move slow items", "Festival offer", "Win back inactive customers"])
    lang = b.selectbox("Language", ["English", "Hindi", "Marathi", "Hinglish"]); offer = st.text_input("Offer details", "10% off this week")
    feature = {"Clear expiring stock": exp, "Move slow items": slow}.get(goal, []) or [p["name"] for p in run("SELECT name FROM products ORDER BY price LIMIT 4")]
    st.caption("Items featured: " + ", ".join(feature))
    if st.button("Write message", type="primary"):
        try: st.session_state.studio = gen(f"Write a short, warm WhatsApp message (max 60 words) for {SHOP['name']} in {SHOP['area']}. Goal: {goal}. Language: {lang}. Offer: {offer}. Feature these items: {', '.join(feature)}. Mention hours {SHOP['hours']}. No hashtags.", "You write marketing messages for neighbourhood kirana stores in India.")
        except Exception as e: st.error(f"Gemini unavailable ({_err(e)}).")
    msg = st.text_area("Message (edit before sending)", st.session_state.get("studio", ""), height=140)
    if msg.strip():
        st.subheader("Send to customers")
        for c in run("SELECT * FROM customers WHERE phone<>'' LIMIT 12"): st.link_button(f"WhatsApp {c['name']}", wa(c["phone"], msg))

# ---------- pitch and demo ----------
def pitch_page():
    head("PITCH & DEMO", "Track 03 · Local Business & Commerce", "Software for the shops, kirana stores and small businesses around you.")
    st.markdown("""<div class='cols'>
    <div class='col'><div class='num'>01</div><h3>The problem</h3><p>Kirana owners run on paper notebooks, memory and guesswork. Stock-outs, expiry and unpaid udhaar quietly eat the margin.</p></div>
    <div class='col'><div class='num'>02</div><h3>Everything in one place</h3><p>A complete back office for the shop owner: billing, khata, suppliers, GST, delivery and audit.</p></div>
    <div class='col'><div class='num'>03</div><h3>Gemini inside</h3><p>Reads bills and notebooks from photos, answers voice questions, builds baskets and writes offers.</p></div>
    <div class='col'><div class='num'>04</div><h3>Built to last</h3><p>Runs on one laptop with SQLite. Core features work offline. Anomaly watch and a full audit trail.</p></div></div>""", unsafe_allow_html=True)
    c = st.columns(4)
    stat(c[0], "Bills recorded", f"{scalar('SELECT COUNT(*) FROM bills'):02d}", "Live"); stat(c[1], "Products tracked", f"{scalar('SELECT COUNT(*) FROM products'):02d}", "Catalogue")
    stat(c[2], "Udhaar tracked", inr(scalar("SELECT SUM(amount) FROM ledger")), "Khata", "a"); stat(c[3], "Audit entries", f"{scalar('SELECT COUNT(*) FROM audit'):02d}", "Traceable")
    l, r = st.columns(2)
    with l.container(border=True):
        st.subheader("3-minute demo script")
        for n, (txt, page) in enumerate([("Online orders: add a phone or WhatsApp order", "Online orders"), ("Delivery planner: plan the run and pick list", "Delivery planner"),
                                         ("AI scan: upload a supplier bill photo, stock updates", "AI scan"), ("Ask by voice in Hindi or Marathi", "Ask your shop"),
                                         ("Command center: health score, then Forecast & PO", "Command center"), ("Anomaly watch: unusual sales and leakage", "Anomaly watch")], 1):
            a, b = st.columns([5, 1.4], vertical_alignment="center"); a.markdown(f"**{n}.** {txt}"); b.button("Open", key=f"demo{n}", on_click=goto, args=(page,))
    with r.container(border=True):
        st.subheader("Judging criteria")
        st.dataframe(pd.DataFrame([("Innovation", "Photo-to-records for bills and notebooks, voice in local languages"), ("Impact", "Fewer stock-outs, less expiry loss, faster udhaar recovery"),
                                   ("Technical depth", "Gemini vision, audio and JSON output; forecasting; anomaly checks"), ("User experience", "Voice in Hindi and Marathi, one-tap WhatsApp, simple screens"),
                                   ("Feasibility", "SQLite, one command to run, no special hardware")], columns=["Criterion", "How we score"]), hide_index=True, use_container_width=True)

PAGES.update({"AI scan": scan_page, "AI studio": studio_page, "Pitch & demo": pitch_page})
NAV[0] = ("AI COMMAND CENTER", ["Command center", "Pitch & demo", "AI scan", "AI studio", "Ask your shop", "Forecast & PO", "Anomaly watch"])

# ================= TraceMind-style theme (loaded last so it wins) =================
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&display=swap');
.stApp{background-color:#080b08;background-image:radial-gradient(900px 380px at 82% -6%,rgba(197,244,61,.10),transparent),linear-gradient(rgba(197,244,61,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(197,244,61,.035) 1px,transparent 1px);background-size:auto,48px 48px,48px 48px}
.block-container{max-width:1280px}
h1.big{font-size:3.7rem!important;font-weight:600!important;letter-spacing:-.045em!important;line-height:1!important;margin:.6rem 0 .5rem!important;padding:0!important;color:#f1f4ec}
h1.big em{font-family:'Instrument Serif',Georgia,serif;font-style:italic;font-weight:400;letter-spacing:-.02em}
.eyebrow{font:500 .72rem 'JetBrains Mono',monospace!important;letter-spacing:.16em;text-transform:uppercase;color:#7d8f5e!important;margin:0 0 .2rem!important}
.top{border-bottom:1px solid #1f271b;padding-bottom:12px;margin-bottom:26px}
.brand{display:flex;align-items:center;gap:10px;color:#eef1e9}.brand .mark{border-radius:6px;width:24px;height:24px;font-size:.78rem}
.dim{color:#6b755f;font-size:.72rem;letter-spacing:.04em;margin-left:6px}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:6px!important;background:rgba(13,18,11,.88)!important;border:1px solid #232c1d!important;box-shadow:none!important}
[data-testid="stVerticalBlockBorderWrapper"]:hover{border-color:#3a4a2a!important;transform:none;box-shadow:none!important}
.stButton button,.stDownloadButton button,.stLinkButton a{border-radius:4px!important;font-weight:600}
.stButton button[data-testid="stBaseButton-secondary"],.stDownloadButton button,.stLinkButton a{background:transparent!important;border:1px solid #34402a!important;color:#e8ece4!important}
.stButton button[data-testid="stBaseButton-secondary"]:hover,.stDownloadButton button:hover,.stLinkButton a:hover{border-color:#c5f43d!important;color:#c5f43d!important}
.tag,.pill{border-radius:3px!important;font-family:'JetBrains Mono',monospace;letter-spacing:.08em}
.pill{background:transparent!important;font-size:.66rem!important;text-transform:uppercase;border-color:#2c3622!important}
.sec,.sec2{font-size:.62rem;letter-spacing:.14em;color:#6b755f}
h2,h3{letter-spacing:-.025em}
h2{font-family:'JetBrains Mono',monospace!important;font-weight:500!important}
[data-testid="stSidebar"]{background:#070a07!important;border-right:1px solid #1a2116!important}
[data-testid="stSidebar"] .stButton button{font-family:'JetBrains Mono',monospace;font-size:.78rem;border-radius:3px!important}
[data-testid="stSidebar"] .stButton button[data-testid="stBaseButton-primary"]{background:#10160c!important;border:1px solid #2c3622!important;color:#c5f43d!important;box-shadow:inset 3px 0 0 #c5f43d!important}
.stTabs [data-baseweb="tab"]{font-family:'JetBrains Mono',monospace;font-size:.74rem;text-transform:uppercase;letter-spacing:.07em;border-radius:0}
.stTabs [aria-selected="true"]{color:#c5f43d!important}.stTabs [data-baseweb="tab-highlight"]{background:#c5f43d!important}
.stTabs [data-baseweb="tab-list"]{border-bottom:1px solid #232c1d}
.hero,.attn{border-radius:6px}
.ring{background:conic-gradient(#c5f43d calc(var(--p)*1%),#232c1d 0)}
.stProgress div[role="progressbar"]>div{background:#c5f43d!important}
input,textarea,[data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"]>div{border-radius:4px!important}
[data-testid="stExpander"] details{border-radius:6px;background:#0d120b;border-color:#232c1d}
[data-testid="stDataFrame"]{border-radius:6px}
[data-testid="stMetricValue"]{font-family:'JetBrains Mono',monospace}
</style>""", unsafe_allow_html=True)

def main():
    init_db(); load_settings()
    st.session_state.admin = True      # owner-only app: no login screen
    st.session_state.setdefault("page", "Command center")
    if st.session_state.page not in PAGES: st.session_state.page = "Command center"
    with st.sidebar:
        st.markdown(f"<div class='logo'><span class='mark'>K</span>{SHOP['name'].split('&')[0].strip()}</div>", unsafe_allow_html=True)
        for section, items in NAV:
            st.markdown(f"<div class='sec'>{section}</div>", unsafe_allow_html=True)
            for it in items: st.button(it, key="nav-" + it, on_click=goto, args=(it,), type="primary" if st.session_state.page == it else "secondary", use_container_width=True)
        st.divider(); st.caption("Track 03 · Local Business & Commerce")
        st.info("Hisaab first. Every bill, stock and udhaar in one place.", icon="📒")
    PAGES[st.session_state.page]()


# ================= UPI helpers: validate UPI ID, show QR while billing =================
def _upi_ok(upi):
    u = (upi or "").strip()
    if u and (" " in u or u.count("@") != 1 or u.startswith("@") or u.endswith("@")):
        st.error("UPI ID looks wrong. Use the format name@bank, for example shopname@oksbi."); return False
    return True

def upi_link(amount, note):
    return f"upi://pay?pa={SHOP['upi']}&pn={urllib.parse.quote(SHOP['name'])}&am={amount:g}&cu=INR&tn={urllib.parse.quote(note)}"

def show_upi_qr(amount, note):
    if not SHOP.get("upi"):
        st.warning("Add your UPI ID to collect UPI payments.")
        v = st.text_input("Your UPI ID", key="bill_upi", placeholder="shopname@oksbi")
        if st.button("Save UPI ID", key="bill_upi_save") and v.strip() and _upi_ok(v):
            put_setting("upi", v.strip()); SHOP["upi"] = v.strip(); log("UPI ID saved", v.strip()); st.rerun()
        return
    link = upi_link(amount, note)
    with st.container(border=True):
        if qrcode:
            buf = io.BytesIO(); qrcode.make(link).save(buf, format="PNG"); st.image(buf.getvalue(), width=190)
        else: st.code(link)
        st.caption(f"Customer scans to pay {inr(amount)} to {SHOP['upi']}. Saving the bill records it in UPI history.")
        st.link_button("Open in UPI app", link, use_container_width=True)

# ================= AUTO INVOICES: numbered GST invoices (print / save as PDF) =================
import base64, zipfile
import streamlit.components.v1 as components

_ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

def _words(n):
    if n < 20: return _ONES[n]
    if n < 100: return _TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else "")
    if n < 1000: return _ONES[n // 100] + " Hundred" + (" " + _words(n % 100) if n % 100 else "")
    for div, name in ((10 ** 7, "Crore"), (10 ** 5, "Lakh"), (1000, "Thousand")):
        if n >= div: return _words(n // div) + " " + name + (" " + _words(n % div) if n % div else "")

def rupees_words(x):
    r, p = int(x), int(round((x - int(x)) * 100))
    s = "Rupees " + (_words(r) if r else "Zero") + (f" and {_words(p)} Paise" if p else "")
    return s + " only"

INV_CSS = """body{font-family:Arial,Helvetica,sans-serif;color:#111;margin:0;padding:18px;background:#fff}
.inv{max-width:760px;margin:auto;border:1px solid #222;padding:22px}
.row{display:flex;justify-content:space-between;gap:16px}h1{margin:0;font-size:22px}.sub{font-size:12px;color:#444;line-height:1.5}
.badge{font-size:20px;font-weight:700;letter-spacing:.08em;text-align:right}
table{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}th,td{border:1px solid #999;padding:6px 8px}
th{background:#eee;text-align:left}td.n,th.n{text-align:right}.tot td{font-weight:700;background:#f6f6f6}
.words{margin-top:10px;font-size:13px}.foot{margin-top:18px;font-size:11px;color:#555}
button{margin:0 0 12px;padding:8px 16px;font-size:14px;cursor:pointer}@media print{button{display:none}.inv{border:0}}"""

def invoice_html(inv_no, when, cust, phone, items, total, mode, fee=0.0):
    esc = html.escape; rows, tx_sum, cg_sum = [], 0.0, 0.0
    for k, i in enumerate(items, 1):
        amt, rate = i["price"] * i["qty"], float(i.get("gst") or 0)
        tx = amt * 100 / (100 + rate); tax = amt - tx; tx_sum += tx; cg_sum += tax / 2
        rows.append(f"<tr><td>{k}</td><td>{esc(str(i['name']))} <small>({esc(str(i.get('unit', '')))})</small></td><td class='n'>{i['qty']}</td><td class='n'>{i['price']:.2f}</td>"
                    f"<td class='n'>{tx:.2f}</td><td class='n'>{rate:g}%</td><td class='n'>{tax:.2f}</td><td class='n'>{amt:.2f}</td></tr>")
    if fee > 0: rows.append(f"<tr><td>{len(items) + 1}</td><td>Delivery charges</td><td class='n'>1</td><td class='n'>{fee:.2f}</td><td class='n'>{fee:.2f}</td><td class='n'>0%</td><td class='n'>0.00</td><td class='n'>{fee:.2f}</td></tr>"); tx_sum += fee
    qr = ""
    if SHOP.get("upi") and mode == "Khata" and qrcode:
        buf = io.BytesIO(); qrcode.make(f"upi://pay?pa={SHOP['upi']}&pn={urllib.parse.quote(SHOP['name'])}&am={total:g}&cu=INR&tn=Invoice {inv_no}").save(buf, format="PNG")
        qr = f"<div style='text-align:right'><img width='110' src='data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}'><br><small>Scan to pay {inr(total)}</small></div>"
    gstin = f"<br>GSTIN: {esc(SHOP['gstin'])}" if SHOP.get("gstin") else ""
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{esc(inv_no)}</title><style>{INV_CSS}</style></head><body><div class='inv'>"
            f"<button onclick='window.print()'>Print / Save as PDF</button>"
            f"<div class='row'><div><h1>{esc(SHOP['name'])}</h1><div class='sub'>{esc(SHOP['address'])}<br>Phone: {esc(SHOP['phone'])}{gstin}</div></div>"
            f"<div><div class='badge'>{'TAX INVOICE' if SHOP.get('gstin') else 'INVOICE'}</div><div class='sub' style='text-align:right'>No: <b>{esc(inv_no)}</b><br>Date: {esc(str(when)[:16])}<br>Payment: {esc(mode)}</div></div></div>"
            f"<div class='sub' style='margin-top:14px'><b>Billed to:</b> {esc(cust)}{' · ' + esc(phone) if phone else ''}</div>"
            f"<table><tr><th>#</th><th>Item</th><th class='n'>Qty</th><th class='n'>Rate</th><th class='n'>Taxable</th><th class='n'>GST</th><th class='n'>Tax</th><th class='n'>Amount</th></tr>{''.join(rows)}"
            f"<tr class='tot'><td colspan='4'>Total</td><td class='n'>{tx_sum:.2f}</td><td></td><td class='n'>{total - tx_sum:.2f}</td><td class='n'>{total:.2f}</td></tr></table>"
            f"<div class='row'><div class='sub' style='margin-top:10px'>CGST: {cg_sum:.2f} &nbsp;|&nbsp; SGST: {cg_sum:.2f}<br>Prices include GST.</div>{qr}</div>"
            f"<div class='words'><b>Amount in words:</b> {rupees_words(total)}</div>"
            f"<div class='foot'>{('Pay via UPI: <b>' + esc(SHOP['upi']) + '</b><br>') if SHOP.get('upi') else ''}Thank you for shopping with us. This is a computer-generated invoice.</div></div></body></html>")

def _invoice_data(kind, rid):
    gmap = {p["name"]: p["gst"] or 0 for p in run("SELECT name,gst FROM products")}
    if kind == "Counter bill":
        b = run("SELECT b.*, c.name cname, c.phone cphone FROM bills b LEFT JOIN customers c ON c.id=b.customer_id WHERE b.id=?", (rid,))[0]
        items = json.loads(b["items"])
        for i in items: i["gst"] = i.get("gst") or gmap.get(i["name"], 0)
        return (f"INV-{b['created'][:4]}-{b['id']:05d}", b["created"], b["cname"] or "Walk-in customer", b["cphone"] or "", items, b["total"], b["mode"], 0.0)
    o = run("SELECT * FROM orders WHERE id=?", (rid,))[0]; items = json.loads(o["items"])
    for i in items: i["gst"] = gmap.get(i["name"], 0)
    fee = max(0.0, o["total"] - sum(i["price"] * i["qty"] for i in items))
    return (f"ORD-{o['created'][:4]}-{o['id']:05d}", o["created"], o["name"], o["phone"], items, o["total"], "Online order", fee)

def invoice_for_bill(bid): return invoice_html(*_invoice_data("Counter bill", bid))

def invoices_page():
    head("INVOICES", "Auto GST invoices", "Every bill and order gets a numbered invoice with CGST/SGST split. Print it or save as PDF.")
    kind = st.radio("Source", ["Counter bill", "Online order"], horizontal=True)
    rows = run("SELECT id, created, total FROM " + ("bills" if kind == "Counter bill" else "orders") + " ORDER BY id DESC LIMIT 100")
    if not rows: st.info("Nothing to invoice yet. Save a bill or add an order first."); return
    rid = st.selectbox("Choose", [r["id"] for r in rows], format_func=lambda i: next(f"#{r['id']} · {r['created'][:16]} · {inr(r['total'])}" for r in rows if r["id"] == i))
    data = _invoice_data(kind, rid); page = invoice_html(*data)
    a, b = st.columns(2)
    a.download_button("Download invoice (open, then Print / Save as PDF)", page, f"{data[0]}.html", "text/html", type="primary", use_container_width=True)
    if data[3]: b.link_button("Send summary on WhatsApp", wa(data[3], f"Namaste {data[2]}, thank you for shopping at {SHOP['name']}. Invoice {data[0]}: {inr(data[5])} ({data[6]})."), use_container_width=True)
    components.html(page, height=720, scrolling=True)
    with st.container(border=True):
        st.subheader("Month pack for your accountant")
        ym = st.selectbox("Month", [(date.today().replace(day=1) - timedelta(days=31 * k)).strftime("%Y-%m") for k in range(6)])
        ids = run("SELECT id FROM bills WHERE strftime('%Y-%m',created,'localtime')=?", (ym,))
        if ids:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for r in ids: d = _invoice_data("Counter bill", r["id"]); z.writestr(d[0] + ".html", invoice_html(*d))
            st.download_button(f"Download {len(ids)} invoices (ZIP)", buf.getvalue(), f"invoices_{ym}.zip", "application/zip")
        else: st.caption("No counter bills in this month.")

PAGES["Invoices"] = invoices_page
for _s, _its in NAV:
    if _s == "WORKSPACE": _its.insert(3, "Invoices")

# ================= GROWTH ENGINE + UI upgrade =================
import json, math
from datetime import date, timedelta
from itertools import combinations
import pandas as pd
import streamlit as st

ADV_CSS = """<style>
@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.block-container>div{animation:rise .35s ease both}
[data-testid="stVerticalBlockBorderWrapper"]{backdrop-filter:blur(10px);transition:border-color .2s,box-shadow .2s}
[data-testid="stVerticalBlockBorderWrapper"]:hover{border-color:#c5f43d55!important;box-shadow:0 0 0 1px #c5f43d22,0 10px 40px rgba(197,244,61,.07)!important}
.ticker{display:flex;gap:26px;flex-wrap:wrap;padding:8px 14px;margin-bottom:10px;border:1px solid #232c1d;border-radius:6px;
 background:linear-gradient(90deg,rgba(197,244,61,.08),transparent);font:500 .72rem 'JetBrains Mono',monospace;color:#9aa98a;letter-spacing:.05em}
.ticker b{color:#c5f43d;margin-left:6px}
.seg{display:inline-block;padding:2px 10px;border-radius:3px;font:600 .66rem 'JetBrains Mono',monospace;letter-spacing:.08em;text-transform:uppercase}
.seg.A,.seg.Champions{background:#2c3a12;color:#d4f77a}.seg.B,.seg.Loyal{background:#17323a;color:#8fe0f5}
.seg.C,.seg.Lost{background:#4a2420;color:#ff9b8d}.seg.AtRisk{background:#4a3a18;color:#f5c26b}
.brief{border-left:3px solid #c5f43d;padding:10px 16px;background:#0b100a;border-radius:4px;color:#e8ece4;line-height:1.6}
</style>"""


def _sales_on(off):
    d = f"date(created,'localtime')=date('now','localtime','-{off} days')"
    return scalar(f"SELECT SUM(total) FROM bills WHERE {d}") + scalar(f"SELECT SUM(total) FROM orders WHERE status='Delivered' AND {d}")


# ---------------- UI chrome ----------------
def _jump():
    v = st.session_state.get("jump", "")
    if v and v != "Jump to page...":
        goto(v); st.session_state.jump = "Jump to page..."


def _chrome():
    day = _sales_on(0)
    st.markdown(f"<div class='ticker'><span>SALES TODAY<b>{inr(day)}</b></span><span>PENDING ORDERS<b>{pending_orders()}</b></span>"
                f"<span>UDHAAR<b>{inr(scalar('SELECT SUM(amount) FROM ledger'))}</b></span><span>ALERTS<b>{len(risks())}</b></span></div>", unsafe_allow_html=True)
    st.selectbox("Jump", ["Jump to page..."] + sorted(PAGES), key="jump", on_change=_jump, label_visibility="collapsed")


# ---------------- 1. Daily briefing ----------------
def briefing_page():
    head("DAILY BRIEFING", "Your morning in 60 seconds", "Yesterday vs the same weekday last week, plus what to do first today.")
    y, w = _sales_on(1), _sales_on(8)
    ch = (y - w) / w * 100 if w else 0
    rk = risks(); high = [r for r in rk if r[0] == "HIGH"]
    c = st.columns(4)
    stat(c[0], "Yesterday's sales", inr(y), f"{'▲' if ch >= 0 else '▼'} {abs(ch):.0f}% vs last week", "" if ch >= 0 else "r")
    stat(c[1], "Orders to handle", f"{pending_orders():02d}", "Today", "a")
    stat(c[2], "High-priority alerts", f"{len(high):02d}", "Act first", "r" if high else "")
    stat(c[3], "Udhaar to collect", inr(scalar("SELECT SUM(amount) FROM ledger")), "Outstanding", "a")
    facts = [f"Sales yesterday {inr(y)} ({ch:+.0f}% vs same weekday last week).", f"{pending_orders()} orders pending.",
             f"{len(high)} high-priority alerts: " + "; ".join(f"{r[2]} ({r[3]})" for r in high[:3])]
    text = st.session_state.get("brief_txt") or " ".join(facts)
    if gemini_key() and st.button("Write my brief with Gemini", type="primary"):
        try:
            text = gen(snapshot() + "\nFacts: " + " ".join(facts) + "\nWrite a 5-line morning brief for the owner: what happened, what is risky, top 3 actions today. Plain text, rupees.",
                       "You are a sharp business advisor for an Indian kirana owner."); st.session_state.brief_txt = text
        except Exception as e: st.error(f"Gemini unavailable ({_err(e)}).")
    st.markdown(f"<div class='brief'>{text.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    st.link_button("Send brief to my WhatsApp", wa(SHOP["phone"], f"{SHOP['name']} brief\n{text}"))
    st.markdown("**Do these first**"); risk_rows(rk[:4], "br")


# ---------------- 2. Bundles (market basket) ----------------
def bundles_page():
    head("BUNDLES & COMBOS", "What customers buy together", "Market-basket analysis on 60 days of counter bills. Lift above 1 means the pair sells together more than by chance.")
    bl = run("SELECT items FROM bills WHERE date(created,'localtime')>=date('now','localtime','-60 days')")
    n, cnt, pair = len(bl), {}, {}
    for r in bl:
        names = sorted({i["name"] for i in json.loads(r["items"])})
        for a in names: cnt[a] = cnt.get(a, 0) + 1
        for p in combinations(names, 2): pair[p] = pair.get(p, 0) + 1
    rows = [{"a": a, "b": b, "Pair": f"{a} + {b}", "Bills together": c, "Support %": round(c / n * 100, 1), "Lift": round(c * n / (cnt[a] * cnt[b]), 2)}
            for (a, b), c in pair.items() if c >= 3]
    if not rows: st.info("Needs more bills. Load sample data from Command center to try it."); return
    df = pd.DataFrame(rows).sort_values(["Lift", "Bills together"], ascending=False).head(15)
    st.dataframe(df.drop(columns=["a", "b"]), hide_index=True, use_container_width=True)
    price = {p["name"]: p["price"] for p in run("SELECT name,price FROM products")}
    pick = st.selectbox("Build a combo from", df["Pair"].tolist()); r = df[df["Pair"] == pick].iloc[0]
    disc = st.slider("Combo discount %", 0, 20, 5); full = price.get(r["a"], 0) + price.get(r["b"], 0); deal = round(full * (1 - disc / 100))
    st.markdown(f"**{pick}**: normal {inr(full)} → combo **{inr(deal)}**")
    msg = f"Namaste! {SHOP['name']} combo offer: {r['a']} + {r['b']} for just {inr(deal)} (save {inr(full - deal)}). This week only!"
    st.code(msg, language=None)
    for c in run("SELECT * FROM customers WHERE phone<>'' LIMIT 6"): st.link_button(f"Send to {c['name']}", wa(c["phone"], msg))


# ---------------- 3. ABC analysis ----------------
def abc_page():
    head("ABC ANALYSIS", "Where 80% of your revenue comes from", "A items drive 80% of sales, B the next 15%, C the tail. Protect A, trim C.")
    df = lines(30)
    if df.empty: st.info("No sales yet."); return
    g = df.groupby("name").rev.sum().sort_values(ascending=False); share = g / g.sum() * 100; prev = share.cumsum() - share
    cls = prev.map(lambda p: "A" if p < 80 else "B" if p < 95 else "C")
    t = pd.DataFrame({"Revenue ₹": g.round(0), "Share %": share.round(1), "Cumulative %": share.cumsum().round(1), "Class": cls})
    c = st.columns(3)
    for col, k, tag in zip(c, "ABC", ["Never run out", "Keep steady", "Trim or bundle"]): stat(col, f"Class {k} items", f"{(cls == k).sum():02d}", tag, "" if k == "A" else "a" if k == "B" else "r")
    with st.container(border=True):
        st.subheader("Pareto curve"); st.line_chart(t["Cumulative %"], color="#c5f43d")
    st.dataframe(t, use_container_width=True)
    low = [p["name"] for p in run("SELECT name FROM products WHERE stock<=low_at")]
    hit = [n for n in low if cls.get(n) == "A"]
    if hit: st.error("Class A items low on stock right now: " + ", ".join(hit) + ". Restock these first, each stock-out costs real revenue.")


# ---------------- 4. Customer segments (RFM) ----------------
def segments_page():
    head("CUSTOMER SEGMENTS", "Right message, right customer", "RFM scoring: how recently, how often and how much each customer buys.")
    rows = []
    for c in run("SELECT * FROM customers"):
        ph = "".join(ch for ch in c["phone"] if ch.isdigit())[-10:]
        b = run("SELECT COUNT(*) n, COALESCE(SUM(total),0) s, MAX(created) l FROM bills WHERE customer_id=?", (c["id"],))[0]
        o = run("SELECT COUNT(*) n, COALESCE(SUM(total),0) s, MAX(created) l FROM orders WHERE phone LIKE ? AND status<>'Cancelled'", ("%" + (ph or "x"),))[0]
        last = max([x for x in (b["l"], o["l"]) if x], default=None); freq = b["n"] + o["n"]; rec = (date.today() - date.fromisoformat(last[:10])).days if last else None
        seg = "New" if rec is None else "Champions" if rec <= 14 and freq >= 5 else "Loyal" if rec <= 30 and freq >= 2 else "AtRisk" if rec <= 60 else "Lost"
        rows.append({"Customer": c["name"], "Phone": c["phone"], "Recency (days)": rec, "Visits": freq, "Spent ₹": b["s"] + o["s"], "Segment": seg})
    if not rows: st.info("Add customers in Khata / Udhaar first."); return
    df = pd.DataFrame(rows); cols = st.columns(4)
    for col, s, tag in zip(cols, ["Champions", "Loyal", "AtRisk", "Lost"], ["Reward", "Nurture", "Win back", "Last chance"]):
        stat(col, s.replace("AtRisk", "At risk"), f"{(df.Segment == s).sum():02d}", tag, "" if s in ("Champions", "Loyal") else "a" if s == "AtRisk" else "r")
    st.dataframe(df.sort_values("Spent ₹", ascending=False), hide_index=True, use_container_width=True)
    seg = st.selectbox("Campaign for", ["Champions", "Loyal", "AtRisk", "Lost"], index=2)
    default = {"Champions": "you are our top customer! Enjoy a special thank-you discount.", "Loyal": "thanks for shopping with us. Here is 5% off your next order.",
               "AtRisk": "we have missed you! Here is 10% off this week.", "Lost": "come back for 15% off, just for you."}[seg]
    offer = st.text_input("Message", default)
    for r in df[df.Segment == seg].to_dict("records"):
        if r["Phone"]: st.link_button(f"WhatsApp {r['Customer']}", wa(r["Phone"], f"Namaste {r['Customer']}, {SHOP['name']}: {offer}"))


# ---------------- 5. Smart markdown ----------------
def markdown_page():
    head("SMART MARKDOWN", "Sell it before it expires", "Discount sized from days left and your sales speed. Never goes below cost.")
    rate = (lines(30).groupby("name").qty.sum() / 30) if len(lines(30)) else pd.Series(dtype=float); out = []
    for p in run("SELECT * FROM products WHERE expiry IS NOT NULL AND expiry<>'' AND stock>0"):
        dl = days_left(p["expiry"])
        if dl is None or dl > 14: continue
        surplus = p["stock"] - rate.get(p["name"], 0) * max(dl, 0)
        if surplus <= 0: continue
        disc = round(min(40, 10 + 30 * surplus / p["stock"])); new = max(round(p["price"] * (1 - disc / 100)), math.ceil(p["cost"] or 0))
        out.append({"id": p["id"], "Item": p["name"], "Days left": dl, "Stock": p["stock"], "Likely unsold": round(surplus), "Price ₹": p["price"], "Suggested ₹": new, "Discount %": round((1 - new / p["price"]) * 100)})
    if not out: st.success("Nothing needs a markdown. Stock will sell before it expires."); return
    df = pd.DataFrame(out); stat(st.columns(3)[0], "Value at risk", inr((df["Likely unsold"] * df["Price ₹"]).sum()), "Could be wasted", "r")
    st.dataframe(df.drop(columns="id"), hide_index=True, use_container_width=True)
    for r in out:
        a, b = st.columns([5, 1.4], vertical_alignment="center"); a.markdown(f"**{r['Item']}**: {inr(r['Price ₹'])} → **{inr(r['Suggested ₹'])}** ({r['Discount %']}% off)")
        if b.button("Apply price", key=f"mk{r['id']}"):
            run("UPDATE products SET price=? WHERE id=?", (r["Suggested ₹"], r["id"])); log("Markdown applied", f"{r['Item']} {r['Price ₹']:g} → {r['Suggested ₹']:g}"); st.rerun()


# ---------------- 6. Cash runway ----------------
def runway_page():
    head("CASH RUNWAY", "Will you have the cash?", "30-day projection from your real profit, expenses, supplier dues and udhaar collections.")
    df = lines(30); profit = df.profit.sum() / 30 if len(df) else 0
    spend = scalar("SELECT SUM(amount) FROM expenses WHERE date(created,'localtime')>=date('now','localtime','-30 days')") / 30
    dues, ud = scalar("SELECT SUM(total-paid) FROM purchases"), scalar("SELECT SUM(amount) FROM ledger")
    a, b = st.columns(2); cash = a.number_input("Cash + bank today ₹", 0.0, value=20000.0, step=1000.0); coll = b.slider("Udhaar you expect to collect (%)", 0, 100, 50)
    bal = [cash + k * (profit - spend) - (dues / 15 * min(k, 15)) + ud * coll / 100 / 30 * k for k in range(31)]
    c = st.columns(3); stat(c[0], "Daily profit", inr(profit), "30-day avg"); stat(c[1], "Daily costs", inr(spend), "Expenses", "a"); stat(c[2], "Lowest balance", inr(min(bal)), "Next 30 days", "r" if min(bal) < 0 else "")
    with st.container(border=True):
        st.subheader("Projected balance"); st.line_chart(pd.DataFrame({"Cash ₹": bal}), color="#c5f43d")
    if min(bal) < 0: st.error(f"You may run short by {inr(-min(bal))}. Collect udhaar earlier or negotiate supplier credit.")
    else: st.success("Cash stays positive for the next 30 days.")


# ---------------- install ----------------
def install():
    st.markdown(ADV_CSS, unsafe_allow_html=True)
    PAGES.update({"Daily briefing": briefing_page, "Bundles & combos": bundles_page, "ABC analysis": abc_page, "Customer segments": segments_page,
                  "Smart markdown": markdown_page, "Cash runway": runway_page})
    NAV.insert(1, ("GROWTH ENGINE", ["Daily briefing", "Bundles & combos", "ABC analysis", "Customer segments", "Smart markdown", "Cash runway"]))
    for k, fn in list(PAGES.items()):
        PAGES[k] = (lambda f: (lambda: (_chrome(), f())))(fn)

install()

main()
