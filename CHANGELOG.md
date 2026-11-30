# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project follows
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-11-30 (not published to PyPI yet)

### Added

- **e-İrsaliye** (`DespatchAdvice`): profile `TEMELIRSALIYE`, types `SEVK` and `MATBUDAN`;
  despatch supplier / delivery customer and optional buyer / seller parties; shipment with
  vehicle and trailer plates (Turkish or foreign), drivers, carrier company, gross weight and
  goods value; delivery address; actual despatch date/time; order references; notes; lines
  with UN/ECE Rec 20 unit codes and order line references. Model rules mirror GİB's
  e-İrsaliye schematron.
- **İrsaliye Yanıtı** (`ReceiptAdvice`): received / rejected (with reason) / short /
  oversupply quantities, actual delivery date/time, `ReceiptAdvice.from_despatch()`.
- UBL-TR 1.2.1 XML for both documents (`build_despatch_xml`, `build_receipt_xml`).
- Validation of e-İrsaliye documents against GİB's official XSD + schematron. They ship in
  the packages that were already downloaded, so there is no new download. `validate_xml()`
  picks the XSD from the root element. `ValidationResult.document_type` is new and also
  appears in `efatura validate --json`.
- HTML preview for e-İrsaliye and İrsaliye Yanıtı (original template; GİB's XSLT is not
  used). `render_html()` detects the document type.
- CLI: `efatura irsaliye build|validate|preview` and
  `efatura irsaliye-yaniti build|validate|preview`. `efatura validate` / `preview` accept
  all three document types.
- Five fictional examples in `examples/irsaliye/` and `examples/irsaliye-yaniti/`. CI builds,
  validates and previews them on every run.

### Changed

- The validation summary line names the document type, e.g.
  `VALID Invoice (XSD + schematron - GİB UBL-TR 1.2.1)`.

### Fixed

- Schematron: schemas bound to XSLT 1.0 (GİB's declare no `queryBinding`) are now evaluated
  in XPath 1.0 compatibility mode. e-İrsaliye documents with two drivers (including GİB's own
  samples) used to produce false `XPTY0004` XPath errors. Invoice results are unchanged.

## [0.1.0] - 2026-11-27 (not published to PyPI yet)

### Added

- Typed invoice models (pydantic v2) for parties, lines, discounts/surcharges, KDV, ÖTV-style
  line taxes, KDV withholding (tevkifat), exemptions, özel matrah, references, payment means/terms,
  multi-currency with exchange rate.
- Profiles `TEMELFATURA`, `TICARIFATURA`, `EARSIVFATURA`; invoice types `SATIS`, `IADE`,
  `TEVKIFAT`, `ISTISNA` (full) and `IHRACKAYITLI`, `OZELMATRAH` (experimental).
- `Decimal` calculations with documented per-line `ROUND_HALF_UP` rounding.
- Turkish amount in words ("Yalnız: … Türk Lirası … Kuruş").
- VKN / TCKN checksum validation, invoice number and ETTN helpers.
- UBL-TR 1.2 XML builder following GİB's UBL-TR 1.2.1 element order.
- Validation against GİB's official XSD + schematron, downloaded at runtime into a local cache,
  with a built-in XPath 2.0 schematron interpreter.
- Self-written HTML preview renderer.
- `efatura` CLI: `build`, `validate`, `preview`, `schemas`, `words`, `check-id`.
- Nine fictional example invoices; GitHub Actions CI on Ubuntu and Windows.
