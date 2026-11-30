"""UBL-TR 1.2 XML generation for e-İrsaliye (``DespatchAdvice``) and İrsaliye Yanıtı
(``ReceiptAdvice``).

Element order follows GİB's UBL-TR 1.2.1 schemas (``UBL-DespatchAdvice-2.1.xsd``,
``UBL-ReceiptAdvice-2.1.xsd`` and the common aggregate components). Like invoices, the
output is **unsigned**: ``ext:ExtensionContent`` is left empty for the XAdES signature.
"""

from __future__ import annotations

from decimal import Decimal

from lxml import etree

from .despatch import DespatchAdvice, DespatchLine, ReceiptAdvice, ReceiptLine, Shipment
from .models import OrderReference
from .xml_builder import NS as _BASE_NS
from .xml_builder import UBL_VERSION_ID, _plain, _Writer

__all__ = [
    "DESPATCH_CUSTOMIZATION_ID",
    "DESPATCH_NUMBER_TYPE_CODE",
    "NS",
    "build_despatch_tree",
    "build_despatch_xml",
    "build_receipt_tree",
    "build_receipt_xml",
]

#: GİB's e-İrsaliye guides prescribe ``TR1.2.1`` (the schematron accepts TR1.2 and TR1.2.1).
DESPATCH_CUSTOMIZATION_ID = "TR1.2.1"

NS = {
    "desp": "urn:oasis:names:specification:ubl:schema:xsd:DespatchAdvice-2",
    "recp": "urn:oasis:names:specification:ubl:schema:xsd:ReceiptAdvice-2",
    "cac": _BASE_NS["cac"],
    "cbc": _BASE_NS["cbc"],
    "ext": _BASE_NS["ext"],
    "xsi": _BASE_NS["xsi"],
}

#: ``cbc:DocumentTypeCode`` GİB's sample responses use for the answered irsaliye number.
DESPATCH_NUMBER_TYPE_CODE = "DespatchAdviceID"


def _root(document: str) -> etree._Element:
    namespace = NS["desp"] if document == "DespatchAdvice" else NS["recp"]
    nsmap = {
        None: namespace,
        "cac": NS["cac"],
        "cbc": NS["cbc"],
        "ext": NS["ext"],
        "xsi": NS["xsi"],
    }
    root = etree.Element(f"{{{namespace}}}{document}", nsmap=nsmap)
    root.set(f"{{{NS['xsi']}}}schemaLocation", f"{namespace} UBL-{document}-2.1.xsd")
    return root


def _header(
    w: _Writer,
    root: etree._Element,
    doc: DespatchAdvice | ReceiptAdvice,
    type_element: str,
    line_count: int,
) -> None:
    w.unsigned_extensions(root)
    w.cbc(root, "UBLVersionID", UBL_VERSION_ID)
    w.cbc(root, "CustomizationID", DESPATCH_CUSTOMIZATION_ID)
    w.cbc(root, "ProfileID", doc.profile.value)
    w.cbc(root, "ID", doc.number)
    w.cbc(root, "CopyIndicator", "false")
    w.cbc(root, "UUID", doc.uuid)
    w.cbc(root, "IssueDate", doc.issue_date.isoformat())
    if doc.issue_time is not None:
        w.cbc(root, "IssueTime", doc.issue_time.replace(microsecond=0).isoformat())
    w.cbc(root, type_element, doc.type.value)
    for note in doc.notes:
        w.cbc(root, "Note", note)
    w.cbc(root, "LineCountNumeric", str(line_count))


def _order_references(w: _Writer, root: etree._Element, refs: list[OrderReference]) -> None:
    for order in refs:
        el = w.cac(root, "OrderReference")
        w.cbc(el, "ID", order.id)
        w.cbc(el, "IssueDate", order.issue_date.isoformat())


def _quantity(
    w: _Writer, parent: etree._Element, name: str, value: Decimal | None, unit: str
) -> None:
    if value is not None:
        w.cbc(parent, name, _plain(value), unitCode=unit)


def _shipment(w: _Writer, root: etree._Element, doc: DespatchAdvice) -> None:
    s: Shipment = doc.shipment
    el = w.cac(root, "Shipment")
    # cbc:ID is mandatory in the schema; GİB's guide and samples leave it empty.
    w.cbc(el, "ID", s.id or "")
    if s.gross_weight_kg is not None:
        w.cbc(el, "GrossWeightMeasure", _plain(s.gross_weight_kg), unitCode="KGM")
    if s.goods_value is not None:
        goods = w.cac(el, "GoodsItem")
        w.cbc(goods, "ValueAmount", f"{s.goods_value:.2f}", currencyID=s.goods_value_currency)
    if s.vehicle_plate or s.drivers:
        stage = w.cac(el, "ShipmentStage")
        if s.vehicle_plate:
            road = w.cac(w.cac(stage, "TransportMeans"), "RoadTransport")
            w.cbc(road, "LicensePlateID", s.vehicle_plate, schemeID=s.plate_scheme)
        for driver in s.drivers:
            person = w.cac(stage, "DriverPerson")
            w.cbc(person, "FirstName", driver.first_name)
            w.cbc(person, "FamilyName", driver.family_name)
            w.cbc(person, "Title", driver.title)
            w.cbc(person, "NationalityID", driver.national_id)
    delivery = w.cac(el, "Delivery")
    w.address(delivery, doc.effective_delivery_address, tag="DeliveryAddress")
    if s.carrier is not None:
        w.party(delivery, s.carrier, tag="CarrierParty")
    despatch = w.cac(delivery, "Despatch")
    w.cbc(despatch, "ActualDespatchDate", doc.actual_despatch_date.isoformat())
    w.cbc(
        despatch, "ActualDespatchTime", doc.actual_despatch_time.replace(microsecond=0).isoformat()
    )
    if s.trailer_plates:
        unit = w.cac(el, "TransportHandlingUnit")
        for plate in s.trailer_plates:
            w.cbc(w.cac(unit, "TransportEquipment"), "ID", plate, schemeID=s.trailer_scheme)


def _despatch_line(w: _Writer, root: etree._Element, line: DespatchLine, index: int) -> None:
    el = w.cac(root, "DespatchLine")
    w.cbc(el, "ID", str(index))
    w.cbc(el, "Note", line.note)
    _quantity(w, el, "DeliveredQuantity", line.quantity, line.unit_code)
    # cac:OrderLineReference/cbc:LineID is mandatory in the schema; empty without an order.
    w.cbc(w.cac(el, "OrderLineReference"), "LineID", line.order_line_id or "")
    w.item(
        el,
        line.name,
        description=line.description,
        brand=line.brand,
        model=line.model,
        buyer_item_id=line.buyer_item_id,
        seller_item_id=line.seller_item_id,
    )


def build_despatch_tree(doc: DespatchAdvice) -> etree._ElementTree:
    """Build the UBL-TR ``DespatchAdvice`` element tree for *doc*."""
    w = _Writer(doc.shipment.goods_value_currency)
    root = _root("DespatchAdvice")
    _header(w, root, doc, "DespatchAdviceTypeCode", len(doc.lines))
    _order_references(w, root, doc.order_references)
    if doc.printed_document is not None:
        ref = w.cac(root, "AdditionalDocumentReference")
        w.cbc(ref, "ID", doc.printed_document.id)
        w.cbc(ref, "IssueDate", doc.printed_document.issue_date.isoformat())
        w.cbc(ref, "DocumentType", "MATBU")
    for extra in doc.additional_documents:
        w.document_reference(root, extra)
    w.signature(root, doc.supplier, doc.number)

    supplier = w.cac(root, "DespatchSupplierParty")
    w.party(supplier, doc.supplier)
    if doc.despatch_contact:
        w.cbc(w.cac(supplier, "DespatchContact"), "Name", doc.despatch_contact)
    w.party(w.cac(root, "DeliveryCustomerParty"), doc.customer)
    if doc.buyer is not None:
        w.party(w.cac(root, "BuyerCustomerParty"), doc.buyer)
    if doc.seller is not None:
        w.party(w.cac(root, "SellerSupplierParty"), doc.seller)

    _shipment(w, root, doc)
    for index, line in enumerate(doc.lines, start=1):
        _despatch_line(w, root, line, index)
    return etree.ElementTree(root)


def _receipt_line(w: _Writer, root: etree._Element, line: ReceiptLine, index: int) -> None:
    el = w.cac(root, "ReceiptLine")
    w.cbc(el, "ID", str(index))
    w.cbc(el, "Note", line.note)
    unit = line.unit_code
    _quantity(w, el, "ReceivedQuantity", line.received_quantity, unit)
    _quantity(w, el, "ShortQuantity", line.short_quantity, unit)
    _quantity(w, el, "RejectedQuantity", line.rejected_quantity, unit)
    w.cbc(el, "RejectReason", line.reject_reason)
    _quantity(w, el, "OversupplyQuantity", line.oversupply_quantity, unit)
    if line.order_line_id:
        w.cbc(w.cac(el, "OrderLineReference"), "LineID", line.order_line_id)
    w.cbc(w.cac(el, "DespatchLineReference"), "LineID", line.despatch_line_id or str(index))
    w.item(el, line.name, seller_item_id=line.seller_item_id)


def build_receipt_tree(doc: ReceiptAdvice) -> etree._ElementTree:
    """Build the UBL-TR ``ReceiptAdvice`` (İrsaliye Yanıtı) element tree for *doc*."""
    w = _Writer("TRY")
    root = _root("ReceiptAdvice")
    _header(w, root, doc, "ReceiptAdviceTypeCode", len(doc.lines))
    _order_references(w, root, doc.order_references)

    despatch = w.cac(root, "DespatchDocumentReference")
    w.cbc(despatch, "ID", doc.despatch.uuid)
    w.cbc(despatch, "IssueDate", doc.despatch.issue_date.isoformat())
    number = w.cac(root, "AdditionalDocumentReference")
    w.cbc(number, "ID", doc.despatch.number)
    w.cbc(number, "IssueDate", doc.despatch.issue_date.isoformat())
    w.cbc(number, "DocumentTypeCode", DESPATCH_NUMBER_TYPE_CODE)

    # The response is issued (and signed) by the receiver of the goods.
    w.signature(root, doc.customer, doc.number)
    customer = w.cac(root, "DeliveryCustomerParty")
    w.party(customer, doc.customer)
    if doc.delivery_contact:
        w.cbc(w.cac(customer, "DeliveryContact"), "Name", doc.delivery_contact)
    w.party(w.cac(root, "DespatchSupplierParty"), doc.supplier)

    if doc.actual_delivery_date is not None:
        shipment = w.cac(root, "Shipment")
        w.cbc(shipment, "ID", "")
        delivery = w.cac(shipment, "Delivery")
        w.cbc(delivery, "ActualDeliveryDate", doc.actual_delivery_date.isoformat())
        if doc.actual_delivery_time is not None:
            w.cbc(
                delivery,
                "ActualDeliveryTime",
                doc.actual_delivery_time.replace(microsecond=0).isoformat(),
            )

    for index, line in enumerate(doc.lines, start=1):
        _receipt_line(w, root, line, index)
    return etree.ElementTree(root)


def _serialize(tree: etree._ElementTree, pretty: bool) -> bytes:
    data: bytes = etree.tostring(tree, xml_declaration=True, encoding="UTF-8", pretty_print=pretty)
    return data


def build_despatch_xml(doc: DespatchAdvice, *, pretty: bool = True) -> bytes:
    """Return the UBL-TR XML of an e-İrsaliye as UTF-8 bytes (with XML declaration)."""
    return _serialize(build_despatch_tree(doc), pretty)


def build_receipt_xml(doc: ReceiptAdvice, *, pretty: bool = True) -> bytes:
    """Return the UBL-TR XML of an İrsaliye Yanıtı as UTF-8 bytes (with XML declaration)."""
    return _serialize(build_receipt_tree(doc), pretty)
