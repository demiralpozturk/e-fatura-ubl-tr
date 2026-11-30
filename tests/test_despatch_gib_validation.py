"""e-İrsaliye / İrsaliye Yanıtı validation against GİB's real XSD + schematron.

Like ``test_gib_validation.py`` these tests need GİB's packages in the local cache
(``efatura schemas fetch``) and are skipped otherwise; CI sets ``EFATURA_REQUIRE_GIB=1``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from efatura_ubl_tr import DespatchAdvice, ReceiptAdvice, load_despatch, load_receipt
from efatura_ubl_tr.despatch_xml import NS
from efatura_ubl_tr.validation import SchemaPackage, validate_xml

from .conftest import DESPATCH_EXAMPLE_FILES, RECEIPT_EXAMPLE_FILES, make_despatch

Loader = Callable[[Path], DespatchAdvice | ReceiptAdvice]
EXAMPLES: list[tuple[Path, Loader]] = [
    *((p, load_despatch) for p in DESPATCH_EXAMPLE_FILES),
    *((p, load_receipt) for p in RECEIPT_EXAMPLE_FILES),
]


@pytest.mark.parametrize(
    ("path", "loader"), EXAMPLES, ids=[f"{p.parent.name}/{p.stem}" for p, _ in EXAMPLES]
)
def test_examples_pass_gib_xsd_and_schematron(
    package: SchemaPackage, path: Path, loader: Loader
) -> None:
    document = loader(path)
    result = validate_xml(document.to_xml(), package=package)
    assert result.schematron_checked
    assert result.valid, result.summary()
    expected = "DespatchAdvice" if isinstance(document, DespatchAdvice) else "ReceiptAdvice"
    assert result.document_type == expected
    assert result.summary().startswith(f"VALID {expected} (XSD + schematron")


def _broken(xml: bytes, change: Callable[[etree._Element], None]) -> bytes:
    root = etree.fromstring(xml)
    change(root)
    return etree.tostring(root)


def _find(root: etree._Element, path: str) -> etree._Element:
    found = root.find(path, NS)
    assert found is not None, path
    return found


def _schematron_messages(package: SchemaPackage, xml: bytes) -> str:
    result = validate_xml(xml, package=package)
    assert not result.valid
    return " | ".join(i.message for i in result.schematron_errors)


def test_schematron_rejects_plate_with_spaces(package: SchemaPackage) -> None:
    def spaced(root: etree._Element) -> None:
        _find(root, ".//cac:RoadTransport/cbc:LicensePlateID").text = "34 ABC 123"

    assert "plaka" in _schematron_messages(package, _broken(make_despatch().to_xml(), spaced))


def test_schematron_requires_delivery_postal_code(package: SchemaPackage) -> None:
    def no_postal(root: etree._Element) -> None:
        zone = _find(root, "cac:Shipment/cac:Delivery/cac:DeliveryAddress/cbc:PostalZone")
        zone.getparent().remove(zone)  # type: ignore[union-attr]

    messages = _schematron_messages(package, _broken(make_despatch().to_xml(), no_postal))
    assert "Posta Kodu" in messages


def test_schematron_requires_driver_or_carrier(package: SchemaPackage) -> None:
    def no_transport(root: etree._Element) -> None:
        shipment = _find(root, "cac:Shipment")
        shipment.remove(_find(shipment, "cac:ShipmentStage"))

    messages = _schematron_messages(package, _broken(make_despatch().to_xml(), no_transport))
    assert "DriverPerson" in messages and "CarrierParty" in messages


def test_schematron_requires_plate_with_driver(package: SchemaPackage) -> None:
    def no_plate(root: etree._Element) -> None:
        stage = _find(root, "cac:Shipment/cac:ShipmentStage")
        stage.remove(_find(stage, "cac:TransportMeans"))

    messages = _schematron_messages(package, _broken(make_despatch().to_xml(), no_plate))
    assert "plaka" in messages


def test_schematron_matbudan_needs_printed_document(package: SchemaPackage) -> None:
    def matbudan(root: etree._Element) -> None:
        _find(root, "cbc:DespatchAdviceTypeCode").text = "MATBUDAN"

    messages = _schematron_messages(package, _broken(make_despatch().to_xml(), matbudan))
    assert "MATBUDAN" in messages


def test_xsd_requires_order_line_reference(package: SchemaPackage) -> None:
    def no_order_line(root: etree._Element) -> None:
        line = _find(root, "cac:DespatchLine")
        line.remove(_find(line, "cac:OrderLineReference"))

    xml = _broken(make_despatch().to_xml(), no_order_line)
    result = validate_xml(xml, package=package, schematron=False)
    assert not result.valid
    assert "OrderLineReference" in result.xsd_errors[0].message


def test_receipt_rules(package: SchemaPackage) -> None:
    xml = load_receipt(RECEIPT_EXAMPLE_FILES[0]).to_xml()

    def broken(root: etree._Element) -> None:
        _find(root, "cbc:ReceiptAdviceTypeCode").text = "TEMEL"
        _find(root, "cbc:ID").text = "EDM202600000001"  # 15 characters

    messages = _schematron_messages(package, _broken(xml, broken))
    assert "ReceiptAdviceTypeCode" in messages
    assert "16 haneli" in messages


def test_receipt_from_despatch_is_valid(package: SchemaPackage) -> None:
    despatch = load_despatch(DESPATCH_EXAMPLE_FILES[0])
    receipt = ReceiptAdvice.from_despatch(
        despatch, number="EDM2026000000099", issue_date=despatch.issue_date
    )
    result = validate_xml(receipt.to_xml(), package=package)
    assert result.valid, result.summary()


@pytest.mark.parametrize(
    "xml",
    [
        b'<ApplicationResponse xmlns="urn:oasis:names:specification:ubl:schema:xsd:'
        b'ApplicationResponse-2"/>',
        b'<DespatchAdvice xmlns="urn:example:wrong"/>',
    ],
)
def test_unsupported_documents(package: SchemaPackage, xml: bytes) -> None:
    result = validate_xml(xml, package=package)
    assert not result.valid
    assert result.issues[0].layer == "xml"
    assert "unsupported document" in result.issues[0].message
    assert result.document_type is None


# Glob patterns: some GİB sample names may be decoded differently between Python versions.
GIB_DESPATCH_SAMPLES = ["IDIS_Irsaliye.xml", "IrsaliyeYaniti-Ornek*.xml"]


@pytest.mark.parametrize("pattern", GIB_DESPATCH_SAMPLES)
def test_gib_own_samples_pass(package: SchemaPackage, pattern: str) -> None:
    """Sanity check of the validator against GİB's own (current) e-İrsaliye samples."""
    samples = package.samples_dir
    matches = sorted(samples.glob(pattern)) if samples is not None else []
    if not matches:
        pytest.skip(f"{pattern} not present in the cached package")
    for sample in matches:
        result = validate_xml(sample, package=package)
        assert result.valid, f"{sample.name}: {result.summary()}"


def test_gib_2016_samples_with_two_drivers(package: SchemaPackage) -> None:
    """GİB's 2016 irsaliye samples predate the 2021 delivery-address rules.

    They carry two ``cac:DriverPerson`` elements, so they also check that the schematron
    is evaluated in XPath 1.0 compatibility mode: the only failures must be the newer
    ``DeliveryAddress`` rules, never XPath errors.
    """
    samples = package.samples_dir
    matches = sorted(samples.glob("Irsaliye-*.xml")) if samples is not None else []
    if not matches:
        pytest.skip("GİB's Irsaliye-*.xml samples not present in the cached package")
    for sample in matches:
        result = validate_xml(sample, package=package)
        assert not result.xsd_errors, f"{sample.name}: {result.summary()}"
        for issue in result.schematron_errors:
            assert not issue.message.startswith("XPath error"), issue.message
            assert "DeliveryAddress" in issue.message, issue.message
