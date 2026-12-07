from kliqo.claude_session import KEY_PATTERN, UUID_PATTERN, read_quotas


def test_invalid_key_is_rejected_before_any_network_request():
    readings, message = read_quotas("chave-invalida")
    assert readings == {} and "sessionKey" in message


def test_invalid_organization_is_rejected_before_any_network_request():
    readings, message = read_quotas("sk-ant-sid01-" + "x" * 20, "nao-e-uuid")
    assert readings == {} and "UUID" in message


def test_patterns():
    assert KEY_PATTERN.fullmatch("sk-ant-sid01-" + "a" * 20)
    assert not KEY_PATTERN.fullmatch("sk-ant-api03-" + "a" * 20)
    assert UUID_PATTERN.fullmatch("123e4567-e89b-12d3-a456-426614174000")
