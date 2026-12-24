#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import pytest

from wazuh_password import password_error


@pytest.mark.parametrize("value", ["Abcdefgh1.xy", "A" * 30 + "a1.", "Aa1." + "x" * 60, "Zz9_+:@%^=~-,.ab"])
def test_accepted(value):
    assert password_error(value) is None


@pytest.mark.parametrize("value", ["", "Aa1.xxxxxxx", "Aa1." + "x" * 61])
def test_length(value):
    assert password_error(value) == "password_length"


def test_length_limits():
    assert password_error("Aa1." + "x" * 8) is None
    assert password_error("Aa1." + "x" * 60) is None


@pytest.mark.parametrize("char", [" ", "!", "#", "$", "&", "*", "(", "/", "\\", '"', "'", "é", "\t", "|"])
def test_characters(char):
    assert password_error("Aa1.xxxxxxx" + char) == "password_characters"


@pytest.mark.parametrize("value,expected", [
    ("abcdefgh1.xy", "password_classes"),
    ("ABCDEFGH1.XY", "password_classes"),
    ("Abcdefghi.xy", "password_classes"),
    ("Abcdefgh1xyz", "password_classes"),
])
def test_missing_class(value, expected):
    assert password_error(value) == expected


@pytest.mark.parametrize("symbol", list(".,_+:@%^=~-"))
def test_each_symbol_is_a_class(symbol):
    assert password_error("Abcdefgh1xy" + symbol) is None
