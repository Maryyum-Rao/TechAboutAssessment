
import csv
import re
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

STATUSES = {"active", "cancelled", "suspended", "expired", "flagged"}

def parse_date(value, ambiguous_rule="DMY"):
    value = (value or "").strip()
    if not value:
        return None, "blank date"
    formats = [
        "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y",
        "%m/%d/%Y", "%m-%d-%Y",
    ]
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date(), None
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", value)
    if m:
        a, b, y = map(int, m.groups())
        if a <= 12 and b <= 12:
            try:
                return datetime(y, b, a).date(), "ambiguous date interpreted as DD/MM/YYYY"
            except ValueError:
                return None, "impossible date"
        fmt = "%d/%m/%Y" if a > 12 else "%m/%d/%Y"
        try:
            return datetime.strptime(value, fmt).date(), None
        except ValueError:
            return None, "impossible date"
    return None, "unrecognized date format"

def parse_money(value):
    raw = (value or "").strip()
    if not raw:
        return None, "blank amount"
    if re.search(r"\bUSD\b|\$", raw, re.I):
        return None, "non-PKR currency"
    negative = raw.startswith("-") or (raw.startswith("(") and raw.endswith(")"))
    s = re.sub(r"\b(?:PKR|Rs\.?)\b", "", raw, flags=re.I)
    s = s.replace(",", "").replace("(", "").replace(")", "").strip()
    if s.startswith("-"):
        s = s[1:].strip()
        negative = True
    try:
        amount = Decimal(s)
    except InvalidOperation:
        return None, "invalid amount"
    if negative:
        amount = -amount
    if amount < 0:
        return amount, "negative amount"
    return amount, None

def canonical_domain(value):
    raw = (value or "").strip()
    if not raw:
        return None, "blank domain"
    s = raw.lower().strip()
    s = re.sub(r"^https?://", "", s)
    s = s.split("/", 1)[0]
    s = s.rstrip(".")
    s = s.removeprefix("www.")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", s):
        return None, "invalid domain"
    if "." not in s or ".." in s:
        return None, "invalid domain"
    return s, ("domain canonicalized" if s != raw.lower().strip().split("://")[-1].split("/")[0].removeprefix("www.").rstrip(".") else None)

def valid_email(email):
    if not email:
        return False
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()))

def add_issue(issues, row, field, raw_value, problem, action):
    issues.append([row["record_id"], field, raw_value, problem, action])

def main(input_path):
    with open(input_path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    clean = []
    issues = []
    seen = {}

    for row in rows:
        original = dict(row)
        fatal = False
        flagged = False

        domain, domain_problem = canonical_domain(row.get("domain"))
        if domain_problem:
            add_issue(issues, row, "domain", row.get("domain",""), domain_problem,
                      "canonicalized" if domain else "row dropped")
        if not domain:
            fatal = True

        reg, reg_problem = parse_date(row.get("registered_on"))
        if reg_problem:
            add_issue(issues, row, "registered_on", row.get("registered_on",""), reg_problem,
                      "interpreted as DD/MM/YYYY" if reg else "row dropped")
            if not reg:
                fatal = True

        renew, renew_problem = parse_date(row.get("renews_on"))
        if renew_problem:
            add_issue(issues, row, "renews_on", row.get("renews_on",""), renew_problem,
                      "interpreted as DD/MM/YYYY" if renew else "row dropped")
            if not renew:
                fatal = True

        amount, amount_problem = parse_money(row.get("amount"))
        if amount_problem:
            action = "flagged for review" if amount_problem in {"blank amount", "negative amount"} else "row dropped"
            add_issue(issues, row, "amount", row.get("amount",""), amount_problem, action)
            if amount_problem == "non-PKR currency":
                fatal = True
            elif amount_problem == "blank amount":
                flagged = True
            elif amount_problem == "negative amount":
                flagged = True
        if amount is None and amount_problem not in {"blank amount", "non-PKR currency"}:
            fatal = True

        service = (row.get("service") or "").strip().lower()
        if not service:
            add_issue(issues, row, "service", row.get("service",""), "missing service", "row dropped")
            fatal = True

        try:
            cycle = int((row.get("billing_cycle_months") or "").strip())
            if cycle <= 0:
                raise ValueError
        except ValueError:
            add_issue(issues, row, "billing_cycle_months", row.get("billing_cycle_months",""),
                      "invalid billing cycle", "row dropped")
            fatal = True
            cycle = None

        status = (row.get("status") or "").strip().lower()
        if status not in STATUSES:
            add_issue(issues, row, "status", row.get("status",""), "unknown status", "set to flagged")
            status = "flagged"
            flagged = True

        email = (row.get("contact_email") or "").strip()
        if not valid_email(email):
            add_issue(issues, row, "contact_email", email, "missing or invalid email",
                      "retained with blank contact_email" if not email else "retained as flagged")
            if email:
                flagged = True
            email = "" if not valid_email(email) else email

        if fatal:
            # Still retain all discovered issues; nothing is silently lost.
            continue

        if flagged and status == "active":
            status = "flagged"

        key = (row["customer_id"].strip(), domain, service, reg.isoformat(), renew.isoformat())
        if key in seen:
            prior = seen[key]
            if amount is not None and prior["amount_pkr"] != str(amount):
                add_issue(issues, row, "amount", row.get("amount",""),
                          "duplicate record has conflicting amount",
                          f"merged into {prior['record_id']}; kept first amount {prior['amount_pkr']}")
            else:
                add_issue(issues, row, "record", row["record_id"],
                          "duplicate record",
                          f"merged into {prior['record_id']}")
            continue

        amount_out = "" if amount is None else str(amount.quantize(Decimal("0.01")).normalize())
        record = {
            "record_id": row["record_id"].strip(),
            "customer_id": row["customer_id"].strip(),
            "canonical domain": domain,
            "service": service,
            "billing_cycle_months": cycle,
            "amount_pkr": amount_out,
            "registered_on": reg.isoformat(),
            "renews_on": renew.isoformat(),
            "status": status,
            "contact_email": email,
        }
        seen[key] = record
        clean.append(record)

    out_fields = ["record_id","customer_id","canonical domain","service","billing_cycle_months",
                  "amount_pkr","registered_on","renews_on","status","contact_email"]
    with open("clean.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=out_fields)
        w.writeheader()
        w.writerows(clean)

    with open("issues.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["record_id","field","raw_value","problem","action_taken"])
        w.writerows(issues)

    dropped = len(rows) - len(clean)
    flagged = sum(1 for r in clean if r["status"] == "flagged")
    status_counts = {}
    for r in clean:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1

    print(f"Rows in: {len(rows)}")
    print(f"Kept: {len(clean)}")
    print(f"Dropped: {dropped}")
    print(f"Flagged: {flagged}")
    print("Totals by status:")
    for status, count in sorted(status_counts.items()):
        print(f"  {status}: {count}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "renewals_raw.csv")
