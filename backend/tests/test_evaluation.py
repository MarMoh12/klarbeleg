from invoices import ai
from invoices.evaluation import cases, compare


def test_test_set_has_twenty_varied_invoices():
    all_cases = cases()
    assert len(all_cases) == 20
    assert {case.kind for case in all_cases} == {"pdf", "scan", "photo"}
    assert len({case.truth.number for case in all_cases}) == 20


def test_digital_pdfs_contain_their_values_and_scans_do_not():
    for case in cases():
        if case.kind == "pdf":
            assert case.truth.number in ai.page_text(case.content), case.name
        if case.kind == "scan":
            assert ai.page_text(case.content) == "", case.name


def test_comparison_counts_exact_matches_only():
    case = cases()[0]
    assert all(compare(case.truth, case.truth).values())
    assert not any(compare(case.truth, None).values())
