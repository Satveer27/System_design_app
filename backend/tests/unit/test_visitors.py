from app.auth.visitors import VisitorSigner

SIGNER = VisitorSigner("test-only-" * 4)


def test_a_signed_value_in_an_unknown_shape_is_ignored() -> None:
    value = str(SIGNER.serializer.dumps({"pending_sign_in": "old format"}))

    assert SIGNER.read(value) is None
