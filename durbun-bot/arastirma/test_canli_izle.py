from canli_izle import dolum
def test_dolum():
    assert dolum([["10", "1"], ["11", "1"]], 2) == 10.5
    assert dolum([["10", "1"]], 2) is None      # defter yetmiyor: dolmuş sayılmaz
