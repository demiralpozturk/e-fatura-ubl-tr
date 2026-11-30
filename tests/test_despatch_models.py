"""Model validation for e-İrsaliye (DespatchAdvice) and İrsaliye Yanıtı (ReceiptAdvice)."""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from efatura_ubl_tr import (
    Address,
    DespatchAdvice,
    DespatchAdviceReference,
    DespatchAdviceType,
    DespatchLine,
    Driver,
    PrintedDocument,
    ReceiptAdvice,
    ReceiptLine,
    Shipment,
    load_despatch,
    load_receipt,
)
from efatura_ubl_tr.despatch import normalize_plate

from .conftest import (
    DESPATCH_EXAMPLE_FILES,
    RECEIPT_EXAMPLE_FILES,
    make_customer,
    make_despatch,
    make_driver,
    make_supplier,
)

CARRIER = make_supplier(vkn="7777777770", name="Kuzey Deneme Lojistik A.Ş.")


def test_examples_load() -> None:
    assert len(DESPATCH_EXAMPLE_FILES) >= 3
    assert len(RECEIPT_EXAMPLE_FILES) >= 2
    types = {load_despatch(p).type for p in DESPATCH_EXAMPLE_FILES}
    assert types == {DespatchAdviceType.SEVK, DespatchAdviceType.MATBUDAN}
    for path in RECEIPT_EXAMPLE_FILES:
        assert load_receipt(path).lines


def test_json_round_trip() -> None:
    doc = load_despatch(DESPATCH_EXAMPLE_FILES[0])
    assert DespatchAdvice.from_json(doc.model_dump_json()) == doc
    receipt = load_receipt(RECEIPT_EXAMPLE_FILES[0])
    assert ReceiptAdvice.from_json(receipt.model_dump_json()) == receipt


class TestShipment:
    def test_plates_are_normalized(self) -> None:
        shipment = Shipment(
            vehicle_plate=" 34 abc 123 ", trailer_plates=["34 XYZ 789"], drivers=[make_driver()]
        )
        assert shipment.vehicle_plate == "34ABC123"
        assert shipment.trailer_plates == ["34XYZ789"]
        assert (shipment.plate_scheme, shipment.trailer_scheme) == ("PLAKA", "DORSEPLAKA")
        assert normalize_plate("06 def\t456") == "06DEF456"

    @pytest.mark.parametrize("plate", ["AB 123", "99 ABC 1", "00 ABC 12", "34 ABC", "34-ABC-123"])
    def test_invalid_turkish_plate(self, plate: str) -> None:
        with pytest.raises(ValidationError, match="invalid plate"):
            Shipment(vehicle_plate=plate, drivers=[make_driver()])

    def test_invalid_trailer_plate(self) -> None:
        with pytest.raises(ValidationError, match="invalid plate 'DORSE1'"):
            Shipment(carrier=CARRIER, trailer_plates=["DORSE1"])

    def test_foreign_plates(self) -> None:
        shipment = Shipment(
            vehicle_plate="B-XY 1234",
            trailer_plates=["W_99 TR"],
            foreign_plates=True,
            drivers=[make_driver(national_id="P1234567")],
        )
        assert shipment.vehicle_plate == "B-XY1234"
        assert (shipment.plate_scheme, shipment.trailer_scheme) == (
            "YABANCIPLAKA",
            "YABANCIDORSEPLAKA",
        )
        with pytest.raises(ValidationError, match="invalid plate"):
            Shipment(vehicle_plate="AB.12", foreign_plates=True, carrier=CARRIER)

    def test_driver_or_carrier_required(self) -> None:
        with pytest.raises(ValidationError, match="at least one driver or a carrier"):
            Shipment(vehicle_plate="34 ABC 123")
        Shipment(carrier=CARRIER)  # carrier alone is enough

    def test_driver_needs_plate(self) -> None:
        with pytest.raises(ValidationError, match="'vehicle_plate' is required"):
            Shipment(drivers=[make_driver()], carrier=CARRIER)

    def test_weight_and_value(self) -> None:
        with pytest.raises(ValidationError):
            Shipment(carrier=CARRIER, gross_weight_kg=Decimal(0))
        with pytest.raises(ValidationError, match="ISO 4217"):
            Shipment(carrier=CARRIER, goods_value=Decimal(1), goods_value_currency="TL")


class TestDriver:
    def test_valid_tckn_and_name(self) -> None:
        driver = make_driver()
        assert driver.full_name == "Ahmet Örnek"

    @pytest.mark.parametrize("national_id", ["11111111111", "12345678901", "1234567890"])
    def test_invalid_tckn(self, national_id: str) -> None:
        with pytest.raises(ValidationError, match="invalid driver TCKN"):
            make_driver(national_id=national_id)

    def test_foreign_id_and_skip(self) -> None:
        assert make_driver(national_id="U12345678").national_id == "U12345678"
        assert make_driver(national_id="12345678901", skip_id_checksum=True)
        with pytest.raises(ValidationError, match="spaces"):
            make_driver(national_id="AB 123")
        with pytest.raises(ValidationError):
            Driver(first_name="", family_name="Örnek", national_id="11111111110")


class TestDespatchAdvice:
    def test_minimal(self) -> None:
        doc = make_despatch(uuid="9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d")
        assert doc.uuid == "9A8B7C6D-5E4F-4A3B-8C2D-1E0F9A8B7C6D"
        assert doc.effective_delivery_address == doc.customer.address
        assert doc.type is DespatchAdviceType.SEVK

    @pytest.mark.parametrize(
        ("overrides", "message"),
        [
            ({"number": "IRS-1"}, "GİB format"),
            ({"number": "IRS2025000000001"}, "differs from issue_date year"),
            ({"uuid": "not-a-uuid"}, "uuid"),
            ({"lines": []}, "at least 1"),
            ({"type": "MATBUDAN"}, "need 'printed_document'"),
            (
                {"printed_document": PrintedDocument(id="A-1", issue_date=date(2026, 11, 19))},
                "only used with the MATBUDAN type",
            ),
            ({"profile": "HKSIRSALIYE"}, "TEMELIRSALIYE"),
            ({"type": "IADE"}, "SEVK"),
        ],
    )
    def test_rules(self, overrides: dict[str, Any], message: str) -> None:
        with pytest.raises(ValidationError, match=message):
            make_despatch(**overrides)

    def test_issue_and_despatch_times_are_required(self) -> None:
        data = make_despatch().model_dump()
        for field in ("issue_time", "actual_despatch_date", "actual_despatch_time"):
            broken = dict(data)
            del broken[field]
            with pytest.raises(ValidationError, match=field):
                DespatchAdvice.model_validate(broken)

    def test_matbudan(self) -> None:
        doc = make_despatch(
            type=DespatchAdviceType.MATBUDAN,
            printed_document=PrintedDocument(id="A-004512", issue_date=date(2026, 11, 19)),
        )
        assert doc.printed_document is not None

    def test_delivery_address_postal_code(self) -> None:
        no_postal = make_customer()  # conftest customer address has no postal code
        with pytest.raises(ValidationError, match="customer address needs a postal_code"):
            make_despatch(customer=no_postal)
        site = Address(city_subdivision="Çorlu", city="Tekirdağ", postal_code="59860")
        doc = make_despatch(customer=no_postal, delivery_address=site)
        assert doc.effective_delivery_address.postal_code == "59860"
        for bad in ("99999", "3433", "AB123"):
            with pytest.raises(ValidationError, match="must be a Turkish postal code"):
                make_despatch(delivery_address=site.model_copy(update={"postal_code": bad}))

    def test_line_rules(self) -> None:
        with pytest.raises(ValidationError, match="UN/ECE"):
            DespatchLine(name="Ürün", quantity=1, unit_code="adet")
        with pytest.raises(ValidationError):
            DespatchLine(name="Ürün", quantity=0)
        line = DespatchLine(name="Şeker", quantity=Decimal("2.5"), unit_code="TNE")
        assert line.order_line_id is None

    def test_unknown_field_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="Extra inputs"):
            make_despatch(plate="34 ABC 123")


class TestReceiptAdvice:
    def _receipt(self, **overrides: Any) -> ReceiptAdvice:
        data: dict[str, Any] = {
            "number": "YNT2026000000001",
            "uuid": "0B1C2D3E-4F5A-4B6C-8D7E-9F0A1B2C3D4E",
            "issue_date": date(2026, 11, 21),
            "despatch": DespatchAdviceReference(
                uuid="9A8B7C6D-5E4F-4A3B-8C2D-1E0F9A8B7C6D",
                number="IRS2026000000001",
                issue_date=date(2026, 11, 20),
            ),
            "supplier": make_supplier(),
            "customer": make_customer(),
            "lines": [ReceiptLine(name="Ürün", received_quantity=1)],
        }
        data.update(overrides)
        return ReceiptAdvice(**data)

    def test_minimal(self) -> None:
        receipt = self._receipt()
        assert receipt.type.value == "SEVK"
        assert receipt.lines[0].despatch_line_id is None

    @pytest.mark.parametrize(
        ("overrides", "message"),
        [
            ({"number": "YNT-1"}, "GİB format"),
            ({"issue_date": date(2026, 11, 19)}, "must not be earlier"),
            ({"actual_delivery_time": time(8, 0)}, "needs 'actual_delivery_date'"),
            ({"uuid": "9A8B7C6D-5E4F-4A3B-8C2D-1E0F9A8B7C6D"}, "its own uuid"),
            ({"type": "MATBUDAN"}, "SEVK"),
        ],
    )
    def test_rules(self, overrides: dict[str, Any], message: str) -> None:
        with pytest.raises(ValidationError, match=message):
            self._receipt(**overrides)

    def test_despatch_reference_is_checked(self) -> None:
        with pytest.raises(ValidationError, match="referenced despatch"):
            DespatchAdviceReference(
                uuid="9A8B7C6D-5E4F-4A3B-8C2D-1E0F9A8B7C6D",
                number="IRS2025000000001",
                issue_date=date(2026, 11, 20),
            )

    def test_line_rules(self) -> None:
        with pytest.raises(ValidationError, match="needs 'rejected_quantity'"):
            ReceiptLine(name="Kitap", received_quantity=1, reject_reason="Hasarlı")
        with pytest.raises(ValidationError):
            ReceiptLine(name="Kitap", received_quantity=-1)
        with pytest.raises(ValidationError):
            ReceiptLine(name="Kitap", received_quantity=1, short_quantity=0)
        line = ReceiptLine(
            name="Kitap", received_quantity=0, rejected_quantity=2, reject_reason="Hasarlı"
        )
        assert line.rejected_quantity == 2

    def test_from_despatch_accepts_everything(self) -> None:
        despatch = make_despatch(
            lines=[
                DespatchLine(name="Yağ", quantity=120, order_line_id="1", seller_item_id="Y-5"),
                DespatchLine(name="Şeker", quantity=Decimal("2.5"), unit_code="TNE"),
            ]
        )
        receipt = ReceiptAdvice.from_despatch(
            despatch,
            number="YNT2026000000002",
            issue_date=date(2026, 11, 21),
            actual_delivery_date=date(2026, 11, 21),
            notes=["Eksiksiz teslim alındı."],
        )
        assert receipt.despatch.uuid == despatch.uuid
        assert receipt.despatch.number == despatch.number
        assert receipt.supplier == despatch.supplier and receipt.customer == despatch.customer
        assert [(r.name, r.received_quantity, r.unit_code) for r in receipt.lines] == [
            ("Yağ", Decimal(120), "C62"),
            ("Şeker", Decimal("2.5"), "TNE"),
        ]
        assert [r.despatch_line_id for r in receipt.lines] == ["1", "2"]
        assert receipt.lines[0].order_line_id == "1"
        assert receipt.uuid != despatch.uuid
        assert receipt.notes == ["Eksiksiz teslim alındı."]
