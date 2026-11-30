from __future__ import annotations

import os
from datetime import date, time
from pathlib import Path
from typing import Any

import pytest

from efatura_ubl_tr import (
    Address,
    DespatchAdvice,
    DespatchLine,
    Driver,
    Invoice,
    InvoiceLine,
    Party,
    Shipment,
)
from efatura_ubl_tr.validation import SchemaPackage, find_package

_GIB_PACKAGE = find_package()

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"
EXAMPLE_FILES = sorted(EXAMPLES_DIR.glob("*.json"))
DESPATCH_EXAMPLE_FILES = sorted((EXAMPLES_DIR / "irsaliye").glob("*.json"))
RECEIPT_EXAMPLE_FILES = sorted((EXAMPLES_DIR / "irsaliye-yaniti").glob("*.json"))


def make_supplier(**overrides: Any) -> Party:
    data: dict[str, Any] = {
        "vkn": "1234567890",
        "name": "Anadolu Örnek Yazılım A.Ş.",
        "tax_office": "Kozyatağı",
        "address": Address(city_subdivision="Kadıköy", city="İstanbul", street="Örnek Cd."),
    }
    data.update(overrides)
    return Party(**data)


def make_customer(**overrides: Any) -> Party:
    data: dict[str, Any] = {
        "vkn": "9876543217",
        "name": "Boğaziçi Deneme Ticaret Ltd. Şti.",
        "tax_office": "Beşiktaş",
        "address": Address(city_subdivision="Beşiktaş", city="İstanbul"),
    }
    data.update(overrides)
    return Party(**data)


def make_invoice(lines: list[InvoiceLine] | None = None, **overrides: Any) -> Invoice:
    data: dict[str, Any] = {
        "number": "ABC2026000000001",
        "uuid": "4E8F2C1A-7B3D-4F6E-9A21-5C0D8E7F6A10",
        "issue_date": date(2026, 11, 20),
        "supplier": make_supplier(),
        "customer": make_customer(),
        "lines": lines or [InvoiceLine(name="Ürün", quantity=1, unit_price=100)],
    }
    data.update(overrides)
    return Invoice(**data)


def make_driver(**overrides: Any) -> Driver:
    data: dict[str, Any] = {
        "first_name": "Ahmet",
        "family_name": "Örnek",
        "national_id": "11111111110",
        "title": "Şoför",
    }
    data.update(overrides)
    return Driver(**data)


def make_despatch(lines: list[DespatchLine] | None = None, **overrides: Any) -> DespatchAdvice:
    """A minimal valid e-İrsaliye (own vehicle, one driver, delivery to the customer)."""
    data: dict[str, Any] = {
        "number": "IRS2026000000001",
        "uuid": "9A8B7C6D-5E4F-4A3B-8C2D-1E0F9A8B7C6D",
        "issue_date": date(2026, 11, 20),
        "issue_time": time(9, 0),
        "supplier": make_supplier(),
        "customer": make_customer(
            address=Address(city_subdivision="Beşiktaş", city="İstanbul", postal_code="34330")
        ),
        "actual_despatch_date": date(2026, 11, 20),
        "actual_despatch_time": time(9, 30),
        "shipment": Shipment(vehicle_plate="34 ABC 123", drivers=[make_driver()]),
        "lines": [DespatchLine(name="Ürün", quantity=1)] if lines is None else lines,
    }
    data.update(overrides)
    return DespatchAdvice(**data)


@pytest.fixture
def invoice_factory() -> Any:
    return make_invoice


@pytest.fixture(scope="session")
def package() -> SchemaPackage:
    """GİB's XSD + schematron package from the local cache.

    Tests using it are skipped when the package is not cached (run ``efatura schemas
    fetch``); ``EFATURA_REQUIRE_GIB=1`` turns a missing package into a failure (CI).
    """
    if _GIB_PACKAGE is None:
        if os.environ.get("EFATURA_REQUIRE_GIB") == "1":
            pytest.fail("GİB schema package is required but not cached")
        pytest.skip("GİB schema package not cached (run `efatura schemas fetch`)")
    return _GIB_PACKAGE
