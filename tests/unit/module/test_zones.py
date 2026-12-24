#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json
import os
import stat

import wazuh_zones as zones


def test_customer_of_no_group():
    assert zones.customer_of([]) == ""
    assert zones.customer_of(None) == ""


def test_customer_of_default_only():
    assert zones.customer_of(["default"]) == ""


def test_customer_of_drops_default():
    assert zones.customer_of(["default", "acme"]) == "acme"
    assert zones.customer_of(["acme", "default"]) == "acme"


def test_customer_of_keeps_a_group_that_only_starts_with_default():
    assert zones.customer_of(["default-acme"]) == "default-acme"
    assert zones.customer_of(["default", "default-acme"]) == "default-acme"


def test_customer_of_several_groups():
    assert zones.customer_of(["acme", "default", "beta"]) == "acme,beta"


def test_kvdb_content_with_zones():
    data = {"customers": {"acme": {"zones": ["FR", "@EU"]}}}
    assert zones.kvdb_content(data) == {",acme,list": True, ",acme,FR": True, ",acme,@EU": True}


def test_kvdb_content_two_customers():
    data = {"customers": {"acme": {"zones": ["FR"]}, "beta": {"zones": ["IT", "DE"]}}}
    assert zones.kvdb_content(data) == {
        ",acme,list": True, ",acme,FR": True,
        ",beta,list": True, ",beta,IT": True, ",beta,DE": True,
    }


def test_kvdb_content_customer_without_zones_is_left_out():
    data = {"customers": {"acme": {"zones": ["FR"]}, "beta": {"zones": []}, "gamma": {"telegram": "1"}}}
    assert zones.kvdb_content(data) == {",acme,list": True, ",acme,FR": True}


def test_kvdb_content_no_zone_at_all():
    # The Content Manager refuses an empty KVDB
    data = {"customers": {"acme": {"zones": []}, "beta": {}}}
    assert zones.kvdb_content(data) == {"none:list": False}


def test_kvdb_content_no_customer():
    assert zones.kvdb_content({"customers": {}}) == {"none:list": False}


def test_zone_name_country():
    assert zones.zone_name("FR") == "France (FR)"
    assert zones.zone_name("PM") == "Saint Pierre and Miquelon (PM)"


def test_zone_name_continent():
    assert zones.zone_name("@EU") == "Europe (continent)"
    assert zones.zone_name("@SA") == "South America (continent)"


def test_zone_name_unknown():
    assert zones.zone_name("ZZ") == "ZZ (ZZ)"
    assert zones.zone_name("@XX") == "XX (continent)"


def test_zone_name_na_country_and_continent():
    assert zones.zone_name("NA") == "Namibia (NA)"
    assert zones.zone_name("@NA") == "North America (continent)"


def test_load_missing_file():
    assert zones.load() == {"customers": {}}


def test_load_adds_customers_to_a_file_without_them(state_dir):
    (state_dir / "customers.json").write_text('{"other": 1}')
    assert zones.load() == {"other": 1, "customers": {}}


def test_save_then_load(state_dir):
    data = {"customers": {"acme": {"zones": ["FR"]}}}
    zones.save(data)
    assert zones.load() == data
    assert json.loads((state_dir / "customers.json").read_text()) == data


def test_save_mode_is_0600(state_dir):
    zones.save({"customers": {}})
    assert stat.S_IMODE(os.stat(state_dir / "customers.json").st_mode) == 0o600


def test_save_leaves_no_temporary_file(state_dir):
    zones.save({"customers": {}})
    assert sorted(p.name for p in state_dir.iterdir()) == ["customers.json"]


def test_save_replaces_the_old_content(state_dir):
    zones.save({"customers": {"acme": {}}})
    zones.save({"customers": {"beta": {}}})
    assert zones.load() == {"customers": {"beta": {}}}
