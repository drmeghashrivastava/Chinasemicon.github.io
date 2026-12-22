from datetime import date

import pymupdf
import pytest

from chinasemicon import pdf
from chinasemicon.extractors import comtrade, worldbank


def trade_row(**changes):
    return {"cmdCode": "8542", "classificationCode": "H6", "flowCode": "M", "period": "2023",
            "reporterISO": "CHN", "reporterCode": 156, "partnerCode": 0, "partnerISO": "W00",
            "partner2Code": 0, "motCode": 0, "customsCode": "C00", "isReported": False,
            "isAggregate": True, "qtyUnitAbbr": "u", "qty": 0.0, "isQtyEstimated": True,
            "netWgt": 0.0, "isNetWgtEstimated": True, "primaryValue": 350138570686.0, **changes}


def test_comtrade_keeps_totals_only():
    [r] = comtrade.parse({"error": "", "data": [trade_row(), trade_row(motCode=1000)]}, {"8542"})
    assert r["counterparty_id"] == "WLD" and r["hs_edition"] == "HS2022"
    assert r["value_original"] == "350138570686.0"


@pytest.mark.parametrize("payload, message", [
    ({"error": "", "data": [trade_row()] * 500}, "cap"),
    ({"error": "quota", "data": []}, "quota"),
    ({"error": "", "data": [trade_row(cmdCode="85")]}, "asked for"),
    ({"error": "", "data": [trade_row(classificationCode="H3")]}, "unsupported")])
def test_comtrade_refuses_unreliable_responses(payload, message):
    with pytest.raises(ValueError, match=message):
        comtrade.parse(payload, {"8542"})


def test_comtrade_quantities_for_total_imports_only():
    row = trade_row(qty=100.0, isQtyEstimated=False, netWgt=5.5)
    records = comtrade.parse({"error": "", "data": [
        row, {**row, "flowCode": "X"}, {**row, "partnerCode": 410, "partnerISO": "KOR"}]}, {"8542"})
    assert [(r["variable_id"], r["basis"]) for r in records] == [
        ("trade_import_value", "reported"), ("trade_import_quantity", "reported"),
        ("trade_import_weight", "estimated"), ("trade_export_value", "reported"),
        ("trade_import_value", "reported")]


def test_comtrade_separates_partners_sharing_a_label():
    rows = [trade_row(partnerCode=c, partnerISO="A79") for c in (473, 636)]
    records = comtrade.parse({"error": "", "data": rows}, {"8542"})
    assert [r["counterparty_id"] for r in records] == ["A79", "A79_636"]


def test_comtrade_splits_batches_at_the_cap(root, monkeypatch):
    asked = []

    class Response:
        def __init__(self, codes):
            rows = [trade_row(cmdCode=c) for c in codes]
            self.payload = {"error": "", "data": rows * (500 if len(codes) > 2 else 1)}
            self.content = str(codes).encode()
            self.url = "https://example.org/" + "-".join(codes)

        def json(self):
            return self.payload

    def get(url, params, api):
        asked.append(params["cmdCode"].split(","))
        return Response(asked[-1])

    monkeypatch.setattr(comtrade.http, "get", get)
    codes = ["854231", "854232", "854233", "854239"]
    results = list(comtrade.collect(root, "t", codes=codes, year=2023, partner=None))
    assert asked == [codes, codes[:2], codes[2:]]
    assert sum(r["added"] for r in results) == 4


def test_worldbank_keeps_published_digits_and_skips_gaps():
    row = '{"countryiso3code":"CHN","date":"%s","value":%s}'
    text = '[{"pages":1,"lastupdated":"2026-12-16"},[%s,%s]]' % (
        row % ("2023", "18270356654533.2"), row % ("2026", "null"))
    updated, records = worldbank.parse(text, "NY.GDP.MKTP.CD")
    assert updated == date(2026, 12, 16)
    assert [r["value_original"] for r in records] == ["18270356654533.2"]


def test_pdf_search_and_chinese_ocr(tmp_path):
    path = tmp_path / "report.pdf"
    with pymupdf.open() as doc:
        lines = ["营业收入 22,079", "主要会计数据和财务指标", "单位：人民币万元"]
        doc.new_page().insert_text((72, 100), lines, fontname="china-s", fontsize=20)
        image = doc[0].get_pixmap(dpi=200)
        scanned = doc.new_page()
        scanned.insert_image(scanned.rect, pixmap=image)
        doc.save(path)
    assert [page for page, _ in pdf.find(path, "营业 收入")] == [1]
    assert pdf.pages_without_text(path) == [2]
    text = pdf.page_text(path, 2, ocr=True).replace(" ", "")
    assert "营业收入" in text and "22,079" in text
