from qa_utils import cobalt_demo_qa_status, linac_demo_qa_status


def test_linac_demo_qa_ranges_and_failed_interlock():
    checks = linac_demo_qa_status(100, 1.5, 1, 0.5, 0.5, True, True, True)
    assert all(checks.values())

    failed = linac_demo_qa_status(100, 1.5, 1, 0.5, 0.5, False, True, True)
    assert not failed["Door Interlock"]
    assert not all(failed.values())


def test_cobalt_demo_qa_compares_rate_with_expected_value():
    checks = cobalt_demo_qa_status(1.95, 2.0, 0.5, 1, 0.5, True, True, True, True)
    assert all(checks.values())

    failed = cobalt_demo_qa_status(1.8, 2.0, 0.5, 1, 0.5, True, True, True, True)
    assert not failed["Output"]
