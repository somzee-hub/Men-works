![Ochre](static/src/img/ochre-logo.png)

# MEP Projects by Ochre: Men At Work Engineers demo (Odoo 20)

Module `ochre_menatwork`, version 20.0.1.0.0, licence OPL-1, author Ochre Tech and Marketing Pvt Ltd (ochre.digital).

## 1. What it is

A one-shot Odoo 20 demo built for Men At Work Engineers (I) Pvt. Ltd., Jaipur (menatworkindia.in), a turnkey MEP contractor doing electrical (HT up to 33 kV, transformers, DG, LT panels), HVAC (chillers, VRV, ducting), fire safety, plumbing with STP, low voltage (CCTV, access, PA, data) and IBMS for hotels, hospitals, schools, factories, residential and commercial buildings.

It runs the whole contractor cycle on one record, the MEP Project: enquiry and quick estimate, BOQ quotation with a margin floor, work order, mobilisation advance and bank guarantee, shop drawings and make approvals, site readiness, long-lead purchase, site log and hindrances, RA bills with client certification, GST invoice, retention, testing and commissioning, Fire NOC and CEIG, handover, defect liability, installed assets, service tickets and AMC.

Reusable for any MEP, electrical, HVAC or fire contractor in India. Client names, users and data live only in the demo loader.

It depends only on Community apps (CRM, Sales, Purchase, Inventory, Invoicing, Project, Timesheets, Employees, Indian accounting), so the same zip installs on Community and Enterprise.

## 2. The two questions the demo answers

1. Where is every project, and what is stopping it?
2. Where is our money stuck?

Every screen in the run sheet serves one of these.

## 3. Pain points mapped

| Pain in an MEP contracting business | Where it lives |
|---|---|
| Quotes go out below cost to win the job | BOQ quotation: margin worked out from cost rates; below the floor (15%) it cannot be confirmed without Director approval and a written reason; revisions R1, R2 counted |
| Work starts before the mobilisation advance comes in | Gate out of Mobilisation: advance received in full and advance BG with the client |
| Drawings sit with the consultant for weeks | Drawings and submittals register with revision and days with consultant; late after 14 days; gate before Execution |
| Site front not ready, team sits idle, visits wasted | Site readiness checklist, hindrance register with idle cost, one-click site readiness letter to the client |
| Chiller, DG, transformer ordered late | Long-lead flags on materials; gate before Execution; late materials on the Control Room |
| RA bills prepared but not sent, or stuck for certification | RA bill flow: Draft, Checked (by another person), With client, Certified (client cuts recorded), Invoiced, Paid; ageing on every stage |
| Billed quantity runs past BOQ without a variation | Tolerance check (5%); bill cannot be checked until the Director approves the variation |
| Retention and TDS never followed up | Retention, TDS and advance recovery worked out on every bill; retention held by client shown per project |
| Bank guarantees lapse or are never taken back | BG register with expiry; expiring in 30 days on the Control Room; project cannot close with a BG out |
| Handover without tests, NOC or as-builts | Testing gate with readings against limits (earth, IR, hydro, flow, temperature); Fire NOC and CEIG gate with no override; handover documents gate |
| Site expenses and cash advances out of control | Site expenses with photo, approval by Projects Head, above ₹25,000 by a Director, never by the person who raised it |
| Purchase approvals by phone | PO above ₹5 L needs the Purchase Head, above ₹25 L a Director; the person who raised it cannot approve it |
| AMC and refills missed after handover | Installed asset register made at handover, warranty end, refill and service dates, daily job opens tickets and AMC renewal opportunities |
| Owner has no single view | MEP Control Room |

Process line: Enquiry, BOQ quotation, Work Order, Mobilisation, Drawings and Approvals, Execution, Testing and Commissioning, Statutory Approvals, Handover, Defect Liability, Closed, then Service and AMC.

## 4. Access levels and users

| Level | Who | What |
|---|---|---|
| L1 | `ochre` (Ochre Admin) | Odoo Settings and user management. Never given to the customer. |
| L2 | Director | Every department, approvals, gate overrides (not statutory), Give Access, Settings, Demo Data. No Odoo admin rights. |
| L3 | Department heads | Their department in full, approvals in their department |
| L4 | Executives | Their work; site engineers see only their own projects (enforced on the server) |
| Support | View only | Reads every MEP record, cannot change anything. For IT, auditors, Ochre support. |

Password for every user: `1234`.

| Login | Name | Role | Level |
|---|---|---|---|
| ochre | Ochre Admin | Odoo administrator | L1 |
| ravi | Ravi Kumawat | Director | L2 |
| ganpat | Ganpat Choudhary | Director | L2 |
| mahesh | Mahesh Sharma | Sales Head | L3 |
| ankit | Ankit Jain | Sales Executive | L4 |
| pooja | Pooja Agarwal | Sales Executive | L4 |
| vikas | Vikas Saini | Design Head | L3 |
| neha | Neha Mathur | Draughtsman | L4 |
| suresh | Suresh Choudhary | Projects Head | L3 |
| rohit | Rohit Meena | Site Engineer (own projects) | L4 |
| deepak | Deepak Yadav | Site Engineer (own projects) | L4 |
| arjun | Arjun Rathore | Site Engineer (own projects) | L4 |
| manoj | Manoj Khandelwal | Purchase Head | L3 |
| kapil | Kapil Soni | Purchase Executive | L4 |
| rajesh | Rajesh Gupta | Accounts Head | L3 |
| priya | Priya Sharma | Billing Engineer | L4 |
| sunita | Sunita Jangid | Accounts Executive | L4 |
| naveen | Naveen Bhati | Service Head | L3 |
| sandeep | Sandeep Gurjar | Service Engineer | L4 |
| kavita | Kavita Rathi | HR and Admin (no MEP role) | |
| lokesh | Lokesh Tak | Support, view only | |

Licensed users in the demo: 20 internal users for the customer, plus the Ochre admin. Electricians, technicians and plumbers (7 employees) are employees only, with no login. Director names are taken from the public website; every email is on example.com.

Give Access (Configuration, Give Access): the Director picks an existing or new user, one role from the list, and sees what that role covers before applying. Directors and the Ochre admin cannot be changed from this screen. Users and roles lists every user with a Change access button.

## 5. Install

1. Create the database with country India, or set the company country to India before Accounting installs, so the Indian chart and GST taxes load.
2. Odoo.sh: add the module folder to the repository and build with `-i ochre_menatwork` on a fresh build.
3. Self-hosted: copy `ochre_menatwork` into the addons path, restart, then `odoo-bin -c odoo.conf -d <db> -i ochre_menatwork --stop-after-init`.
4. Odoo Online cannot install a module with Python code. Use Odoo.sh or a self-hosted server for this demo.

Install renames `admin` to `ochre` with password `1234`, sets English (India) on every user, sets purchase double validation at ₹5 L and loads the demo year.

## 6. Dummy identity, no outgoing mail

The company name and town are the prospect's. The address line, email, phone and GSTIN are placeholders. Every user, customer and vendor email is on example.com, phones are `+91 00000` numbers, GSTINs carry a valid check digit with the right state code but belong to no one. All users receive notifications in Odoo only. Queued mail from the install is deleted. Customers, vendors and consultants are invented but regionally real (Jaipur, Udaipur, Jodhpur, Kota, Bhilwara, Ahmedabad, Delhi, Gurugram).

## 7. Demo data

Configuration, Demo Data (Director and Ochre admin):

- Load: builds the year below in about 45 seconds.
- Reload: removes and loads again, dated from today. Use it the evening before or the morning of the demo, so ageing and due dates read true.
- Remove: deletes every record the demo created: clients, vendors, enquiries, quotations, projects and all their lines, purchase orders and receipts, RA bills, invoices, receipts, guarantees, assets, tickets and AMCs. Users, employees, company, products, services, checklist templates and settings stay, so the database is ready for real data. Stock goes back to zero.

The year holds 12 projects worth ₹63.6 Cr (₹56 Cr live order book), 78 purchase orders, 33 RA bills, 30 tax invoices, 37 receipts, 19 bank guarantees, 28 installed assets, 6 service tickets, 2 AMCs and 6 open enquiries worth ₹12 Cr.

| Project | Client | Stage | Shows |
|---|---|---|---|
| MW/001 Thar Infotech Park | Thar Infotech Park | Work Order | New order, no site engineer: blocked |
| MW/002 Ranakpur Hills Resort | Ranakpur Hills Resorts | Mobilisation | Advance ₹44 L not received in 21 days, BG already given |
| MW/003 Arogya Hospital | Arogya Multispeciality | Drawings | HVAC drawing 23 days with consultant, fire drawing back with comments, transformer and HT panel not ordered |
| MW/004 Vidyasthali School | Vidyasthali Education Society | Drawings | Civil front not ready, ₹38,000 idle labour, readiness letter |
| MW/005 Sawai Heritage Hotel | Sawai Heritage Hotels | Execution | RA-02 unpaid 74 days, RA-03 with client 25 days, chiller late, margin down from 23.6% to 12.9% |
| MW/006 Mewar Weaving Mills | Mewar Weaving Mills | Execution, 12 days late | Critical hindrance (HT shutdown), RA-05 cable 12% over BOQ waiting variation approval |
| MW/007 Neemrana Components | Neemrana Precision | Testing | Earth pit 2 at 2.4 ohm, test failed |
| MW/008 Desert Rose Mall | Desert Rose Realty | Statutory, 5 days late | Fire NOC applied 34 days ago; no override |
| MW/009 Amber Greens | Amber Greens Developers | Handover | As-builts and operator training pending, final bill unpaid |
| MW/010 Chambal Knowledge Park | Chambal Knowledge Park Trust | Defect liability | DLP ends in 28 days, retention ₹27 L held, PBG expiring in 22 days, warranty ending on 18 assets, AMC offer |
| MW/011 Nagaur Cement Works | Nagaur Minerals and Cement | Closed | Retention released, BGs returned, AMC running and due for renewal, DG breakdown past SLA |
| MW/012 Shekhawati Medical College | Shekhawati Medical Education Trust | Execution | RA-02 certified not invoiced, expenses and labour PO waiting approval |

Waiting for the presenter (each usable once; the list also shows on the Demo Data screen):

1. ravi: Kishangarh quotation at 13.3% margin. Approve, then confirm: the project opens.
2. priya: Sawai RA-03, Client certified, then Raise tax invoice. sunita: record receipt of RA-02. Cash blocked moves on the Control Room.
3. ravi then rajesh: Mewar RA-05, Approve variation, then Check. priya cannot check her own bill.
4. rohit: Neemrana earth pit, enter 0.8 and move to Statutory.
5. ravi: Desert Rose, try the Director override. Refused: Fire NOC has no override.
6. suresh: approve the ₹18,500 site expense at Shekhawati; the ₹42,000 one needs a Director.
7. manoj: approve the labour PO at Shekhawati; kapil cannot approve his own.
8. sandeep: Nagaur DG breakdown past SLA, write the resolution, Resolved, print the service report.

Written into the history:

- Shekhawati Cables and Wires has the lowest cable rate, and every cable delivery came about two weeks after the other vendors.
- Studio Vastu takes about 23 days to approve drawings against a 14 day turnaround.
- Desert Rose Realty pays RA bills about 50 days after invoice.
- Mewar Weaving Mills cuts every RA certificate by 4 to 6 percent.
- Coolair raised the chiller price 30% and has missed its dispatch date at Sawai; labour rates there were revised after the interior redesign.

## 8. MEP Control Room

Client action under MEP Projects, Control Room. Rows: Sales and estimation, Execution, Cash blocked, Service and AMC, then projects by stage and a list of live projects worst first with what is stopping each one. Every tile opens the records behind it. Cash tiles show only to Directors, Accounts and the Projects Head. Gate overrides are counted. Amounts in lakh and crore.

## 9. Settings worth knowing

Configuration, Settings (Director). Stored as system parameters `ochre_menatwork.*`.

| Setting | Default |
|---|---|
| Margin floor on quotations | 15% |
| Mobilisation advance | 10% |
| Retention on RA bills | 5% |
| TDS deducted by client | 2% |
| BOQ quantity tolerance before variation | 5% |
| Work certified before testing starts | 95% of contract |
| Drawing approval turnaround | 14 days |
| PO needs Purchase Head approval above | ₹5,00,000 (Odoo double validation) |
| PO needs Director approval above | ₹25,00,000 |
| Site expense needs Director above | ₹25,000 |
| Installation labour share of budget | 20% |
| Earth resistance limit | 1 ohm |
| Insulation resistance minimum | 1 megaohm |
| SLA critical / high / normal | 4 / 24 / 72 hours |
| Open preventive ticket before due | 15 days |
| Open AMC renewal before end | 60 days |

Budget rates per sq ft for the quick estimate sit on each service (Configuration, Services and budget rates). Checklist and test templates, with their limits, are editable.

## 10. How the figures are worked out

- Quick estimate on an enquiry: built-up area x budget rate per sq ft for each service in scope.
- Quick BOQ: each product carries a quantity per 1,000 sq ft; the quotation is built from the area and refined by the estimator.
- Quotation margin: (price before GST minus quantity x cost rate) / price.
- RA bill: work done this bill = quantity this bill x BOQ rate. After certification: GST 18% added; retention, TDS and advance recovery deducted at the project percentages; net payable is what the client should pay.
- Advance recovery: the advance percentage of each certified bill.
- Forecast margin: (contract value minus forecast cost) / contract value, where forecast cost = confirmed POs + approved site expenses + materials not yet on a confirmed PO + labour budget not yet ordered.
- Testing: earth and temperature pass at or below the limit; IR, hydro and flow pass at or above it.

Values to confirm with Men At Work:

1. Real margin floor, advance, retention and TDS terms by client type.
2. Purchase and expense approval limits.
3. Cost and selling rates per BOQ item; the demo rates are indicative.
4. Earth and IR limits by installation, and the hydro test pressures per system.
5. Whether Fire NOC and CEIG are their responsibility on every job.
6. Warranty and service intervals per equipment type.
7. Whether retention is released against a BG, and the DLP length.
8. How labour subcontractors are paid (lump sum, per measurement, per day).

## 11. Demo run sheet (about 45 minutes)

Use two browsers: one as `ravi` (Director), one switching between the other logins.

1. (ravi, 4 min) Control Room. Read the two questions. Point at Stuck at a gate, Past planned completion, Cash blocked. Click the projects by stage strip.
2. (ankit, then ravi, 6 min) Sales, Enquiries: Kishangarh with area and scope, quick estimate. Open the quotation: margin 13.3%, red banner. ankit tries Confirm: refused. ravi approves the margin, ankit confirms: a new MEP project opens with its BOQ, checklists, tasks and materials.
3. (suresh, 5 min) Projects kanban. Thar: Move to next stage, refused (no site engineer). Assign arjun, move. Ranakpur: advance not received. Vidyasthali: Site readiness letter PDF with idle cost.
4. (neha, vikas, kapil, 6 min) Arogya: drawings register, days with consultant. neha cannot record an approval, vikas can. Gate shows the transformer not ordered; kapil raises the RFQ from the Materials tab in one click.
5. (priya, rajesh, ravi, sunita, 8 min) Mewar RA-05: variation banner; priya cannot check, rajesh cannot check until ravi approves the variation. Sawai RA-03: Client certified, Raise tax invoice (GST invoice opens). sunita records RA-02 receipt. Back on the Control Room as ravi: Cash blocked has moved.
6. (rohit, ravi, 5 min) Neemrana: test certificate with the failed earth pit, enter 0.8, move to Statutory. Desert Rose: ravi tries the Director override, refused. Print the test certificate.
7. (suresh, manoj, kapil, 4 min) Shekhawati: approve the ₹18,500 expense; the ₹42,000 one needs ravi. Labour PO: kapil cannot approve his own, manoj approves.
8. (naveen, sandeep, 4 min) Service: Nagaur DG breakdown past SLA, resolve, service report. Installed assets with refill dates, AMC renewal opportunity created by the daily job, Chambal warranty ending and AMC offer.
9. (ravi, 3 min) Give Access: make kavita Support view only and show the preview. Close on the Control Room: every project and every rupee stuck, on one screen.

## 12. Tested

Odoo 20.0 Community, source of 3 Dec 2026, Python 3.13, PostgreSQL 16.

- Fresh install with Indian chart: no errors or warnings from the module.
- 77 role checks as the real users (margin floor, own-project scope, every gate both ways, maker and checker on RA bills, POs and expenses, variation, receipts only by Accounts, no override on Fire NOC, Director override with reason, support view only, Give Access, cockpit money hidden from executives, no customer user with admin rights, no queued mail): all pass.
- Six PDF reports render: offer, RA bill abstract, test certificate, handover certificate, site readiness letter, service report.
- Remove, Load and Reload as the Director: every demo record and stock move goes, counts identical after reload.
- Browser sweep of every MEP menu and first record as Director, Ochre admin, Projects Head, site engineer, sales, design, purchase, billing, service and support: no errors on the menus each role sees. Control Room and client tracking page checked at phone width.

Not tested: Enterprise and Odoo.sh builds, multi-company, real mail server and devices. The test box had no internet (one harmless VAT check note) and an unpatched wkhtmltopdf, so reports show no company header and footer there.

## 13. Checklist before a client demo

1. Staging database on the edition the client will buy, with Indian accounting.
2. Install the module and check the log.
3. Upload the client's logo on the company.
4. Reload demo data the evening before or the morning of the demo.
5. Copy the database and rehearse on the copy.
6. Open the Control Room and print one report to check the header.
7. Two browsers, logged in as ravi and as the next user in the run sheet.

## 14. On Enterprise

The module feeds the Enterprise apps without depending on them: Planning and Field Service for site and service crews from tickets and AMC visits, Documents for drawings, Sign for work orders, completion and service reports, Quality for test checklists, Barcode for site receipts, Helpdesk if the service desk grows, Accounting reports for project P&L, and Payroll for the field crew already set up as employees.

## 15. Not in this version

- Subcontractor measurement bills against work orders (labour is a PO today).
- Material issue from main store to site stores with site stock.
- Client portal login (a read-only tracking link per project is included).
- TDS and advance adjustment entries are passed in Accounting; the module works them out on each bill.
- Mobile site app with photo and location capture.

Made by Ochre Digital, ochre.digital.
