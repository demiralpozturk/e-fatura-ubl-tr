"""Typed e-İrsaliye models (pydantic v2).

* :class:`DespatchAdvice` – e-İrsaliye / sevk irsaliyesi (UBL ``DespatchAdvice``)
* :class:`ReceiptAdvice` – İrsaliye Yanıtı, the receiver's answer (UBL ``ReceiptAdvice``)

Like :mod:`efatura_ubl_tr.models`, the models double as the JSON input format of the
``efatura irsaliye build`` and ``efatura irsaliye-yaniti build`` commands. Parties and
addresses reuse :class:`~efatura_ubl_tr.models.Party` and
:class:`~efatura_ubl_tr.models.Address`. Quantities are :class:`decimal.Decimal`; in JSON
prefer strings (``"12.5"``).

The business rules checked here mirror GİB's schematron for e-İrsaliye (driver or carrier
required, plate format, Turkish postal code of the delivery address, MATBUDAN reference …)
so that most mistakes are reported before the XML is built.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date, time
from decimal import Decimal
from pathlib import Path

from pydantic import Field, field_validator, model_validator

from .codes import DespatchAdviceType, DespatchProfile, ReceiptAdviceType
from .identifiers import is_valid_invoice_number, is_valid_tckn, is_valid_uuid, new_uuid
from .models import Address, DocumentReference, OrderReference, Party, _Model

__all__ = [
    "FOREIGN_PLATE_PATTERN",
    "PLATE_PATTERN",
    "POSTAL_CODE_PATTERN",
    "DespatchAdvice",
    "DespatchAdviceReference",
    "DespatchLine",
    "Driver",
    "PrintedDocument",
    "ReceiptAdvice",
    "ReceiptLine",
    "Shipment",
    "load_despatch",
    "load_receipt",
    "normalize_plate",
]

#: Turkish licence plate accepted by GİB for ``schemeID="PLAKA"`` / ``"DORSEPLAKA"``:
#: province code 01-81, letters, digits – without spaces (``34ABC123``).
PLATE_PATTERN = re.compile(r"^(0[1-9]|[1-7][0-9]|8[01])[A-Z]+[0-9]+$")
#: Foreign plate accepted by GİB for ``schemeID="YABANCIPLAKA"`` / ``"YABANCIDORSEPLAKA"``.
FOREIGN_PLATE_PATTERN = re.compile(r"^[A-Z0-9_-]+$")
#: Turkish postal code required by GİB for the delivery address (province 01-81 + 3 digits).
POSTAL_CODE_PATTERN = re.compile(r"^(0[1-9]|[1-7][0-9]|8[01])[0-9]{3}$")

_UNIT_CODE = re.compile(r"[A-Z0-9]{1,3}")


def normalize_plate(value: str) -> str:
    """Upper-case a licence plate and drop all spaces: ``"34 abc 123"`` -> ``"34ABC123"``."""
    return re.sub(r"\s+", "", value).upper()


def _check_unit_code(value: str) -> str:
    if not _UNIT_CODE.fullmatch(value):
        raise ValueError("unit_code must be a UN/ECE Rec 20 code such as C62, KGM, TNE")
    return value


def _check_number(number: str, issue_date: date, what: str) -> list[str]:
    if not is_valid_invoice_number(number):
        return [
            f"{what} number {number!r} must match GİB format ABC2026000000001 "
            "(3 chars + year + 9 digit sequence)"
        ]
    if int(number[3:7]) != issue_date.year:
        return [
            f"year in {what} number ({number[3:7]}) differs from issue_date year "
            f"({issue_date.year})"
        ]
    return []


def _check_uuid(value: str) -> str:
    if not is_valid_uuid(value):
        raise ValueError("uuid (ETTN) must look like 8-4-4-4-12 hexadecimal characters")
    return value.upper()


# -- e-İrsaliye (DespatchAdvice) ---------------------------------------------------------


class Driver(_Model):
    """A driver of the vehicle (``cac:ShipmentStage/cac:DriverPerson``).

    ``national_id`` goes to ``cbc:NationalityID``: the driver's TCKN (checked with the
    official checksum) or, for foreign drivers, a passport / ID number containing letters.
    """

    first_name: str = Field(min_length=1, description="Ad (cbc:FirstName)")
    family_name: str = Field(min_length=1, description="Soyad (cbc:FamilyName)")
    national_id: str = Field(
        min_length=1, description="TCKN (cbc:NationalityID); yabancı sürücüde pasaport no"
    )
    title: str | None = Field(None, description="Görev, ör. 'Şoför' (cbc:Title)")
    skip_id_checksum: bool = Field(
        False, description="TCKN checksum kontrolünü atla (yalnızca test için)"
    )

    @model_validator(mode="after")
    def _check_national_id(self) -> Driver:
        nid = self.national_id
        if re.search(r"\s", nid):
            raise ValueError("national_id must not contain spaces")
        if nid.isascii() and nid.isdigit() and not self.skip_id_checksum and not is_valid_tckn(nid):
            raise ValueError(
                f"invalid driver TCKN {nid!r} (11 digits, checksum failed); foreign drivers "
                "use a passport / ID number"
            )
        return self

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.family_name}"


class Shipment(_Model):
    """Transport details of an e-İrsaliye (``cac:Shipment``).

    GİB requires a driver (with the vehicle plate) **or** a carrier company, or both.
    Plates may be written with spaces (``"34 ABC 123"``); they are stored and written to
    the XML without spaces (``34ABC123``) as GİB's schematron requires.
    """

    id: str | None = Field(
        None, description="Gönderi no (cbc:ID); boşsa GİB örneklerindeki gibi boş yazılır"
    )
    vehicle_plate: str | None = Field(
        None, description="Araç plakası (cbc:LicensePlateID), ör. '34 ABC 123'"
    )
    trailer_plates: list[str] = Field(
        default_factory=list, description="Dorse plakaları (cac:TransportEquipment/cbc:ID)"
    )
    foreign_plates: bool = Field(
        False, description="Yabancı plaka: YABANCIPLAKA / YABANCIDORSEPLAKA şeması"
    )
    drivers: list[Driver] = Field(default_factory=list, description="Sürücüler")
    carrier: Party | None = Field(None, description="Taşıyıcı firma (cac:CarrierParty)")
    gross_weight_kg: Decimal | None = Field(
        None, gt=0, description="Brüt ağırlık, kg (cbc:GrossWeightMeasure)"
    )
    goods_value: Decimal | None = Field(
        None, ge=0, description="Malların toplam bedeli, bilgi amaçlı (cac:GoodsItem)"
    )
    goods_value_currency: str = Field("TRY", description="goods_value para birimi (ISO 4217)")

    @field_validator("vehicle_plate")
    @classmethod
    def _normalize_vehicle(cls, v: str | None) -> str | None:
        return normalize_plate(v) if v else None

    @field_validator("trailer_plates")
    @classmethod
    def _normalize_trailers(cls, v: list[str]) -> list[str]:
        return [normalize_plate(p) for p in v]

    @field_validator("goods_value_currency")
    @classmethod
    def _currency(cls, v: str) -> str:
        if not re.fullmatch(r"[A-Z]{3}", v):
            raise ValueError("goods_value_currency must be an ISO 4217 code such as TRY")
        return v

    @model_validator(mode="after")
    def _business_rules(self) -> Shipment:
        errors: list[str] = []
        pattern, example = (
            (FOREIGN_PLATE_PATTERN, "letters, digits, '-' or '_'")
            if self.foreign_plates
            else (PLATE_PATTERN, "province code 01-81 + letters + digits, e.g. 34 ABC 123")
        )
        plates = [self.vehicle_plate] if self.vehicle_plate else []
        for plate in [*plates, *self.trailer_plates]:
            if not pattern.fullmatch(plate):
                errors.append(f"invalid plate {plate!r} ({example})")
        if not self.drivers and self.carrier is None:
            errors.append("give at least one driver or a carrier company (GİB rule)")
        if self.drivers and not self.vehicle_plate:
            errors.append("'vehicle_plate' is required when drivers are given (GİB rule)")
        if errors:
            raise ValueError("; ".join(errors))
        return self

    @property
    def plate_scheme(self) -> str:
        return "YABANCIPLAKA" if self.foreign_plates else "PLAKA"

    @property
    def trailer_scheme(self) -> str:
        return "YABANCIDORSEPLAKA" if self.foreign_plates else "DORSEPLAKA"


class DespatchLine(_Model):
    """One e-İrsaliye line (``cac:DespatchLine``)."""

    name: str = Field(min_length=1, description="Mal adı (cac:Item/cbc:Name)")
    quantity: Decimal = Field(gt=0, description="Sevk edilen miktar (cbc:DeliveredQuantity)")
    unit_code: str = Field("C62", description="UN/ECE Rec 20 birim kodu (C62 = adet)")
    order_line_id: str | None = Field(
        None, description="Sipariş satır no (cac:OrderLineReference/cbc:LineID)"
    )
    description: str | None = None
    note: str | None = None
    seller_item_id: str | None = Field(None, description="Satıcı ürün kodu")
    buyer_item_id: str | None = Field(None, description="Alıcı ürün kodu")
    brand: str | None = None
    model: str | None = None

    @field_validator("unit_code")
    @classmethod
    def _unit_code(cls, v: str) -> str:
        return _check_unit_code(v)


class PrintedDocument(_Model):
    """The pre-printed paper irsaliye (matbu belge) behind a ``MATBUDAN`` e-İrsaliye.

    Written as ``cac:AdditionalDocumentReference`` with ``cbc:DocumentType`` ``MATBU``.
    """

    id: str = Field(min_length=1, description="Matbu irsaliye seri-sıra no")
    issue_date: date = Field(description="Matbu irsaliye tarihi")


class DespatchAdvice(_Model):
    """A UBL-TR e-İrsaliye (``DespatchAdvice``).

    Build the XML with :meth:`to_xml`. ``delivery_address`` defaults to the customer's
    address; GİB requires it to carry a Turkish postal code.
    """

    number: str = Field(description="İrsaliye no, ör. ABC2026000000001")
    uuid: str = Field(default_factory=new_uuid, description="ETTN (UUID)")
    issue_date: date
    issue_time: time = Field(description="Düzenleme saati (zorunlu)")
    profile: DespatchProfile = DespatchProfile.TEMELIRSALIYE
    type: DespatchAdviceType = DespatchAdviceType.SEVK
    supplier: Party = Field(description="Gönderen (cac:DespatchSupplierParty)")
    customer: Party = Field(description="Alıcı (cac:DeliveryCustomerParty)")
    buyer: Party | None = Field(
        None, description="Alıcıdan farklıysa malları satın alan (cac:BuyerCustomerParty)"
    )
    seller: Party | None = Field(
        None, description="Gönderenden farklıysa malları satan (cac:SellerSupplierParty)"
    )
    despatch_contact: str | None = Field(
        None, description="Teslim eden kişi (cac:DespatchContact/cbc:Name)"
    )
    actual_despatch_date: date = Field(description="Fiili sevk tarihi (cbc:ActualDespatchDate)")
    actual_despatch_time: time = Field(description="Fiili sevk saati (cbc:ActualDespatchTime)")
    delivery_address: Address | None = Field(
        None, description="Teslimat adresi; boşsa alıcının adresi kullanılır"
    )
    shipment: Shipment
    order_references: list[OrderReference] = Field(default_factory=list)
    printed_document: PrintedDocument | None = Field(
        None, description="MATBUDAN tipinde matbu irsaliye bilgisi (zorunlu)"
    )
    additional_documents: list[DocumentReference] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    lines: list[DespatchLine] = Field(min_length=1)

    @field_validator("uuid")
    @classmethod
    def _uuid(cls, v: str) -> str:
        return _check_uuid(v)

    @model_validator(mode="after")
    def _business_rules(self) -> DespatchAdvice:
        errors = _check_number(self.number, self.issue_date, "despatch")
        if self.type is DespatchAdviceType.MATBUDAN and self.printed_document is None:
            errors.append(
                "MATBUDAN despatch advices need 'printed_document' (matbu irsaliye no and date)"
            )
        if self.type is not DespatchAdviceType.MATBUDAN and self.printed_document is not None:
            errors.append("'printed_document' is only used with the MATBUDAN type")
        address = self.effective_delivery_address
        source = "delivery_address" if self.delivery_address else "customer address"
        if not address.postal_code:
            errors.append(
                f"{source} needs a postal_code: GİB requires a Turkish postal code in "
                "cac:DeliveryAddress (set 'delivery_address' or the customer's postal_code)"
            )
        elif not POSTAL_CODE_PATTERN.fullmatch(address.postal_code):
            errors.append(
                f"{source} postal_code {address.postal_code!r} must be a Turkish postal code "
                "(5 digits starting with a province code 01-81, e.g. 34742)"
            )
        if not address.country:
            errors.append(f"{source} needs a country name")
        if errors:
            raise ValueError("; ".join(errors))
        return self

    @property
    def effective_delivery_address(self) -> Address:
        """``delivery_address`` or, if not given, the customer's address."""
        return self.delivery_address or self.customer.address

    def to_xml(self, *, pretty: bool = True) -> bytes:
        """Serialize to UBL-TR 1.2 ``DespatchAdvice`` XML (UTF-8 bytes, unsigned)."""
        from .despatch_xml import build_despatch_xml

        return build_despatch_xml(self, pretty=pretty)

    @classmethod
    def from_json(cls, data: str | bytes) -> DespatchAdvice:
        return cls.model_validate_json(data)


# -- İrsaliye Yanıtı (ReceiptAdvice) -----------------------------------------------------


class DespatchAdviceReference(_Model):
    """The e-İrsaliye answered by an İrsaliye Yanıtı.

    Following GİB's guide, the ETTN goes to ``cac:DespatchDocumentReference/cbc:ID`` and the
    irsaliye number to an ``cac:AdditionalDocumentReference`` (type code
    ``DespatchAdviceID``), as in GİB's sample responses.
    """

    uuid: str = Field(description="İrsaliyenin ETTN'si (UUID)")
    number: str = Field(description="İrsaliye no, ör. ABC2026000000001")
    issue_date: date = Field(description="İrsaliye tarihi")

    @field_validator("uuid")
    @classmethod
    def _uuid(cls, v: str) -> str:
        return _check_uuid(v)

    @model_validator(mode="after")
    def _number(self) -> DespatchAdviceReference:
        errors = _check_number(self.number, self.issue_date, "referenced despatch")
        if errors:
            raise ValueError("; ".join(errors))
        return self


class ReceiptLine(_Model):
    """One İrsaliye Yanıtı line (``cac:ReceiptLine``): what was received / rejected."""

    name: str = Field(min_length=1, description="Mal adı (cac:Item/cbc:Name)")
    unit_code: str = Field("C62", description="UN/ECE Rec 20 birim kodu")
    received_quantity: Decimal = Field(
        ge=0, description="Teslim alınan miktar (cbc:ReceivedQuantity)"
    )
    rejected_quantity: Decimal | None = Field(
        None, gt=0, description="Kabul edilmeyen miktar (cbc:RejectedQuantity)"
    )
    reject_reason: str | None = Field(None, description="Red sebebi (cbc:RejectReason)")
    short_quantity: Decimal | None = Field(
        None, gt=0, description="Eksik gelen miktar (cbc:ShortQuantity)"
    )
    oversupply_quantity: Decimal | None = Field(
        None, gt=0, description="Fazla gelen miktar (cbc:OversupplyQuantity)"
    )
    despatch_line_id: str | None = Field(
        None, description="Yanıtlanan irsaliye satır no; boşsa bu satırın sıra numarası"
    )
    order_line_id: str | None = Field(None, description="Sipariş satır no")
    note: str | None = None
    seller_item_id: str | None = Field(None, description="Satıcı ürün kodu")

    @field_validator("unit_code")
    @classmethod
    def _unit_code(cls, v: str) -> str:
        return _check_unit_code(v)

    @model_validator(mode="after")
    def _reason(self) -> ReceiptLine:
        if self.reject_reason and self.rejected_quantity is None:
            raise ValueError("'reject_reason' needs 'rejected_quantity'")
        return self


class ReceiptAdvice(_Model):
    """A UBL-TR İrsaliye Yanıtı (``ReceiptAdvice``), issued by the receiver of the goods.

    Use :meth:`from_despatch` to accept every line of an e-İrsaliye in full.
    """

    number: str = Field(description="Yanıt no, ör. ABC2026000000001")
    uuid: str = Field(default_factory=new_uuid, description="ETTN (UUID)")
    issue_date: date
    issue_time: time | None = None
    profile: DespatchProfile = DespatchProfile.TEMELIRSALIYE
    type: ReceiptAdviceType = ReceiptAdviceType.SEVK
    despatch: DespatchAdviceReference = Field(description="Yanıtlanan e-İrsaliye")
    supplier: Party = Field(description="İrsaliyeyi gönderen (cac:DespatchSupplierParty)")
    customer: Party = Field(
        description="Malları teslim alan, yanıtı düzenleyen (cac:DeliveryCustomerParty)"
    )
    delivery_contact: str | None = Field(
        None, description="Teslim alan kişi (cac:DeliveryContact/cbc:Name)"
    )
    actual_delivery_date: date | None = Field(
        None, description="Fiili teslim tarihi (cbc:ActualDeliveryDate)"
    )
    actual_delivery_time: time | None = Field(
        None, description="Fiili teslim saati (cbc:ActualDeliveryTime)"
    )
    order_references: list[OrderReference] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    lines: list[ReceiptLine] = Field(min_length=1)

    @field_validator("uuid")
    @classmethod
    def _uuid(cls, v: str) -> str:
        return _check_uuid(v)

    @model_validator(mode="after")
    def _business_rules(self) -> ReceiptAdvice:
        errors = _check_number(self.number, self.issue_date, "receipt advice")
        if self.despatch.issue_date > self.issue_date:
            errors.append("issue_date must not be earlier than the despatch advice's issue_date")
        if self.actual_delivery_time is not None and self.actual_delivery_date is None:
            errors.append("'actual_delivery_time' needs 'actual_delivery_date'")
        if self.despatch.uuid == self.uuid:
            errors.append("the receipt advice needs its own uuid (ETTN), not the despatch's")
        if errors:
            raise ValueError("; ".join(errors))
        return self

    @classmethod
    def from_despatch(
        cls,
        despatch: DespatchAdvice,
        *,
        number: str,
        issue_date: date,
        issue_time: time | None = None,
        uuid: str | None = None,
        actual_delivery_date: date | None = None,
        actual_delivery_time: time | None = None,
        notes: Iterable[str] = (),
    ) -> ReceiptAdvice:
        """Build a response that accepts every line of *despatch* in full."""
        lines = [
            ReceiptLine(
                name=line.name,
                unit_code=line.unit_code,
                received_quantity=line.quantity,
                despatch_line_id=str(index),
                order_line_id=line.order_line_id,
                seller_item_id=line.seller_item_id,
            )
            for index, line in enumerate(despatch.lines, start=1)
        ]
        return cls(
            number=number,
            uuid=uuid or new_uuid(),
            issue_date=issue_date,
            issue_time=issue_time,
            profile=despatch.profile,
            despatch=DespatchAdviceReference(
                uuid=despatch.uuid, number=despatch.number, issue_date=despatch.issue_date
            ),
            supplier=despatch.supplier,
            customer=despatch.customer,
            actual_delivery_date=actual_delivery_date,
            actual_delivery_time=actual_delivery_time,
            order_references=list(despatch.order_references),
            notes=list(notes),
            lines=lines,
        )

    def to_xml(self, *, pretty: bool = True) -> bytes:
        """Serialize to UBL-TR 1.2 ``ReceiptAdvice`` XML (UTF-8 bytes, unsigned)."""
        from .despatch_xml import build_receipt_xml

        return build_receipt_xml(self, pretty=pretty)

    @classmethod
    def from_json(cls, data: str | bytes) -> ReceiptAdvice:
        return cls.model_validate_json(data)


def load_despatch(path: str | Path) -> DespatchAdvice:
    """Load a :class:`DespatchAdvice` from a JSON file (UTF-8)."""
    return DespatchAdvice.model_validate_json(Path(path).read_bytes())


def load_receipt(path: str | Path) -> ReceiptAdvice:
    """Load a :class:`ReceiptAdvice` from a JSON file (UTF-8)."""
    return ReceiptAdvice.model_validate_json(Path(path).read_bytes())
