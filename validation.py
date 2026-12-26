from decimal import Decimal

TOLERANCE = Decimal("0.05")  # allows for small rounding differences
TAX_RATES = {"NGN": Decimal("0.075"), "GBP": Decimal("0.20")}  # usual VAT


def differs(a, b):
    return abs(a - b) > TOLERANCE


def validate_document(conn, document_id):
    vendor_id, number, day, currency, subtotal, tax, total = conn.execute(
        """SELECT vendor_id, invoice_number, document_date, currency,
                  subtotal, tax, total FROM documents WHERE id = %s""",
        (document_id,),
    ).fetchone()
    items = conn.execute(
        """SELECT description, quantity, unit_price, amount
           FROM line_items WHERE document_id = %s""",
        (document_id,),
    ).fetchall()
    problems = []

    # 1. Missing information
    required = {"vendor": vendor_id, "invoice/receipt number": number,
                "date": day, "currency": currency, "total": total}
    for name, value in required.items():
        if value is None or value == "":
            problems.append(f"Missing {name}")

    # 2. Line item maths
    for description, quantity, price, amount in items:
        if None not in (quantity, price, amount) and differs(quantity * price, amount):
            problems.append(f"Wrong line amount for {description}")

    amounts = [item[3] for item in items]
    if amounts and None not in amounts and subtotal is not None:
        if differs(sum(amounts), subtotal):
            problems.append(f"Items add up to {sum(amounts)}, but subtotal is {subtotal}")

    # 3. Total
    if None not in (subtotal, tax, total) and differs(subtotal + tax, total):
        problems.append(f"Total should be {subtotal + tax}, but document says {total}")

    # 4. Unusual tax
    rate = TAX_RATES.get(currency)
    if rate and subtotal is not None and tax:
        if abs(subtotal * rate - tax) > 1:
            problems.append(f"Tax {tax} is not the usual {rate * 100:.1f}%")

    # 5. Possible duplicate
    if vendor_id and number:
        match = conn.execute(
            """SELECT id FROM documents WHERE id <> %s AND vendor_id = %s
               AND lower(invoice_number) = lower(%s)""",
            (document_id, vendor_id, number),
        ).fetchone()
        if match:
            problems.append(f"Possible duplicate of document {match[0]}")

    conn.execute(
        "DELETE FROM flags WHERE document_id = %s AND flag_type = 'rule'",
        (document_id,),
    )
    for message in problems:
        conn.execute(
            "INSERT INTO flags (document_id, flag_type, message) "
            "VALUES (%s, 'rule', %s)",
            (document_id, message),
        )
    return problems