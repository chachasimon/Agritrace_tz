### Agritrace Tz

agritrace it is the system for farmers management

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch main
bench install-app agritrace_tz
```

### Farmer portal

The My Farms page lists Farm records linked to the signed-in Farmer that the
user is permitted to read. Farm details and filters are available on the page;
accounts without a linked Farmer cannot access it.
Crop Planning similarly lists accessible Crop Cycles linked to that Farmer,
including recorded planting and harvest dates. Its farm and status filters
apply to the displayed cycles; it does not calculate yields or milestones.
Operations lists accessible Agricultural Activities and Farm Worker Assignments
for the linked Farmer. For eligible Daily workers, completed tasks can be
reviewed and approved by date through the existing attendance workflow.
Assignments alone do not establish attendance or payroll payment.
Financials lists accessible Farm Income and Farm Expense records for the linked
Farmer. These operational records do not establish accounting profit or payment.
They have no currency field, so the page does not assign a currency or add
their amounts into totals.
Inventory lists accessible non-group warehouses with matching Farm and Farmer
ownership. Current Bin quantities appear only with Bin read permission and for
accessible Items; missing bins are not treated as zero. Quantities are actual
stock, not projected availability or a low-stock assessment.
Reports summarizes accessible records for the linked Farmer with an optional
date range: Crop Cycles by planting date and status, submitted Harvest Records
by harvest date, farm, crop cycle and unit, and income and expense record
counts by their recorded dates. Harvest totals are omitted when the farm, crop
cycle, quantity or unit is missing. Financial amounts are not aggregated.
Missing read permissions are shown as unavailable; the portal does not grant
Desk report permissions.

### Reporting

The AgriTrace Crop Production Report includes submitted Harvest Records only.
Quantities are shown by grade and UOM; the harvest-wide total appears once per
record and includes all grades, even when a grade filter is selected. Farm
Performance date filters apply to the Crop Cycle planting date.

AgriTrace Harvest Analysis groups harvested quantities by crop cycle, harvest,
grade or harvest month. AgriTrace Harvest Invoice Trace shows net submitted
invoiced quantities linked to each harvest, including returns. Its date filters
apply to harvest dates, not invoice dates; invoiced quantities are not stock
availability. Neither report assumes plot size is verified cultivated area.
AgriTrace Crop Yield uses the optional measured area and unit recorded on each
Crop Cycle. Yield remains unknown until both are entered; harvest date filters
restrict the numerator but do not change the full-cycle area denominator.
The Monthly Ledger Income and Expenses chart uses the Farm Ledger Allocation
rules and the selected company's currency. Farm-filtered figures omit
unallocated entries and are not necessarily complete farm profitability.
AgriTrace Farm Profitability groups the same mapped ledger amounts by Farm and
shows their difference as a partial mapped surplus, not total profitability.
Unallocated ledger entries are separate and are omitted by Farm/Farmer filters.
AgriTrace Farm Receivables and Farm Payables use ERPNext Payment Ledger balances
as of the report date for accessible submitted invoices with verified Farm and
Farmer links. Payments and journal settlements are separate from credit/debit
notes. Unallocated advances, non-invoice balances and invoices without verified
ownership are excluded, so these are not necessarily full company balances.
AgriTrace Procurement Expenditure shows separate submitted order, receipt,
invoice-line and invoice-settlement rows. Order and receipt quantities are not
expenses; invoice line net excludes taxes and stock purchases may be capitalized.
Settlement is shown once per invoice, never allocated to individual items.
The Farm Worker Payment Register uses each worker's current Farm for Salary
Slip rows and includes a full salary period when it overlaps the date filter.
Its totals are separated by source Company's currency; historical records with
unverified currency are excluded from currency totals.
Worker Payment Summary groups submitted HRMS Salary Slips by worker and known
currency for Daily, Weekly and Monthly payroll. Payroll adjustments already
included in a slip are not counted again. The outstanding-only filter retains
unknown balances. The worker amounts-owed chart uses the same payroll-only data
and one currency at a time; it is not a chart of settled payments. Salary Slip
and Journal Entry read permissions and access to the underlying records are
required. Slips without a Payroll Entry have unknown payment balances.
The settlement calculation examines Payroll Entry-linked Journal Entries; it
does not establish settlement through Employee Payment Entries. If any
submitted Employee Payment Entry exists for the same employee and company,
the slip's settlement is marked unknown rather than assuming it is unpaid or
attributing an unrelated payment.
AgriTrace Worker Payroll Detail lists individual submitted Salary Slips and
their known settlement amounts. A worker's current Farm is context only; it is
not historical Farm or agricultural-activity payroll cost attribution.
Worker Costs by Farm shows partial recognized expense from accrual Journal
Entries linked to submitted HRMS Salary Slips and verified Farm Cost Center
mappings. A whole journal is excluded if any linked slip is outside the
accessible selected worker cohort. Slips with no accrual journal and separate
employer-contribution journals are excluded. Payroll periods overlap the date
filter, while the GL uses posting dates. These journal totals can combine
employees and cannot establish individual payments or net salary.
Worker Costs by Activity shows submitted activity-worker rows and recorded
hours; payroll amounts remain unknown because those records do not establish
an HRMS payroll allocation. The operational activity wage is not payroll cost.
Farm Inventory Valuation can filter agricultural inputs, harvested produce,
other items, and unclassified items using the current classification explicitly
set on each exact Item Group. Classifications do not inherit from parent groups;
existing groups remain blank until configured, and inaccessible groups are
marked unavailable. Changing a group or its classification also changes
historical report views.
The Inventory Value by Farm chart uses the same stock-balance and classification
rules, in the selected Company's currency as of the selected date.
The Agricultural Input Stock chart includes only groups explicitly classified
as inputs and keeps stock units separate; unclassified items are excluded.
Budget utilization requires the budget's Accounting Company, submitted
category-to-account mappings, and submitted Farm Cost Center mappings.
Crop-cycle budgets additionally require Cost Centers dedicated to that cycle.
The report uses full periods for budgets overlapping the date filter, excludes
unmatched or ambiguous amounts, and labels mapped actuals as partial. Existing
budgets and mappings are not automatically populated, and changing their data
can change historical results. The corresponding chart shows only known mapped
percentages and omits unknown categories rather than treating them as zero.

The existing Farm Financial Performance Report is an operational summary of
Farm Income and Farm Expense records, which may not have accounting links.
The separate AgriTrace Invoice Ledger Summary uses income and expense GL
entries from submitted Sales and Purchase Invoices, in the selected company's
currency. It excludes other vouchers, including payroll and standalone Journal
Entries, and must not be interpreted as total farm profit.

Farm Cost Center Mappings assign one non-group Cost Center to a Farm for an
inclusive effective-date range. Only submitted mappings are used, and
overlapping submitted mappings for the same Cost Center are rejected. An
Accounts Manager must verify and submit mappings; creating or cancelling a
mapping does not change accounting entries. AgriTrace Farm Ledger Allocation
uses these mappings for accessible submitted income and expense GL entries.
Unmapped or conflicting ownership remains unallocated; Payment Entries and
Period Closing Vouchers are excluded. A mapping attests that the Cost Center
is dedicated to that Farm for the whole period. Shared costs must be split
through documented accounting entries or remain unallocated. The report is
not necessarily complete farm profitability.

The Farm Worker Payment Register does not distribute a shared payroll payment
across individual salary slips without an unambiguous attribution. Affected
paid and outstanding amounts are shown as unknown, and the corresponding
summary totals are marked incomplete.
The former Per Task settlement route is disabled, including new task invoices,
linked Payment Entries and linked Journal Entries. Historical accounting
records remain available. Existing task balances must be reconciled before a
legacy worker can be changed to Daily, Weekly or Monthly payroll; removing a
work record does not establish that any associated obligation was paid.
AgriTrace Worker Assignments lists existing assignments; its date filters apply
to assignment start dates and do not imply attendance or payroll costs.
AgriTrace Worker Attendance lists accessible submitted HRMS Attendance records.
Its Farmer and Farm filters use the worker's current links, not a historical
location of work. Missing Attendance records are not treated as absences.
The Attendance Trends chart counts recorded statuses by month under the same
permissions and limitations.

AgriTrace Farm Inventory Valuation uses ERPNext Stock Balance as of the selected
date for accessible, consistently owned farm warehouses. It includes all stock
items by default. Warehouses without valid Farmer and Farm links are excluded.
Farm Stock Movement reuses ERPNext Stock Ledger and shows accessible voucher
movements in owned warehouses. Warehouse transfers are separate movements and
are not automatically classified as input consumption.
AgriTrace Low Stock uses ERPNext Stock Projected Qty and the exact warehouse's
reorder settings. It separately identifies missing or zero settings, covers
existing bins only, and does not assess group-warehouse reorder rules. It shows
zero actual stock separately from projected shortage, including on-order and
reserved quantities.
Input Consumption shows only submitted Material Issues linked in both
directions to submitted Agricultural Activities, for Item Groups classified as
agricultural inputs. It reports recorded issuance, not complete or net
consumption; unlinked issues, unclassified items, and returns are excluded.
Input Issuance Trends groups those same recorded issues by month, item and UOM.

The AgriTrace Reports workspace includes harvest-by-crop, monthly harvest
trends and harvest-grade charts. They group quantities by UOM rather than
combining incompatible units; the latter two are restricted to managers.
Productivity and crop-cycle charts use measured Crop Cycle area and require
one crop and one yield unit; farm yield is total quantity divided by total
measured area. Date-filtered harvests use the full recorded area. Monthly
sales, expense distribution, mapped Farm surplus, mapped payroll accrual,
known outstanding payroll, and current low-stock indicators use their
corresponding reports and permissions. Low-stock zero-actual counts overlap
the reorder status categories, and unknown payroll balances are omitted.
Its count cards show Farmers, active Farms, and Crop Cycles currently marked Planted, Growing
or Harvesting, subject to the viewer's document permissions. The harvested
production card sums submitted harvest-detail quantities year to date and
displays unavailable when UOMs differ or are missing; an optional UOM filter
selects one unit. The farm-linked sales revenue card sums accessible,
non-cancelled income GL entries for submitted Sales Invoices with verified
Farm/Farmer ownership, year to date. The mapped expenses card sums accessible
expense GL entries assigned through verified Farm Cost Center mappings, year
to date. Both financial measures are partial, not company totals. The
receivables and payables cards sum the farm-linked invoice balances described
above as of today, including credits and excluding unallocated advances;
missing ledger balances are unavailable, not zero. Financial cards use the
viewer’s default Company only when its currency is TZS and require underlying
document permissions; the server methods accept Company and date filters.
For reporting, AgriTrace Managers without the System Manager role must have
explicit Farm User Permissions applying to all DocTypes. With one authorized
Farm it is selected automatically; with several, a Farm must be selected.
Reports and cards still require their underlying document permissions. Farm
selection limits reporting only; it does not change general DocType permissions.
New report and dashboard definitions require site registration before they
appear; an administrator may register them using Frappe's standard document
mechanisms without rerunning migration. Review
report and source DocType permissions for Farmer and AgriTrace Manager before
granting access; the site-specific legacy dashboard and its operational cards
are not replaced by these definitions.

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/agritrace_tz
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade
### CI

This app can use GitHub Actions for CI. The following workflows are configured:

- CI: Installs this app and runs unit tests on every push to `develop` branch.
- Linters: Runs [Frappe Semgrep Rules](https://github.com/frappe/semgrep-rules) and [pip-audit](https://pypi.org/project/pip-audit/) on every pull request.


### License

mit
