"""XML structure of e-İrsaliye (DespatchAdvice) and İrsaliye Yanıtı (ReceiptAdvice)."""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree

from efatura_ubl_tr import (
    Address,
    DespatchAdviceType,
    DespatchLine,
    PrintedDocument,
    ReceiptAdvice,
    Shipment,
    build_despatch_xml,
    build_receipt_xml,
    load_despatch,
    load_receipt,
)
from efatura_ubl_tr.despatch_xml import NS

from .conftest import (
    DESPATCH_EXAMPLE_FILES,
    RECEIPT_EXAMPLE_FILES,
    make_customer,
    make_despatch,
    make_driver,
    make_supplier,
)
from .test_xml import ADDRESS_ORDER, PARTY_ORDER

# Element order as defined by GİB's UBL-DespatchAdvice-2.1.xsd / UBL-ReceiptAdvice-2.1.xsd
# and the common aggregate components.
DESPATCH_ORDER = [
    "UBLExtensions", "UBLVersionID", "CustomizationID", "ProfileID", "ID", "CopyIndicator",
    "UUID", "IssueDate", "IssueTime", "DespatchAdviceTypeCode", "Note", "LineCountNumeric",
    "OrderReference", "AdditionalDocumentReference", "Signature", "DespatchSupplierParty",
    "DeliveryCustomerParty", "BuyerCustomerParty", "SellerSupplierParty",
    "OriginatorCustomerParty", "Shipment", "DespatchLine",
]  # fmt: skip
DESPATCH_LINE_ORDER = [
    "ID", "Note", "DeliveredQuantity", "OutstandingQuantity", "OutstandingReason",
    "OversupplyQuantity", "OrderLineReference", "DocumentReference", "Item", "Shipment",
]  # fmt: skip
SHIPMENT_ORDER = [
    "ID", "HandlingCode", "HandlingInstructions", "GrossWeightMeasure", "NetWeightMeasure",
    "GrossVolumeMeasure", "NetVolumeMeasure", "TotalGoodsItemQuantity",
    "TotalTransportHandlingUnitQuantity", "InsuranceValueAmount", "DeclaredCustomsValueAmount",
    "DeclaredForCarriageValueAmount", "DeclaredStatisticsValueAmount", "FreeOnBoardValueAmount",
    "SpecialInstructions", "GoodsItem", "ShipmentStage", "Delivery", "TransportHandlingUnit",
    "ReturnAddress",
]  # fmt: skip
DELIVERY_ORDER = [
    "ID", "Quantity", "ActualDeliveryDate", "ActualDeliveryTime", "LatestDeliveryDate",
    "LatestDeliveryTime", "TrackingID", "DeliveryAddress", "AlternativeDeliveryLocation",
    "EstimatedDeliveryPeriod", "CarrierParty", "DeliveryParty", "Despatch", "DeliveryTerms",
]  # fmt: skip
STAGE_ORDER = ["ID", "TransportModeCode", "TransportMeans", "DriverPerson"]
PERSON_ORDER = ["FirstName", "FamilyName", "Title", "MiddleName", "NameSuffix", "NationalityID"]
ITEM_ORDER = [
    "Description", "Name", "Keyword", "BrandName", "ModelName", "BuyersItemIdentification",
    "SellersItemIdentification",
]  # fmt: skip
RECEIPT_ORDER = [
    "UBLExtensions", "UBLVersionID", "CustomizationID", "ProfileID", "ID", "CopyIndicator",
    "UUID", "IssueDate", "IssueTime", "ReceiptAdviceTypeCode", "Note", "LineCountNumeric",
    "OrderReference", "DespatchDocumentReference", "AdditionalDocumentReference", "Signature",
    "DeliveryCustomerParty", "DespatchSupplierParty", "BuyerCustomerParty",
    "SellerSupplierParty", "Shipment", "ReceiptLine",
]  # fmt: skip
RECEIPT_LINE_ORDER = [
    "ID", "Note", "ReceivedQuantity", "ShortQuantity", "RejectedQuantity", "RejectReasonCode",
    "RejectReason", "OversupplyQuantity", "ReceivedDate", "TimingComplaintCode",
    "TimingComplaint", "OrderLineReference", "DespatchLineReference", "DocumentReference",
    "Item", "Shipment",
]  # fmt: skip


def _children(el: etree._Element) -> list[str]:
    return [etree.QName(child).localname for child in el]


def _assert_ordered(names: list[str], order: list[str]) -> None:
    positions = [order.index(n) for n in names]
    assert positions == sorted(positions), names


def _text(root: etree._Element, path: str) -> str:
    result = root.findtext(path, namespaces=NS)
    assert result is not None, path
    return result


def _one(root: etree._Element, path: str) -> etree._Element:
    found = root.find(path, NS)
    assert found is not None, path
    return found


def _check_parties(root: etree._Element) -> None:
    for party in root.iter(f"{{{NS['cac']}}}Party", f"{{{NS['cac']}}}CarrierParty"):
        _assert_ordered(_children(party), PARTY_ORDER)
    for tag in ("PostalAddress", "DeliveryAddress"):
        for addr in root.iter(f"{{{NS['cac']}}}{tag}"):
            _assert_ordered(_children(addr), ADDRESS_ORDER)
    for item in root.iter(f"{{{NS['cac']}}}Item"):
        _assert_ordered(_children(item), ITEM_ORDER)


@pytest.mark.parametrize("path", DESPATCH_EXAMPLE_FILES, ids=lambda p: Path(p).stem)
def test_despatch_examples_element_order(path: Path) -> None:
    root = etree.fromstring(load_despatch(path).to_xml())
    assert etree.QName(root).namespace == NS["desp"]
    assert etree.QName(root).localname == "DespatchAdvice"
    _assert_ordered(_children(root), DESPATCH_ORDER)
    for line in root.iterfind("cac:DespatchLine", NS):
        _assert_ordered(_children(line), DESPATCH_LINE_ORDER)
    shipment = _one(root, "cac:Shipment")
    _assert_ordered(_children(shipment), SHIPMENT_ORDER)
    _assert_ordered(_children(_one(shipment, "cac:Delivery")), DELIVERY_ORDER)
    for stage in shipment.iterfind("cac:ShipmentStage", NS):
        _assert_ordered(_children(stage), STAGE_ORDER)
    for person in shipment.iterfind(".//cac:DriverPerson", NS):
        _assert_ordered(_children(person), PERSON_ORDER)
    _check_parties(root)


@pytest.mark.parametrize("path", RECEIPT_EXAMPLE_FILES, ids=lambda p: Path(p).stem)
def test_receipt_examples_element_order(path: Path) -> None:
    root = etree.fromstring(load_receipt(path).to_xml())
    assert etree.QName(root).namespace == NS["recp"]
    _assert_ordered(_children(root), RECEIPT_ORDER)
    for line in root.iterfind("cac:ReceiptLine", NS):
        _assert_ordered(_children(line), RECEIPT_LINE_ORDER)
    _check_parties(root)


def test_despatch_header() -> None:
    root = etree.fromstring(make_despatch(notes=["Not 1", "Not 2"]).to_xml())
    assert _text(root, "cbc:UBLVersionID") == "2.1"
    assert _text(root, "cbc:CustomizationID") == "TR1.2.1"
    assert _text(root, "cbc:ProfileID") == "TEMELIRSALIYE"
    assert _text(root, "cbc:ID") == "IRS2026000000001"
    assert _text(root, "cbc:CopyIndicator") == "false"
    assert _text(root, "cbc:UUID") == "9A8B7C6D-5E4F-4A3B-8C2D-1E0F9A8B7C6D"
    assert _text(root, "cbc:IssueDate") == "2026-11-20"
    assert _text(root, "cbc:IssueTime") == "09:00:00"
    assert _text(root, "cbc:DespatchAdviceTypeCode") == "SEVK"
    assert [n.text for n in root.iterfind("cbc:Note", NS)] == ["Not 1", "Not 2"]
    assert _text(root, "cbc:LineCountNumeric") == "1"
    content = _one(root, "ext:UBLExtensions/ext:UBLExtension/ext:ExtensionContent")
    assert len(content) == 0  # unsigned
    # schemaLocation points at the DespatchAdvice schema
    location = root.get(f"{{{NS['xsi']}}}schemaLocation") or ""
    assert location.endswith("UBL-DespatchAdvice-2.1.xsd")


def test_despatch_parties_and_signature() -> None:
    doc = make_despatch(
        despatch_contact="Sevkiyat Sorumlusu",
        buyer=make_customer(vkn="5555555553", name="Ege Deneme Market Ltd. Şti."),
        seller=make_supplier(vkn="3333333339", name="Marmara Örnek Gıda Sanayi A.Ş."),
    )
    root = etree.fromstring(doc.to_xml())
    assert _text(root, "cac:Signature/cbc:ID") == "1234567890"
    uri = _text(root, "cac:Signature/cac:DigitalSignatureAttachment/cac:ExternalReference/cbc:URI")
    assert uri == "#Signature_IRS2026000000001"
    supplier = _one(root, "cac:DespatchSupplierParty")
    assert _children(supplier) == ["Party", "DespatchContact"]
    assert _text(supplier, "cac:DespatchContact/cbc:Name") == "Sevkiyat Sorumlusu"
    assert _text(supplier, "cac:Party/cac:PartyIdentification/cbc:ID") == "1234567890"
    assert _text(root, "cac:DeliveryCustomerParty/cac:Party/cac:PartyName/cbc:Name") == (
        "Boğaziçi Deneme Ticaret Ltd. Şti."
    )
    assert _text(root, "cac:BuyerCustomerParty/cac:Party/cac:PartyIdentification/cbc:ID") == (
        "5555555553"
    )
    assert _text(root, "cac:SellerSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID") == (
        "3333333339"
    )


def test_shipment_with_driver_vehicle_and_trailer() -> None:
    doc = make_despatch(
        shipment=Shipment(
            vehicle_plate="34 ABC 123",
            trailer_plates=["34 XYZ 789", "34 XYZ 790"],
            drivers=[make_driver(), make_driver(first_name="Ayşe", national_id="10000000146")],
            gross_weight_kg=Decimal("1480.5"),
        )
    )
    shipment = _one(etree.fromstring(doc.to_xml()), "cac:Shipment")
    assert _children(shipment) == [
        "ID",
        "GrossWeightMeasure",
        "ShipmentStage",
        "Delivery",
        "TransportHandlingUnit",
    ]
    shipment_id = _one(shipment, "cbc:ID")
    assert not shipment_id.text  # mandatory but empty, as in GİB's guide
    weight = _one(shipment, "cbc:GrossWeightMeasure")
    assert (weight.text, weight.get("unitCode")) == ("1480.5", "KGM")
    plate = _one(
        shipment, "cac:ShipmentStage/cac:TransportMeans/cac:RoadTransport/cbc:LicensePlateID"
    )
    assert (plate.text, plate.get("schemeID")) == ("34ABC123", "PLAKA")
    drivers = shipment.findall("cac:ShipmentStage/cac:DriverPerson", NS)
    assert [_text(d, "cbc:FirstName") for d in drivers] == ["Ahmet", "Ayşe"]
    assert [_text(d, "cbc:NationalityID") for d in drivers] == ["11111111110", "10000000146"]
    assert _text(drivers[0], "cbc:Title") == "Şoför"
    trailers = shipment.findall("cac:TransportHandlingUnit/cac:TransportEquipment/cbc:ID", NS)
    assert [(t.text, t.get("schemeID")) for t in trailers] == [
        ("34XYZ789", "DORSEPLAKA"),
        ("34XYZ790", "DORSEPLAKA"),
    ]
    delivery = _one(shipment, "cac:Delivery")
    assert _children(delivery) == ["DeliveryAddress", "Despatch"]
    assert _text(delivery, "cac:DeliveryAddress/cbc:PostalZone") == "34330"
    assert _text(delivery, "cac:DeliveryAddress/cac:Country/cbc:Name") == "Türkiye"
    assert _text(delivery, "cac:Despatch/cbc:ActualDespatchDate") == "2026-11-20"
    assert _text(delivery, "cac:Despatch/cbc:ActualDespatchTime") == "09:30:00"


def test_shipment_with_carrier_only_and_foreign_plates() -> None:
    carrier = make_supplier(vkn="7777777770", name="Kuzey Deneme Lojistik A.Ş.")
    doc = make_despatch(
        shipment=Shipment(
            carrier=carrier,
            id="GND-42",
            goods_value=Decimal("12775"),
            goods_value_currency="EUR",
        ),
        delivery_address=Address(
            street="Lojistik Cd.", city_subdivision="Kemalpaşa", city="İzmir", postal_code="35730"
        ),
    )
    shipment = _one(etree.fromstring(doc.to_xml()), "cac:Shipment")
    assert _children(shipment) == ["ID", "GoodsItem", "Delivery"]
    assert _text(shipment, "cbc:ID") == "GND-42"
    value = _one(shipment, "cac:GoodsItem/cbc:ValueAmount")
    assert (value.text, value.get("currencyID")) == ("12775.00", "EUR")
    delivery = _one(shipment, "cac:Delivery")
    assert _children(delivery) == ["DeliveryAddress", "CarrierParty", "Despatch"]
    assert _text(delivery, "cac:DeliveryAddress/cbc:CityName") == "İzmir"
    assert _text(delivery, "cac:CarrierParty/cac:PartyIdentification/cbc:ID") == "7777777770"
    assert _text(delivery, "cac:CarrierParty/cac:PartyName/cbc:Name") == (
        "Kuzey Deneme Lojistik A.Ş."
    )

    foreign = make_despatch(
        shipment=Shipment(
            vehicle_plate="B-XY 1234",
            trailer_plates=["W-99"],
            foreign_plates=True,
            drivers=[make_driver(national_id="P1234567")],
        )
    )
    root = etree.fromstring(foreign.to_xml())
    plate = _one(root, ".//cac:RoadTransport/cbc:LicensePlateID")
    assert (plate.text, plate.get("schemeID")) == ("B-XY1234", "YABANCIPLAKA")
    assert _one(root, ".//cac:TransportEquipment/cbc:ID").get("schemeID") == "YABANCIDORSEPLAKA"


def test_despatch_lines() -> None:
    lines = [
        DespatchLine(
            name="Toz şeker",
            description="50 kg'lık çuvallarda",
            quantity=Decimal("500.0"),
            unit_code="KGM",
            order_line_id="2",
            seller_item_id="S-50",
            buyer_item_id="B-7",
            brand="Örnek",
            model="Kristal",
            note="Kuru taşınmalı",
        ),
        DespatchLine(name="Tuğla", quantity=1500),
    ]
    root = etree.fromstring(make_despatch(lines).to_xml())
    first, second = root.findall("cac:DespatchLine", NS)
    assert _children(first) == ["ID", "Note", "DeliveredQuantity", "OrderLineReference", "Item"]
    qty = _one(first, "cbc:DeliveredQuantity")
    assert (qty.text, qty.get("unitCode")) == ("500", "KGM")
    assert _text(first, "cac:OrderLineReference/cbc:LineID") == "2"
    assert _text(first, "cac:Item/cbc:Name") == "Toz şeker"
    assert _text(first, "cac:Item/cbc:Description") == "50 kg'lık çuvallarda"
    assert _text(first, "cac:Item/cac:SellersItemIdentification/cbc:ID") == "S-50"
    assert _text(first, "cac:Item/cac:BuyersItemIdentification/cbc:ID") == "B-7"
    assert _text(second, "cbc:ID") == "2"
    # OrderLineReference/LineID is mandatory in the schema and stays empty without an order
    line_id = _one(second, "cac:OrderLineReference/cbc:LineID")
    assert not line_id.text
    assert _one(second, "cbc:DeliveredQuantity").get("unitCode") == "C62"
    assert _text(root, "cbc:LineCountNumeric") == "2"


def test_order_and_matbudan_references() -> None:
    from efatura_ubl_tr import OrderReference

    doc = make_despatch(
        type=DespatchAdviceType.MATBUDAN,
        printed_document=PrintedDocument(id="A-004512", issue_date=date(2026, 11, 19)),
        order_references=[OrderReference(id="SIP-1", issue_date=date(2026, 11, 15))],
    )
    root = etree.fromstring(doc.to_xml())
    assert _text(root, "cbc:DespatchAdviceTypeCode") == "MATBUDAN"
    assert _text(root, "cac:OrderReference/cbc:ID") == "SIP-1"
    ref = _one(root, "cac:AdditionalDocumentReference")
    assert _children(ref) == ["ID", "IssueDate", "DocumentType"]
    assert _text(ref, "cbc:ID") == "A-004512"
    assert _text(ref, "cbc:IssueDate") == "2026-11-19"
    assert _text(ref, "cbc:DocumentType") == "MATBU"


def test_receipt_xml() -> None:
    path = next(p for p in RECEIPT_EXAMPLE_FILES if "kismi-red" in p.name)
    receipt = load_receipt(path)
    root = etree.fromstring(receipt.to_xml())
    assert etree.QName(root).localname == "ReceiptAdvice"
    assert _text(root, "cbc:CustomizationID") == "TR1.2.1"
    assert _text(root, "cbc:ProfileID") == "TEMELIRSALIYE"
    assert _text(root, "cbc:ReceiptAdviceTypeCode") == "SEVK"
    assert _text(root, "cbc:ID") == "BDT2026000000031"
    # GİB's guide: DespatchDocumentReference/ID carries the irsaliye ETTN ...
    assert _text(root, "cac:DespatchDocumentReference/cbc:ID") == receipt.despatch.uuid
    assert _text(root, "cac:DespatchDocumentReference/cbc:IssueDate") == "2026-11-19"
    # ... and the irsaliye number goes to an AdditionalDocumentReference
    extra = _one(root, "cac:AdditionalDocumentReference")
    assert _text(extra, "cbc:ID") == "AOI2026000000077"
    assert _text(extra, "cbc:DocumentTypeCode") == "DespatchAdviceID"
    # the response is signed by the receiver of the goods
    assert _text(root, "cac:Signature/cbc:ID") == "9876543217"
    assert _text(root, "cac:DeliveryCustomerParty/cac:Party/cac:PartyIdentification/cbc:ID") == (
        "9876543217"
    )
    assert _text(root, "cac:DespatchSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID") == (
        "1234567890"
    )
    delivery = _one(root, "cac:Shipment/cac:Delivery")
    assert _children(delivery) == ["ActualDeliveryDate", "ActualDeliveryTime"]
    first, second = root.findall("cac:ReceiptLine", NS)
    assert _text(first, "cac:DespatchLineReference/cbc:LineID") == "1"
    assert _children(second) == [
        "ID",
        "ReceivedQuantity",
        "RejectedQuantity",
        "RejectReason",
        "OrderLineReference",
        "DespatchLineReference",
        "Item",
    ]
    rejected = _one(second, "cbc:RejectedQuantity")
    assert (rejected.text, rejected.get("unitCode")) == ("1", "C62")
    assert _text(second, "cbc:RejectReason") == "Kapak hasarlı"
    assert _text(second, "cac:OrderLineReference/cbc:LineID") == "3"


def test_receipt_from_despatch_without_delivery_date() -> None:
    despatch = make_despatch(
        lines=[
            DespatchLine(name="Yağ", quantity=120),
            DespatchLine(name="Şeker", quantity=Decimal("2.5"), unit_code="TNE"),
        ]
    )
    receipt = ReceiptAdvice.from_despatch(
        despatch, number="YNT2026000000002", issue_date=date(2026, 11, 21), issue_time=time(8, 0)
    )
    root = etree.fromstring(build_receipt_xml(receipt))
    assert root.find("cac:Shipment", NS) is None  # optional, only with a delivery date
    assert root.find("cac:OrderReference", NS) is None
    lines = root.findall("cac:ReceiptLine", NS)
    assert [_text(line, "cbc:ReceivedQuantity") for line in lines] == ["120", "2.5"]
    assert [_one(line, "cbc:ReceivedQuantity").get("unitCode") for line in lines] == ["C62", "TNE"]
    assert [_text(line, "cac:DespatchLineReference/cbc:LineID") for line in lines] == ["1", "2"]
    assert all(line.find("cac:OrderLineReference", NS) is None for line in lines)
    assert _text(root, "cbc:IssueTime") == "08:00:00"


def test_compact_output() -> None:
    doc = make_despatch()
    compact = build_despatch_xml(doc, pretty=False)
    assert compact.startswith(b"<?xml version='1.0' encoding='UTF-8'?>")
    assert b"\n  <" not in compact
    parser = etree.XMLParser(remove_blank_text=True)
    assert etree.tostring(etree.fromstring(compact, parser)) == etree.tostring(
        etree.fromstring(doc.to_xml(), parser)
    )
