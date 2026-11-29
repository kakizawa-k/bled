"""Read cell coordinates from the literal table produced by the XSLT source."""


def native(stylesheet, coordinates):
    from lxml import etree
    transform = etree.XSLT(etree.fromstring(stylesheet.encode()), access_control=etree.XSLTAccessControl.DENY_ALL)
    root = transform(etree.Element("input")).getroot()
    if root.tag != "table":
        raise ValueError("expected the native stylesheet to produce a table")
    rows = root.findall("tr")
    out = []
    for row, column in coordinates:
        cells = rows[row].findall("td") if row < len(rows) else []
        cell = cells[column] if column < len(cells) else None
        out.append(None if cell is None else [int(cell.get("colspan")), "".join(cell.itertext())])
    return out
