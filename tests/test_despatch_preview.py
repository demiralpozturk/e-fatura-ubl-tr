"""HTML preview of e-İrsaliye (DespatchAdvice) and İrsaliye Yanıtı (ReceiptAdvice)."""

from __future__ import annotations

from pathlib import Path

import pytest

from efatura_ubl_tr import (
    DespatchLine,
    Shipment,
    load_despatch,
    load_receipt,
    render_despatch_html,
    render_html,
    render_receipt_html,
)

from .conftest import DESPATCH_EXAMPLE_FILES, RECEIPT_EXAMPLE_FILES, make_despatch, make_driver


def _example(files: list[Path], fragment: str) -> Path:
    return next(p for p in files if fragment in p.name)


@pytest.mark.parametrize("path", DESPATCH_EXAMPLE_FILES, ids=lambda p: Path(p).stem)
def test_every_despatch_example_renders(path: Path) -> None:
    doc = load_despatch(path)
    page = render_despatch_html(doc)
    assert page.startswith("<!doctype html>")
    assert page == render_html(doc.to_xml())  # render_html detects the document type
    assert "e-İRSALİYE" in page
    assert doc.number in page and doc.uuid in page
    assert "resmî belge görüntüsü değildir" in page
    assert "Teslimat Adresi" in page and "Taşıma Bilgileri" in page


@pytest.mark.parametrize("path", RECEIPT_EXAMPLE_FILES, ids=lambda p: Path(p).stem)
def test_every_receipt_example_renders(path: Path) -> None:
    doc = load_receipt(path)
    page = render_receipt_html(doc)
    assert page == render_html(doc.to_xml())
    assert "İRSALİYE YANITI" in page
    assert doc.number in page and doc.uuid in page
    assert doc.despatch.number in page and doc.despatch.uuid in page


def test_own_vehicle_details() -> None:
    page = render_despatch_html(load_despatch(_example(DESPATCH_EXAMPLE_FILES, "kendi-araci")))
    assert "34 ABC 123" in page  # written as 34ABC123 in the XML, formatted for reading
    assert "34 XYZ 789" in page
    assert "Ahmet Örnek (11111111110)" in page
    assert "Kemalpaşa Deposu" in page and "35730 Kemalpaşa / İzmir" in page
    assert "1.480 Kilogram" in page
    assert "120 Adet" in page and "500 Kilogram" in page and "40 Karton" in page
    assert "50 kg&#x27;lık çuvallarda" in page  # description below the item name
    assert "Sipariş Satırı</th>" in page and "Ürün Kodu</th>" in page
    assert "Teslim Eden:</span> Sevkiyat Sorumlusu" in page
    assert "Fiili Sevk Saati</th><td>09:00:00" in page
    assert "SIP-2026-1187 / 20.11.2026" in page
    assert "Gönderen" in page and "Alıcı" in page


def test_carrier_and_drivers() -> None:
    page = render_despatch_html(load_despatch(_example(DESPATCH_EXAMPLE_FILES, "tasiyici")))
    assert "Taşıyıcı" in page and "Kuzey Deneme Lojistik A.Ş." in page
    assert "VKN 7777777770" in page
    assert page.count("<dt>Sürücü</dt>") == 2
    assert "12.775,00 TRY" in page


def test_matbudan() -> None:
    page = render_despatch_html(load_despatch(_example(DESPATCH_EXAMPLE_FILES, "matbudan")))
    assert "İrsaliye Tipi</th><td>Matbudan" in page
    assert "Matbu İrsaliye</th><td>A-004512 / 23.11.2026" in page
    assert "40 Torba" in page and "2,5 Ton" in page
    assert "Elif Örnek" in page  # TCKN customer
    assert "Araç Plakası" not in page  # carrier only


def test_partial_rejection() -> None:
    page = render_receipt_html(load_receipt(_example(RECEIPT_EXAMPLE_FILES, "kismi-red")))
    assert "Reddedilen</th>" in page and "Red Sebebi</th>" in page
    assert "Kapak hasarlı" in page
    assert "2 kalemden 1 kalemde red var" in page
    assert "Teslim Saati</th><td>16:45:00" in page
    assert "Eksik</th>" not in page  # optional columns hidden when unused


def test_full_acceptance() -> None:
    page = render_receipt_html(load_receipt(_example(RECEIPT_EXAMPLE_FILES, "tam-kabul")))
    assert "3 kalemin tamamı kabul edildi" in page
    assert "Reddedilen</th>" not in page
    assert "Teslim Alan Kişi:</span> Mal Kabul Birimi" in page


def test_optional_columns_and_escaping() -> None:
    doc = make_despatch([DespatchLine(name="<script>alert(1)</script>", quantity=1)])
    page = render_despatch_html(doc)
    assert "<script>alert" not in page and "&lt;script&gt;" in page
    assert "Ürün Kodu</th>" not in page and "Sipariş Satırı</th>" not in page


def test_foreign_plate_is_not_reformatted() -> None:
    doc = make_despatch(
        shipment=Shipment(
            vehicle_plate="B-XY 1234",
            foreign_plates=True,
            drivers=[make_driver(national_id="P1234567")],
        )
    )
    page = render_despatch_html(doc)
    assert "B-XY1234" in page
    assert "Ahmet Örnek (P1234567)" in page


def test_render_from_file(tmp_path: Path) -> None:
    target = tmp_path / "irsaliye.xml"
    target.write_bytes(make_despatch().to_xml())
    assert "IRS2026000000001" in render_html(target)
    assert "IRS2026000000001" in render_html(str(target))
