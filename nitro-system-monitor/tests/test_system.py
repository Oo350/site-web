from nitro_monitor.system import format_bytes, format_percent


def test_formatters_handle_missing_values() -> None:
    assert format_bytes(None) == "Non disponible"
    assert format_percent(None) == "Non disponible"
    assert format_bytes(1024) == "1.00 Ko"
    assert format_percent(12.5) == "12.5 %"
