"""HTML preview for e-İrsaliye (``DespatchAdvice``) and İrsaliye Yanıtı (``ReceiptAdvice``).

Like :mod:`efatura_ubl_tr.preview` this renderer is written from scratch for this project
and does **not** use GİB's ``irsaliye.xslt`` / ``irsaliyeyaniti.xslt``. It reads the XML
itself (so it works for documents not built with this library) and produces a developer
preview, not the official representation (no QR code, no signature information).
"""

from __future__ import annotations

import re
from decimal import Decimal

from lxml import etree

from .codes import UNIT_CODES
from .despatch import DespatchAdvice, ReceiptAdvice
from .preview import _CSS, _X, _dec, _e, _num, _party_html

__all__ = [
    "render_despatch_html",
    "render_despatch_root",
    "render_receipt_html",
    "render_receipt_root",
]

_PROFILE_LABELS = {"TEMELIRSALIYE": "Temel İrsaliye"}
_TYPE_LABELS = {"SEVK": "Sevk", "MATBUDAN": "Matbudan"}
_PLATE = re.compile(r"(\d{2})([A-Z]+)(\d+)")


def _date(text: str | None) -> str:
    if not text or len(text) < 10:
        return text or ""
    return f"{text[8:10]}.{text[5:7]}.{text[0:4]}"


def _plate(text: str | None, scheme: str | None) -> str:
    """``34ABC123`` -> ``34 ABC 123`` for Turkish plates; other values unchanged."""
    if not text:
        return ""
    match = _PLATE.fullmatch(text)
    if match and scheme in (None, "PLAKA", "DORSE", "DORSEPLAKA"):
        return " ".join(match.groups())
    return text


def _quantity(el: _X | None) -> str:
    if el is None or not (el.el.text or "").strip():
        return ""
    unit = el.el.get("unitCode", "")
    return f"{_num(_dec(el.el.text), None)} {_e(UNIT_CODES.get(unit, unit))}".strip()


def _info_table(rows: list[tuple[str, str]]) -> str:
    return "\n".join(f"<tr><th>{_e(k)}</th><td>{_e(v)}</td></tr>" for k, v in rows if v)


def _definition_box(heading: str, rows: list[tuple[str, str]]) -> str:
    """A box with a definition list; values are already HTML-escaped."""
    items = "".join(f"<dt>{_e(k)}</dt><dd>{v}</dd>" for k, v in rows if v)
    if not items:
        return ""
    return f'<section class="box"><h3>{_e(heading)}</h3><dl>{items}</dl></section>'


def _address_text(addr: _X | None) -> str:
    if addr is None:
        return ""
    first = " ".join(
        x
        for x in (
            addr.text("cbc:BuildingName"),
            addr.text("cbc:District"),
            addr.text("cbc:StreetName"),
            f"No: {addr.text('cbc:BuildingNumber')}" if addr.text("cbc:BuildingNumber") else None,
            f"D: {addr.text('cbc:Room')}" if addr.text("cbc:Room") else None,
        )
        if x
    )
    second = " ".join(
        x
        for x in (
            addr.text("cbc:PostalZone"),
            addr.text("cbc:CitySubdivisionName"),
            "/",
            addr.text("cbc:CityName"),
            addr.text("cac:Country/cbc:Name"),
        )
        if x
    )
    return "<br>".join(_e(line) for line in (first, second) if line)


def _party_ids(party: _X) -> str:
    ids = [
        f"{pid.el.get('schemeID', 'ID')} {pid.el.text or ''}"
        for pid in party.all("cac:PartyIdentification/cbc:ID")
    ]
    return ", ".join(ids)


def _lines_table(
    columns: list[tuple[str, str, bool]], cells_per_line: list[list[str]]
) -> tuple[str, str]:
    """Header and rows; optional columns are hidden when empty on every line."""
    visible = [
        i
        for i, (_, _, optional) in enumerate(columns)
        if not optional or any(cells[i] for cells in cells_per_line)
    ]
    head = "".join(f'<th class="{columns[i][1]}">{_e(columns[i][0])}</th>' for i in visible)
    rows = [
        "<tr>" + "".join(f'<td class="{columns[i][1]}">{cells[i]}</td>' for i in visible) + "</tr>"
        for cells in cells_per_line
    ]
    return head, "\n".join(rows)


def _notes(doc: _X) -> str:
    items = "".join(f"<li>{_e(n.el.text)}</li>" for n in doc.all("cbc:Note") if n.el.text)
    return f'<section class="box"><h3>Notlar</h3><ul>{items}</ul></section>' if items else ""


def _item_cell(line: _X) -> str:
    html = _e(line.text("cac:Item/cbc:Name"))
    for extra in (line.text("cac:Item/cbc:Description"), line.text("cbc:Note")):
        if extra:
            html += f'<div class="muted">{_e(extra)}</div>'
    return html


def render_despatch_root(root: etree._Element) -> str:
    """Render a parsed ``DespatchAdvice`` element as a standalone HTML page."""
    doc = _X(root)
    info: list[tuple[str, str]] = [
        ("Özelleştirme No", doc.text("cbc:CustomizationID") or ""),
        ("Senaryo", _PROFILE_LABELS.get(doc.text("cbc:ProfileID") or "", "")),
        ("İrsaliye Tipi", _TYPE_LABELS.get(doc.text("cbc:DespatchAdviceTypeCode") or "", "")),
        ("İrsaliye No", doc.text("cbc:ID") or ""),
        ("Düzenleme Tarihi", _date(doc.text("cbc:IssueDate"))),
        ("Düzenleme Saati", doc.text("cbc:IssueTime") or ""),
    ]
    despatch = doc.one("cac:Shipment/cac:Delivery/cac:Despatch")
    if despatch is not None:
        info.append(("Fiili Sevk Tarihi", _date(despatch.text("cbc:ActualDespatchDate"))))
        info.append(("Fiili Sevk Saati", despatch.text("cbc:ActualDespatchTime") or ""))
    for order in doc.all("cac:OrderReference"):
        info.append(
            ("Sipariş", f"{order.text('cbc:ID') or ''} / {_date(order.text('cbc:IssueDate'))}")
        )
    for ref in doc.all("cac:AdditionalDocumentReference"):
        label = "Matbu İrsaliye" if ref.text("cbc:DocumentType") == "MATBU" else "Ek Belge"
        info.append((label, f"{ref.text('cbc:ID') or ''} / {_date(ref.text('cbc:IssueDate'))}"))

    shipment = doc.one("cac:Shipment")
    transport: list[tuple[str, str]] = []
    delivery_address = ""
    if shipment is not None:
        if shipment.text("cbc:ID"):
            transport.append(("Gönderi No", _e(shipment.text("cbc:ID"))))
        for plate in shipment.all("cac:ShipmentStage/cac:TransportMeans/cac:RoadTransport"):
            el = plate.one("cbc:LicensePlateID")
            if el is not None:
                transport.append(("Araç Plakası", _e(_plate(el.el.text, el.el.get("schemeID")))))
        trailers = [
            _plate(t.el.text, t.el.get("schemeID"))
            for t in shipment.all("cac:TransportHandlingUnit/cac:TransportEquipment/cbc:ID")
        ]
        if trailers:
            transport.append(("Dorse Plakası", _e(", ".join(trailers))))
        for driver in shipment.all("cac:ShipmentStage/cac:DriverPerson"):
            name = " ".join(
                x for x in (driver.text("cbc:FirstName"), driver.text("cbc:FamilyName")) if x
            )
            national_id = driver.text("cbc:NationalityID")
            text = f"{name} ({national_id})" if national_id else name
            transport.append(("Sürücü", _e(text)))
        carrier = shipment.one("cac:Delivery/cac:CarrierParty")
        if carrier is not None:
            name = carrier.text("cac:PartyName/cbc:Name") or " ".join(
                x
                for x in (
                    carrier.text("cac:Person/cbc:FirstName"),
                    carrier.text("cac:Person/cbc:FamilyName"),
                )
                if x
            )
            transport.append(("Taşıyıcı", f"{_e(name)}<br>{_e(_party_ids(carrier))}"))
        weight = shipment.one("cbc:GrossWeightMeasure")
        if weight is not None and weight.el.text:
            transport.append(("Brüt Ağırlık", _e(_quantity(weight))))
        value = shipment.one("cac:GoodsItem/cbc:ValueAmount")
        if value is not None and value.el.text:
            amount = _num(_dec(value.el.text))
            transport.append(("Mal Bedeli", _e(f"{amount} {value.el.get('currencyID', '')}")))
        delivery_address = _address_text(shipment.one("cac:Delivery/cac:DeliveryAddress"))

    boxes = (
        f'<section class="box"><h3>Teslimat Adresi</h3><div>{delivery_address}</div></section>'
        if delivery_address
        else ""
    )
    boxes += _definition_box("Taşıma Bilgileri", transport)
    for path, title in (
        ("cac:BuyerCustomerParty/cac:Party", "Satın Alan"),
        ("cac:SellerSupplierParty/cac:Party", "Satıcı"),
    ):
        party = doc.one(path)
        if party is not None:
            boxes += f'<section class="box"><h3>{_e(title)}</h3>{_party_html(party, "")}</section>'

    columns = [
        ("Sıra", "c", False),
        ("Mal / Hizmet", "name", False),
        ("Ürün Kodu", "small", True),
        ("Miktar", "r", False),
        ("Sipariş Satırı", "c", True),
    ]
    cells: list[list[str]] = []
    for line in doc.all("cac:DespatchLine"):
        cells.append(
            [
                _e(line.text("cbc:ID")),
                _item_cell(line),
                _e(line.text("cac:Item/cac:SellersItemIdentification/cbc:ID") or ""),
                _quantity(line.one("cbc:DeliveredQuantity")),
                _e(line.text("cac:OrderLineReference/cbc:LineID") or ""),
            ]
        )
    line_head, line_rows = _lines_table(columns, cells)

    supplier = _party_html(doc.one("cac:DespatchSupplierParty/cac:Party"), "Gönderen")
    contact = doc.text("cac:DespatchSupplierParty/cac:DespatchContact/cbc:Name")
    if contact:
        supplier += f'<div><span class="k">Teslim Eden:</span> {_e(contact)}</div>'
    return _PAGE.format(
        css=_CSS,
        title=_e(f"e-İRSALİYE {doc.text('cbc:ID') or ''}"),
        doc_title="e-İRSALİYE",
        top_party=supplier,
        other_party=_party_html(doc.one("cac:DeliveryCustomerParty/cac:Party"), "Alıcı"),
        info=_info_table(info),
        ettn=_e(doc.text("cbc:UUID")),
        boxes=f'<div class="boxes">{boxes}</div>' if boxes else "",
        line_head=line_head,
        lines=line_rows,
        bottom=_notes(doc),
    )


def render_receipt_root(root: etree._Element) -> str:
    """Render a parsed ``ReceiptAdvice`` (İrsaliye Yanıtı) element as an HTML page."""
    doc = _X(root)
    info: list[tuple[str, str]] = [
        ("Özelleştirme No", doc.text("cbc:CustomizationID") or ""),
        ("Senaryo", _PROFILE_LABELS.get(doc.text("cbc:ProfileID") or "", "")),
        ("Yanıt No", doc.text("cbc:ID") or ""),
        ("Yanıt Tarihi", _date(doc.text("cbc:IssueDate"))),
        ("Yanıt Saati", doc.text("cbc:IssueTime") or ""),
    ]
    numbers = [
        ref.text("cbc:ID") or ""
        for ref in doc.all("cac:AdditionalDocumentReference")
        if ref.text("cbc:DocumentTypeCode") == "DespatchAdviceID"
    ]
    for number in numbers:
        info.append(("İrsaliye No", number))
    despatch = doc.one("cac:DespatchDocumentReference")
    if despatch is not None:
        info.append(("İrsaliye Tarihi", _date(despatch.text("cbc:IssueDate"))))
        info.append(("İrsaliye ETTN", despatch.text("cbc:ID") or ""))
    delivery = doc.one("cac:Shipment/cac:Delivery")
    if delivery is not None:
        info.append(("Teslim Tarihi", _date(delivery.text("cbc:ActualDeliveryDate"))))
        info.append(("Teslim Saati", delivery.text("cbc:ActualDeliveryTime") or ""))
    for order in doc.all("cac:OrderReference"):
        info.append(
            ("Sipariş", f"{order.text('cbc:ID') or ''} / {_date(order.text('cbc:IssueDate'))}")
        )

    columns = [
        ("Sıra", "c", False),
        ("Mal / Hizmet", "name", False),
        ("İrsaliye Satırı", "c", True),
        ("Teslim Alınan", "r", False),
        ("Reddedilen", "r", True),
        ("Eksik", "r", True),
        ("Fazla", "r", True),
        ("Red Sebebi", "small", True),
    ]
    cells: list[list[str]] = []
    rejected_lines = 0
    for line in doc.all("cac:ReceiptLine"):
        rejected = line.one("cbc:RejectedQuantity")
        if rejected is not None and (_dec(rejected.el.text) or Decimal(0)) > 0:
            rejected_lines += 1
        cells.append(
            [
                _e(line.text("cbc:ID")),
                _item_cell(line),
                _e(line.text("cac:DespatchLineReference/cbc:LineID") or ""),
                _quantity(line.one("cbc:ReceivedQuantity")),
                _quantity(rejected),
                _quantity(line.one("cbc:ShortQuantity")),
                _quantity(line.one("cbc:OversupplyQuantity")),
                "<br>".join(_e(r.el.text) for r in line.all("cbc:RejectReason") if r.el.text),
            ]
        )
    line_head, line_rows = _lines_table(columns, cells)
    status = (
        f"{len(cells)} kalemden {rejected_lines} kalemde red var"
        if rejected_lines
        else f"{len(cells)} kalemin tamamı kabul edildi"
    )
    summary = f'<section class="box"><h3>Durum</h3><ul><li>{_e(status)}</li></ul></section>'

    customer = _party_html(doc.one("cac:DeliveryCustomerParty/cac:Party"), "Teslim Alan")
    contact = doc.text("cac:DeliveryCustomerParty/cac:DeliveryContact/cbc:Name")
    if contact:
        customer += f'<div><span class="k">Teslim Alan Kişi:</span> {_e(contact)}</div>'
    return _PAGE.format(
        css=_CSS,
        title=_e(f"İRSALİYE YANITI {doc.text('cbc:ID') or ''}"),
        doc_title="İRSALİYE YANITI",
        top_party=customer,
        other_party=_party_html(doc.one("cac:DespatchSupplierParty/cac:Party"), "Gönderen"),
        info=_info_table(info),
        ettn=_e(doc.text("cbc:UUID")),
        boxes="",
        line_head=line_head,
        lines=line_rows,
        bottom=summary + _notes(doc),
    )


def render_despatch_html(despatch: DespatchAdvice) -> str:
    """Render a :class:`~efatura_ubl_tr.despatch.DespatchAdvice` (builds the XML first)."""
    return render_despatch_root(etree.fromstring(despatch.to_xml()))


def render_receipt_html(receipt: ReceiptAdvice) -> str:
    """Render a :class:`~efatura_ubl_tr.despatch.ReceiptAdvice` (builds the XML first)."""
    return render_receipt_root(etree.fromstring(receipt.to_xml()))


_PAGE = """<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
{css}</style>
</head>
<body>
<main class="page">
  <div class="preview-banner">Önizleme / Preview &middot; e-fatura-ubl-tr &middot;
    resmî belge görüntüsü değildir &middot; not an official representation</div>
  <header>
    <div>{top_party}</div>
    <div class="doc-title"><span class="badge">{doc_title}</span></div>
  </header>
  <div class="row2">
    <div>{other_party}</div>
    <table class="info">{info}</table>
  </div>
  <div class="ettn"><b>ETTN:</b> {ettn}</div>
  {boxes}
  <div class="lines-wrap">
  <table class="lines">
    <thead><tr>{line_head}</tr></thead>
    <tbody>
{lines}
    </tbody>
  </table>
  </div>
  <div class="bottom-notes">{bottom}</div>
  <footer>Bu sayfa e-fatura-ubl-tr ile üretilmiş bir önizlemedir. Gelir İdaresi Başkanlığı (GİB) ile
    bağlantılı değildir. Generated by e-fatura-ubl-tr (unofficial, not affiliated with GİB).</footer>
</main>
</body>
</html>
"""
