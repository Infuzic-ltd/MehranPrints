# Mehran Prints ERP

Job tracking for a textile printing house, from customer enquiry to delivery. Floor staff use a touch-friendly, bilingual (English and Urdu) kiosk that signs in with a PIN, and each person only sees the features they are allowed to use.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo        # machines, techniques, products, team, 22 demo jobs, 5 demo RFQs
python manage.py runserver 0.0.0.0:8000
```

| Screen | URL | Sign-in |
|---|---|---|
| Staff kiosk (tablet on the floor) | `/kiosk/` | Name + PIN |
| Manager screens | `/` | Username + password |
| Enquiries and quotations | `/rfq/` | Username + password, or kiosk office tiles |
| Manage team | `/team/` | Admin, or anyone given "Manage team" |
| Master data (machines, techniques, products, customers) | `/admin/` | Admin, or anyone given "Master data setup" |

## Demo logins

**Change every demo PIN and password before real use.**

| Username | Role | Kiosk PIN | Password |
|---|---|---|---|
| admin | Admin (everything) | 1234 | admin123 |
| sana | Office / Sales | 7777 | sana1234 |
| faisal | Supervisor | 5555 | none |
| kamran | Designer | 6666 | none |
| aslam, rizwan | Machine Operator | 1111, 2222 | none |
| nadeem | QC Inspector | 3333 | none |
| shahid | Store / Dispatch | 4444 | none |
| imran | Colour Master | 8888 | none |

## Access control

- Admins can do everything. Every other member gets only the features ticked for them in Manage Team. Role presets (Manager, Designer, Operator and so on) fill in the boxes, and any box can then be changed.
- Every feature can be granted, including the office features (team, RFQ, master data). Only an admin can make someone else an admin. A non-admin team manager can only grant features they have themselves.
- Kiosk PINs are exactly 4 digits. The kiosk signs in by itself after the 4th digit and locks for 60 seconds after 5 wrong tries.
- Admins can reveal each member's PIN and password with the eye button in Manage Team. Sign-in still checks one-way hashes. The revealable copies are stored encrypted with a key derived from `DJANGO_SECRET_KEY`, so keep that key set and unchanged. Passwords set outside Manage Team (for example with `createsuperuser`) show as "not recorded" until they are set again there.
- Every kiosk form has a "Work done by" dropdown, so a supervisor can enter work for someone else. History records both who did the work and who entered it.

## Workflow

Enquiry (RFQ) → quotation → jobs.
Design → Screens → *Awaiting sample fabric* → Sampling → Sample dispatch (sample challan) → *Awaiting approval* (resample loops back) → *Awaiting bulk stock* (lots) → Production → Quality check (wash, crack, durability, feel) → Ready → Delivered (delivery challan).
**Log Production** asks when the run started and finished (date and time) instead of a shift. Finished defaults to now. Started defaults to when that machine last stopped today, or 8:00 AM. The form shows the run length and pieces per hour, and refuses an end before the start, a time in the future or a run longer than 24 hours.
Stages in *italics* are the customer's turn and appear on the dashboard chase list. Challan numbers are generated automatically (SC-YYMM-#### for samples, DC-YYMM-#### for bulk). The printed A4 holds a customer copy and an office copy.

## Accounts and billing

- **Invoices:** pick a customer, tick the jobs to bill, check pieces and rates, add extra charges, discount and sales tax, then **Issue & print**. Pieces default to what was delivered and not yet billed. Rates come from the quotation, otherwise from the last invoice for the same product and technique. Drafts have no number. The number (INV-YYMM-####) is given on issue.
- **Partial payments:** each payment is recorded against one invoice, or as an advance on account. An invoice shows Unpaid, Part paid, Paid or Overdue, and a payment larger than the invoice balance is refused. Every payment prints a receipt (RCP-YYMM-####) with a customer copy and an office copy.
- **Customer ledgers:** a running balance of invoices against payments, with an opening balance per customer, a printable statement and a WhatsApp reminder. **Customer balances** lists who owes what.
- **Daily expenses (general ledger):** the **Add Expense** kiosk tile takes a category, the account it was paid from, the amount, who was paid, a receipt photo, an optional job and who spent it. **Cash & bank** shows every rupee in and out with a running balance per account, and handles transfers between accounts (for example a bank-to-cash top-up).
- **Bank & billing setup** (admin): business details printed on invoices (NTN, STRN, default tax, payment days, terms), cash and bank accounts with opening balances, the accounts that print on invoices, and the expense categories.
- **Invoice QR:** upload the bank's Raast or merchant QR for each account, and customers scan it to pay. With no QR uploaded, the invoice prints a QR holding the bank details as text. Banking apps cannot pay from that one. It is only for copying the details.
- Permissions: Invoices, Payments, Expenses, Ledgers and Bank setup are separate boxes in Manage Team. The **Accountant** preset covers billing. Supervisors get Expenses only, and only an admin can delete an expense.
- An invoice that has payments cannot be edited or voided. Voiding keeps the number for the audit trail.
- Store and purchase permissions are separate boxes too: Store stock, Receive material, Issue material, Issue colour to a job, Vendor bills, Vendor payments, See job costs, and Reports. New presets: **Colour Master** (store + issue), plus store and report boxes added to the Accountant, Supervisor and Store / Dispatch presets. Existing members only get new boxes when someone ticks them.

## Raw material store

- **Receive Material** (kiosk tile and sidebar): pick the vendor (or type a new one), tap each material, enter how much came (decimals are fine) and the rate if it is known, and add their challan number and a slip photo. Saving prints a GRN (GRN-YYMM-####) with a store copy and an office copy.
- **Issue Material:** take stock out to a job, a machine or general floor use. More than is in the store is refused. The colour master can also start it from a job ("Issue Colour / Material").
- **Store stock** = opening stock + received − issued. Each material has an "alert below" level. Low items show first in red and as a count on the sidebar and kiosk tile. A material card shows every receipt and issue with a running balance.
- **Materials setup:** name, Urdu name, kind (ink, chemical, emulsion, mesh, paper, film, packaging, spare, other), unit, opening stock and rate, and alert level.

## Vendor bills and payments

- **New bill:** pick the vendor, tick the deliveries the bill covers, check the rates, then add any extra lines (transport, service) plus discount, sales tax, their bill number, a photo and the due date (default: bill date + the vendor's payment days). A bill can also be made for a service with no delivery. Billed deliveries drop off the unbilled list. Voiding a bill frees them again.
- **Pay vendor:** full or part payment against a bill, from a chosen cash or bank account (the form warns when the account would go below zero). Paying more than the bill balance is refused. Each payment prints a payment voucher (VP-YYMM-####).
- A bill shows Unpaid, Part paid, Paid or Overdue. A bill with payments cannot be edited or voided.
- **Vendor ledger** shows a running balance of bills against payments, with a printable statement. Vendor payments appear in **Cash & bank** as money out, and the accounts overview shows "We owe vendors" and the bills due.

## Job costing

- Every issue to a job is costed at the material's **average cost** on that date (all priced deliveries plus the opening stock). Example: 10 kg at 1,000 and 10 kg at 1,200 give 1,100 a kg, so 2.5 kg costs 2,750.
- If no price is known yet, the issue is marked "price pending". It is costed automatically once a vendor bill sets the rate.
- The job page shows a **Job cost** card: material cost by kind, job expenses, total cost, cost per printed piece, what has been billed and the margin so far.
- People without money access (for example the Colour Master) see the quantities issued, never the rupees.

## Reports

**Reports** (sidebar and kiosk tile) has five reports. Each has From and To calendars and quick chips (Today, Yesterday, This week, This month, Last month, Last 30 days), and each can be printed or downloaded as Excel/CSV.
- **Production:** pieces, machine hours, pieces per hour and rejects. A chart shows daily output, or weekly for long ranges. Tables break it down by machine, operator and job.
- **Stock:** customer goods per job: received, printed, rejected, delivered, still unprinted on the floor, and printed but not sent.
- **Samples:** rounds printed, approved, sent back, first-time approval rate, days to approve, results by customer, and samples waiting with customers.
- **Raw material:** opening, received, issued and closing stock for every material, plus its value at average cost, cost by job and use by kind.
- **Machines:** running, setup, idle and repair time per machine, utilisation, setups against their estimates, breakdowns with average fix time, every repair (problem, who repaired it, what was fixed) and the full status history. A chip row filters to one machine.

## Machine status log

Changing a machine's status on the kiosk (**Machine Status**) asks only what that status needs:
- **Running:** which job. "＋ New job" opens New Order and comes back with the new job picked; New Order also takes bulk stock already received.
- **Setup:** which job and the estimated setup time.
- **Repair:** what the problem is and who is repairing it (a team member or an outside mechanic). Leaving repair asks what was fixed.
- **Idle:** an optional reason.

Each change closes the previous stretch and opens a new one in the machine log (`MachineLog`), kept apart from production entries. Logging production also keeps the log in step (running on that job, or idle once the job is finished).

## Urdu on office screens

Office screens show Urdu under or beside each English label, like the kiosk. All the Urdu is in one file, `erp/urdu.py`, so it can be reviewed and corrected in one place. A label missing from the file shows in English only. Customer documents (invoice, receipt, statement, challan, quotation, vendor statement) stay English. Internal prints (job card, GRN, payment voucher) include Urdu.

## Going live (Vercel + Neon + Cloudinary)

The live site runs on Vercel, keeps its data in a Neon Postgres database, and stores uploaded photos on Cloudinary. Vercel detects Django by itself: it installs `requirements.txt`, runs `collectstatic` and serves `/static/` from its CDN.

**Vercel project settings → Environment Variables** (Production):

| Name | Value |
|---|---|
| `DATABASE_URL` | Neon **pooled** connection string (`postgresql://…-pooler…/neondb?sslmode=require`) |
| `DJANGO_SECRET_KEY` | a long random string. **Never change it once live**: it also encrypts the PINs admins can reveal |
| `CLOUDINARY_URL` | from the Cloudinary dashboard ("API environment variable"): only the part starting `cloudinary://API_KEY:API_SECRET@CLOUD_NAME`, no `CLOUDINARY_URL=` and no `<placeholders>`. If it is wrong, saving a photo shows a "photo couldn't be uploaded" page that says what to fix, and nothing is half-saved. |
| `DJANGO_ALLOWED_HOSTS` | optional, e.g. `mehran-prints.vercel.app,erp.yourdomain.com` (default: any) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | only for a custom domain, e.g. `https://erp.yourdomain.com` (`*.vercel.app` is already trusted) |

**First time:** create the tables and the admin from this computer. Fill in `.env.live` in the project folder (git-ignored) with the **same** `DATABASE_URL`, `DJANGO_SECRET_KEY` and `CLOUDINARY_URL` as on Vercel, then run:

```
MEHRAN_LIVE=1 .venv/bin/python manage.py migrate
MEHRAN_LIVE=1 .venv/bin/python manage.py setup_live
```

Without `MEHRAN_LIVE=1`, every command uses the local SQLite database, so day-to-day testing never touches live data.

`setup_live` adds the machines, techniques, products, expense categories and materials list, a "Cash in hand" account, and asks for the admin's name, username, password and kiosk PIN. It adds no demo data and is safe to run again.

**Updates:** push to `main` and Vercel redeploys by itself. When an update adds a database migration, run `MEHRAN_LIVE=1 .venv/bin/python manage.py migrate` before or right after the push.

Notes:
- Without `DATABASE_URL` and `CLOUDINARY_URL` the app uses SQLite and the local `media/` folder, so it runs on this computer exactly as before.
- Vercel refuses uploads over 4.5 MB, so the browser shrinks photos (to at most 1800 px, JPEG) before sending them.
- Never run `seed_demo` against the live database: it creates demo logins with known PINs.

## Settings

| Environment variable | Default | Meaning |
|---|---|---|
| `KIOSK_IDLE_SECONDS` | 120 | Kiosk goes to sleep and signs out after this much inactivity |
| `WEB_IDLE_SECONDS` | 1800 | Manager sessions sign out after this much inactivity |

## Keyboards

- **Physical keyboard:** typing digits anywhere on the kiosk sign-in fills the PIN. Backspace deletes and Enter signs in. Typing on a closed dropdown starts searching it.
- **On-screen keyboard:** the **Keyboard** button in the kiosk header turns it on or off, and each device remembers the choice. When it's on, tapping a text box opens a large touch keyboard and holds back the tablet's own keyboard. Number boxes keep their number pad.

## Install as a full-screen app

- **Chrome or Edge on a computer:** click **Install app** in the kiosk header, or the install icon at the right end of the address bar. The app opens full screen at the kiosk sign-in. Press **F11** or **Esc** to leave full screen.
- **Android tablet:** in Chrome, open **⋮ → Install app** (or **Add to Home screen**), then open it from the home-screen icon.
- **iPad:** in Safari, open **Share → Add to Home Screen**.
- Without installing, the **Full screen** button works in any tab. Browsers leave full screen when the page changes, so it switches back on with the first touch on each new page.
- Chrome only offers installation over HTTPS or on `localhost`. To install on tablets over the factory Wi-Fi, serve the app over HTTPS.

## Notes

- The camera preview for artwork and design references needs HTTPS or `localhost`. On plain HTTP over the LAN, the browser opens the device's own camera app instead.
- Icons: Microsoft Fluent Emoji (MIT), Tabler Icons (MIT), Icon Park and Streamline Kameleon via Iconify. All are stored in `static/erp/icons`, so the app works offline.
- Customer names and team members in `seed_demo` are fictional demo data. `seed_demo --reset` clears demo jobs, enquiries, invoices, payments and expenses. The demo business address, NTN and bank account numbers are placeholders. Replace them in Bank & billing setup before printing real invoices.
- The Urdu labels should be checked by a native speaker before rollout.
