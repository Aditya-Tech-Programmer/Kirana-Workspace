<div align="center">

# 🛒 Kirana Workspace 🛒 

### The AI-powered back office for neighbourhood kirana stores

*Billing · Khata · Inventory · GST · Delivery · Gemini AI · Growth engine*

**[Quick start](#-quick-start) · [Features](#-features) · [AI](#-gemini-ai) · [Demo](#-3-minute-demo) · [Architecture](#-architecture)**

</div>

---

## 💡 Why this exists

India has millions of kirana stores, and most run on **paper notebooks, memory and guesswork**. The result is quiet, constant leakage:

| Leak | What happens today | What Kirana Workspace does |
|---|---|---|
| 📉 **Stock-outs** | Best sellers run out unnoticed | Health score, low-stock alerts, 7-day demand forecast and auto purchase order |
| 🗑️ **Expiry loss** | Goods expire on the shelf | Expiry alerts and AI-sized markdowns that never go below cost |
| 📒 **Unpaid udhaar** | Money is forgotten in notebooks | Credit limits and one-tap WhatsApp reminders |
| 🕳️ **Hidden leakage** | Voids, below-cost bills, shrinkage | Anomaly watch and a full audit trail |
| 🧾 **Paperwork** | Hand-written bills and GST | Counter billing, GST summary and CSV exports for the accountant |

One laptop, one command, no special hardware.

---

## ✨ Features

### 🏪 Run the shop
- **Counter billing** with Cash / UPI / Khata, GST and downloadable bills
- **Online and WhatsApp orders** with a **delivery planner** and combined pick list
- **Inventory** with cost, GST, expiry and low-stock alerts, plus **stock count** and a **bulk price manager**
- **Khata / udhaar** ledger with per-customer **credit limits**
- **Suppliers and purchases**, payables, expenses and **day close** (cash book)
- **Bill history** with void and automatic stock and khata reversal
- **UPI QR collection** and UPI history
- **Reports and Finance:** profit and loss, GST summary, CSV exports
- **Audit trail** of every change

### 📊 Know your business
- **Command center** with a 0 to 100 **shop health score**
- **Risk monitoring** and **Anomaly watch** (unusual sales days, below-cost billing, repeated voids, stock shrinkage)
- **Forecast & PO:** 7-day demand forecast using trend and weekday patterns, with a WhatsApp-ready purchase order

### 🚀 Growth engine
| Page | What it gives the owner |
|---|---|
| **Daily briefing** | Yesterday vs the same weekday last week, top actions, and a Gemini-written brief |
| **Bundles & combos** | Market-basket analysis (support and lift) with auto-priced combo offers |
| **ABC analysis** | Pareto view of the items that drive 80% of revenue |
| **Customer segments** | RFM segments (Champions, Loyal, At risk, Lost) with one-tap WhatsApp campaigns |
| **Smart markdown** | Discounts sized to days-to-expiry and sales speed, floored at cost |
| **Cash runway** | 30-day cash projection from real profit, expenses, dues and udhaar |

### 🎨 UI
Dark terminal-style theme, live status ticker, **Jump to page** search on every screen, glass cards with hover glow, and animated transitions.

---

## 🤖 Gemini AI

All AI features are **optional**. Without a key, the core app and a built-in rules assistant still work.

- 📸 **AI scan:** photograph a supplier bill and stock updates; photograph a handwritten khata page and the ledger updates (you confirm before saving)
- 🎙️ **Ask your shop** in plain English, or by voice in **Hindi, Marathi or English**
- ✍️ **AI marketing studio:** WhatsApp offers in the customer's language, built from real stock and expiry data
- 🧠 **Daily briefing** narrative written from live shop data

---

## 🚀 Quick start

```bash
git clone <your-repo-url>
cd <repo-folder>
pip install streamlit pandas "qrcode[pil]" google-genai
streamlit run app.py
```

Open **kiranaworkspace.streamlit.app**

### Optional configuration

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Enables AI scan, voice, studio and AI answers (or paste it in **Ask your shop → AI settings**) |
| `GEMINI_MODEL` | Override the model (default `gemini-3.1-flash-lite`) |
| `SHOP_NAME` `SHOP_AREA` `SHOP_ADDRESS` `SHOP_PHONE` `SHOP_UPI` | Shop details (also editable in **Settings**) |

---
## Guide to use app
1. Open **Command center → Demo mode → Load sample data** (60 days of realistic bills, orders and customers; one click removes them).
2. **Command center:** show the health score and the "Do these next" queue.
3. **Daily briefing:** generate the Gemini brief.
4. **Forecast & PO:** send a purchase order on WhatsApp.
5. **Bundles & combos** and **Smart markdown:** turn data into offers.
6. **AI scan:** upload a supplier bill photo and watch stock update.
7. **Anomaly watch:** catch leakage before it hurts.

---

## 🏗️ Architecture

```
Shop owner
    |
Streamlit UI
    |
Pages (billing, inventory, khata, growth engine ...)
    |-- SQLite shop.db            (all records, local)
    |-- Risk / forecast / anomaly engines (pandas)
    |-- Google Gemini             (optional: vision, audio, text)
    |-- WhatsApp links (wa.me)    (reminders, offers, purchase orders)
    `-- UPI QR                    (payment collection)
```

- **Single-file app** (`app.py`), local **SQLite** storage, no server to manage
- Every write goes through one helper and is recorded in the **audit trail**
- Gemini is only called when you click an AI action, using a compact summary of your shop data

---

## 🗂️ Project structure

```
.
├── app.py          # the complete application
├── shop.db         # created on first run (your data)
└── README.md
```

---

## ⚠️ Notes and limits

- Data is stored locally in `shop.db`. Use **Settings → Backup** to download a copy.
- Profit figures are **estimates** (selling price minus cost price).
- The GST summary assumes prices include GST. Confirm with your accountant before filing.
- Owner-only app with **no login screen**. Run it on a trusted machine.
- AI scan results should always be reviewed before saving.

---

## 🛣️ Roadmap

- [ ] Staff accounts and role-based access
- [ ] Barcode scanning at the counter
- [ ] Offline-first PWA wrapper
- [ ] Multi-language UI labels (Hindi, Marathi)
- [ ] Cloud sync and multi-shop support

---

<div align="center">

**Hisaab first. Every bill, stock and udhaar in one place.**

Built for the shops around us. 🧡

</div>
