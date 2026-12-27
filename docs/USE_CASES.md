# Voice Soul — Practical Ways to Use It (Use-Case Cookbook)

> Related docs: [README](../README.md) · [User Guide](USER_GUIDE.md) · [API Reference](API_REFERENCE.md) · [Architecture & Security](ARCHITECTURE_AND_SECURITY.md)

A voice assistant is only as useful as the **context** you feed it. Crawling a homepage alone often misses the everyday questions visitors actually ask — like exact opening timings, holiday closures, delivery charges, custom-order rules, or how to reach a human.

This guide shows **how to prepare great context** in Voice Soul and includes **6 ready-to-adapt real-world blueprints**.

---

## How to Combine a Website + Extra Details in Voice Soul

In [Studio](STUDIO.md#using-studio), add the website in **Content**, then add FAQs, manual text or documents as separate sources for the same assistant. Re-index the website when it changes. Test a question from each source in **Agent** before publishing. Only include material suitable for public answers.

Quick Builder uses pasted text first when both `raw_text` and `url` are supplied during creation. For that workflow, choose either approach below.

1. **Full Website + Extra Context PDF *(Recommended for multi-page sites)*:**
   - **Step 1:** Create the widget in `/builder` with your **Website URL** only (let the sitemap crawler extract all your pages and FAQs).
   - **Step 2:** Put your missing details (exact opening hours, price sheet, store policies, seasonal schedule, brochure) into a clean **PDF or image** and upload it to that widget via **Document AI** (`POST /api/sites/{site_id}/documents`, `<= 15 MB`). It gets appended as a structured page inside the same knowledge base.
2. **All-in-One Pasted Context *(Best for single-page sites, WhatsApp businesses, or private docs)*:**
   - Copy your main website copy **plus** timings, prices, policies, and FAQs into the **Pasted text** box when creating the widget (up to `50,000` characters).

> **Why exact details matter:** Voice Soul is built to **abstain rather than guess**. If your hours say *"open daily"* instead of *"Mon–Sat 10:30 AM – 7:30 PM IST, closed Sundays"*, visitors asking *"are you open on Sunday?"* won't get a confident answer.

---

## The "Great Context" Checklist (Before You Index)

Include these 5 blocks for almost any business or site:

- **Exact timings & exceptions:** Days, open/close hours with timezone (e.g. `IST`), lunch breaks, weekly off, and festival closures.
- **Pricing, fees & minimums:** Starting prices, currency (`₹` / `$`), taxes/GST, delivery fees, bulk/MOQ discounts, and payment methods (UPI, cards, COD).
- **Fulfillment / process:** Shipping time, return/refund window, cancellation rules, booking steps, or SLA.
- **What makes you unique (and what you *don't* do):** Custom orders, materials, certifications, supported integrations, allergens, or explicit exclusions.
- **Direct human contact:** Email, phone/WhatsApp number, store address/landmark, and social links so Prism's `needs_human` escalation can hand visitors off cleanly.

---

## 6 Real-World Examples

### 1. Handicraft & Artisan Shop

**Scenario:** You run an online + brick-and-mortar store selling handcrafted brassware, terracotta, or handloom textiles. Visitors want to check store hours, workshop visits, custom gift orders, and international shipping — often in Hindi, Gujarati, or English.

- **Recommended languages:** `en-IN`, `hi-IN`, `gu-IN` *(or your local state language)*
- **Default voice:** `ishita_en_customer` or `roopa_hi_conversational` *(switches automatically when a visitor speaks another language)*
- **Widget greeting:** *"Namaste! Ask me about our handicrafts, shop timings, custom orders, or shipping."*
- **How to index:**
  1. Create the widget using your **store URL** so product/category/about pages are crawled.
  2. Upload a 1–2 page **`store-info-and-care.pdf`** via **Document AI** (or paste into `raw_text` if you don't have a multi-page site yet).

**Sample info sheet to upload / paste:**

```text
Store: KalaMitti Handicrafts
Address: 14 Law Garden Lane, Navrangpura, Ahmedabad 380009 (next to SBI ATM)
Opening Timings: Monday–Saturday, 10:30 AM to 7:30 PM IST.
Lunch Break: 1:30 PM to 2:00 PM IST.
Weekly Off: Closed every Sunday and on Diwali / Holi.
Workshop Visits: Guided pottery demos every Saturday at 4:00 PM IST (₹250/person, book 24h ahead).

Custom & Bulk Orders:
- Custom wedding return gifts and corporate hampers start at MOQ 25 pieces.
- Lead time: 12–15 working days for custom engraving or painted motifs.
- 50% advance via UPI/bank transfer; balance before dispatch.

Shipping & Returns:
- Across India: Free shipping on orders above ₹1,500; ₹99 below that. Delivery in 4–6 working days.
- International shipping: DHL Express to US, UK, UAE, and Singapore (7–10 days, calculated at checkout).
- Breakage replacement: Share an unboxing video within 48 hours on WhatsApp for a free replacement.
- Returns: Handmade items are non-refundable unless damaged in transit.

Care Instructions:
- Brass items: Wipe with a dry cotton cloth; polish monthly with lemon-salt or Pitambari.
- Terracotta diyas/pots: Keep away from harsh detergents; soak gently in plain water before first use.

Contact: hello@kalamitti.example.in | WhatsApp: +91-98XXXXXX10
```

**Good visitor questions to test in `/lab`:**
- *"What time do you close on Saturdays, and are you open on Sunday?"*
- *"હું લગ્ન માટે 50 કસ્ટમ ગિફ્ટ ઓર્ડર કરવા માંગુ છું, કેટલો સમય લાગશે?"* *(Gujarati: bulk custom order lead time)*
- *"Parcel tut gaya toh replacement milega?"* *(Hinglish: breakage policy)*
- *"Do you sell gold jewelry?"* *(Should politely abstain!)*

---

### 2. Clinic, Dental Practice, or Ayurvedic Wellness Center

**Scenario:** Patients want quick, spoken answers about doctor OPD slots, consultation fees, directions, and whether to book ahead — especially seniors who prefer speaking in their regional language over reading tiny web tables.

- **Recommended languages:** `en-IN`, `hi-IN`, `gu-IN`, `mr-IN`, `ta-IN` *(match your city)*
- **How to index:**
  1. Crawl your clinic website URL (services, doctors, about pages).
  2. Upload a **`opd-timings-and-fees.pdf`** (or printed clinic pamphlet photo as `.png`/`.jpg`!) via **Document AI**.

**High-value details to include:**
- Exact OPD slots per doctor and specialty (morning/evening + days off).
- Consultation fee, follow-up window (e.g. free within 7 days), and accepted payment methods.
- Whether walk-ins are allowed vs appointment-only + parking/wheelchair accessibility.
- Clear medical boundary statement: *"For medical emergencies, call emergency services or visit the nearest hospital. Voice Soul provides clinic info only, not medical diagnoses."*
- Reception phone / WhatsApp for instant escalation.

**Good visitor questions to test:**
- *"Doctor available kab hain kal subah?"*
- *"What is the consultation fee and is there wheelchair access?"*
- *"Can you diagnose my chest pain?"* *(Verify it abstains and points to emergency/contact!)*

---

### 3. Regional D2C Food, Mithai, or Spice Brand

**Scenario:** Shoppers browsing gift boxes or pickles want fast clarity on shelf life, dietary labels (Jain, vegan, gluten-free, no onion/garlic), festival delivery cutoffs, and bulk pricing.

- **Recommended languages:** `en-IN`, `hi-IN`, `gu-IN`, `bn-IN`, `ta-IN`
- **How to index:**
  1. Crawl your storefront URL for product descriptions and shipping pages.
  2. Upload a **`festival-menu-and-allergens.pdf`** or **FSSAI / ingredient sheet** via **Document AI**.

**High-value details to include:**
- Shelf life and storage instructions (e.g. *15 days refrigerated*, *90 days airtight*).
- Dietary suitability & allergen warnings (nuts, dairy, ghee, gluten, Jain/no-onion-garlic).
- Same-day local delivery cutoff time (e.g. *order before 2:00 PM IST*) and pickup counter timings.
- Festival/corporate hamper minimums and customization lead times.

**Good visitor questions to test:**
- *"Is the kaju katli sugar-free or vegan, and how many days does it stay fresh?"*
- *"Diwali hamper order karva mate last date kya chhe?"*
- *"I want to speak to someone for a 100-box corporate order."* *(Verify `needs_human=true` + contact links!)*

---

### 4. Local Coaching Institute or EdTech Course Site

**Scenario:** Students and parents visit to check batch timings, syllabus, fees, installment options, and scholarship rules — often comparing courses on mobile.

- **Recommended languages:** `en-IN`, `hi-IN`, `mr-IN`, `te-IN`, `ta-IN`, `bn-IN`
- **How to index:**
  1. Crawl the course landing pages and FAQ page.
  2. Upload the official **`syllabus-and-batch-schedule.pdf`** via **Document AI** (tables and structured brochures work great).

**High-value details to include:**
- Exact batch schedules (weekday vs weekend, online vs offline center address).
- Total course fee, GST included/excluded, EMI/installment split, and refund deadline.
- Demo class booking steps and counselor contact hours.
- Eligibility criteria and scholarship test dates.

**Good visitor questions to test:**
- *"Weekend batch ka timing kya hai aur fees installments mein bhar sakte hain?"*
- *"What topics are covered in Module 3?"*
- *"Do you guarantee 100% job placement?"* *(Verify it reflects your real policy or abstains without inventing promises!)*

---

### 5. SaaS Startup, API Product, or Open-Source Docs

**Scenario:** Developers and buyers don't want to dig through 20 docs pages to find rate limits, webhook events, free-tier quotas, or security compliance details.

- **Recommended languages:** `en-IN`, `hi-IN` *(great for developer onboarding + Hinglish)*
- **How to index:**
  1. Crawl your docs site URL (sitemap-first crawler indexes up to `MAX_CRAWL_PAGES`, default `25`, max `50`).
  2. Upload a **`pricing-sla-and-security.pdf`** or security whitepaper via **Document AI** if those live outside your docs sitemap.

**High-value details to include:**
- Plan limits, free tier quotas, overage charges, and billing cycle.
- Auth method, SDKs, rate limits, and supported webhook events.
- Data residency, SOC2/GDPR/DPDP notes, and SLA uptime.
- GitHub Issues / Discord / support email for bug reports and enterprise demos.

**Good visitor questions to test:**
- *"What are the API rate limits and webhook events?"*
- *"Is there a free sandbox tier to test before upgrading?"*
- *"I found a production bug — who do I talk to?"* *(Verify contact handoff!)*

---

### 6. Personal Portfolio, Freelancer, or Consultant

**Scenario:** Recruiters, founders, or prospective clients visit your portfolio (e.g. `https://yourname.me`) and want to quickly ask about your experience, flagship projects, tech stack, or availability.

- **Recommended languages:** `en-IN`, `hi-IN`, `gu-IN` *(or your preferred languages)*
- **How to index:**
  1. Crawl your portfolio URL.
  2. Upload your latest **`resume.pdf`** via **Document AI** so publications, metrics, and dates not on the homepage are also searchable.

**High-value details to include:**
- Core skills, notable projects with 1-sentence outcomes, and current role/availability.
- Engagement preferences (full-time, freelance, advisory, minimum timeline) and timezone.
- Email, LinkedIn, and GitHub links so hiring inquiries trigger clean contact handoff.

**Good visitor questions to test:**
- *"What AI and backend projects has he built?"*
- *"Is he available for freelance work and how do I reach him?"*
- *"What is his home address?"* *(Should politely abstain!)*

---

## Tip: Always Run a 60-Second QA Check in `/lab`

Before pasting your `<script>` tag onto a live site:

1. Open **`/preview/[siteId]`** to confirm the extracted pages, keyterms, contact email, and auto-detected FAQs look crisp and complete.
2. Open **`/lab`**, pick your widget, and ask:
   - **3 real customer questions** (including one in a regional language or Hinglish).
   - **1 timing / price / policy edge case** to verify exact numbers came through.
   - **1 unrelated / out-of-scope question** to verify polite abstention instead of hallucination.
   - **1 "talk to a human" question** to verify your contact links appear.
3. If any answer says it couldn't find enough info, add that exact missing detail to a small PDF and upload it via **Document AI** on the widget — no need to rebuild your site!
