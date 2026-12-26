import csv
import io
from datetime import date
from html import escape

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, Response


def month_range(month):
    """Turn '2026-12' into the first day of that month and of the next one."""
    try:
        start = date.fromisoformat((month or date.today().strftime("%Y-%m")) + "-01")
        end = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    except ValueError:
        raise HTTPException(400, "Month must look like 2026-12")
    return start, end


def table(title, rows):
    if not rows:
        return ""
    body = "".join(
        f"<tr><td>{escape(str(name))}</td><td>{escape(str(currency))}</td>"
        f"<td>{count}</td><td>{total:,.2f}</td></tr>"
        for name, currency, count, total in rows
    )
    return (f"<h2>{title}</h2><table><tr><th>Name</th><th>Currency</th>"
            f"<th>Documents</th><th>Total</th></tr>{body}</table>")


def safe(value):
    """Stop spreadsheet programs from running text as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def create_summary_router(get_connection):
    router = APIRouter()

    # Only approved documents count. {group} is one of our own fixed strings.
    query = """SELECT {group}, COALESCE(d.currency, 'Unknown'), count(*),
               COALESCE(sum(d.total), 0)
               FROM documents d LEFT JOIN vendors v ON v.id = d.vendor_id
               WHERE d.status = 'approved'
               AND d.document_date >= %s AND d.document_date < %s
               GROUP BY 1, 2 ORDER BY 2, 4 DESC"""

    @router.get("/summary", response_class=HTMLResponse)
    def summary_page(month: str | None = None):
        start, end = month_range(month)
        with get_connection() as conn:
            def rows(group):
                return conn.execute(query.format(group=group), (start, end)).fetchall()

            totals = rows("'All expenses'")
            categories = rows("COALESCE(d.category, 'Other')")
            vendors = rows("COALESCE(v.name, 'Unknown')")

        chosen = start.strftime("%Y-%m")
        content = (table("Total", totals) + table("By category", categories)
                   + table("By vendor", vendors))
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Expense summary</title><style>
body{{font:15px "Segoe UI",sans-serif;max-width:760px;margin:24px auto;padding:0 16px}}
table{{width:100%;border-collapse:collapse}}
th,td{{text-align:left;padding:8px;border-bottom:1px solid #ccd5d1}}
th:last-child,td:last-child{{text-align:right}}
a{{color:#153f35}}</style></head><body>
<h1>Expense summary for {start.strftime("%B %Y")}</h1>
<form><label>Month <input type="month" name="month" value="{chosen}"></label>
<button>Show</button></form>
<p><a href="/summary.csv?month={chosen}">Download CSV</a> |
<a href="/review">Back to review</a></p>
{content or "<p>No approved documents are dated in this month.</p>"}
</body></html>"""

    @router.get("/summary.csv")
    def summary_csv(month: str | None = None):
        start, end = month_range(month)
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT d.document_date, v.name, d.invoice_number, d.category,
                   d.currency, d.subtotal, d.tax, d.total,
                   (SELECT count(*) FROM flags f WHERE f.document_id = d.id)
                   FROM documents d LEFT JOIN vendors v ON v.id = d.vendor_id
                   WHERE d.status = 'approved'
                   AND d.document_date >= %s AND d.document_date < %s
                   ORDER BY d.document_date, d.id""",
                (start, end),
            ).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Date", "Vendor", "Number", "Category", "Currency",
                         "Subtotal", "Tax", "Total", "Open problems"])
        writer.writerows([safe(value) for value in row] for row in rows)
        return Response(
            output.getvalue().encode("utf-8-sig"),
            media_type="text/csv",
            headers={"Content-Disposition":
                     f'attachment; filename="expenses-{start:%Y-%m}.csv"'},
        )

    return router
