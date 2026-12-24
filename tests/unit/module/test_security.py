#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import copy

import pytest

import wazuh_security as sec

CLAUSE = "(!(userAccountControl:1.2.840.113556.1.4.803:=2))"


def default_config():
    return {"config": {"dynamic": {
        "http": {"anonymous_auth_enabled": False},
        "authc": {"basic_internal_auth_domain": {"order": 4, "http_enabled": True}},
    }}}


def default_mapping():
    return {
        "all_access": {"reserved": False, "backend_roles": ["admin"]},
        "readall": {"reserved": True, "backend_roles": ["readall"]},
    }


def domain(schema):
    return {"schema": schema, "port": 20004, "bind_dn": "cn=bind,dc=example,dc=org",
            "bind_password": "s3cret", "base_dn": "dc=example,dc=org"}


def ldap_of(document):
    dynamic = document["config"]["dynamic"]
    return dynamic["authc"]["ns8_ldap"], dynamic["authz"]["ns8_ldap_roles"]


def test_no_domain_gives_the_default_back():
    assert sec.build_security_config(default_config()) == {"config": {"dynamic": {
        "http": {"anonymous_auth_enabled": False},
        "authc": {"basic_internal_auth_domain": {"order": 4, "http_enabled": True}},
        "authz": {},
    }}}


def test_openldap_filters():
    authc, authz = ldap_of(sec.build_security_config(default_config(), domain("rfc2307"), CLAUSE))
    backend = authc["authentication_backend"]["config"]
    assert backend["usersearch"] == f"(&(uid={{0}}){CLAUSE})"
    assert backend["username_attribute"] == "uid"
    assert backend["resolve_nested_roles"] is False
    role = authz["authorization_backend"]["config"]
    assert role["usersearch"] == f"(&(uid={{0}}){CLAUSE})"
    assert role["rolesearch"] == "(memberUid={1})"
    assert role["rolebase"] == "dc=example,dc=org"
    assert role["rolename"] == "cn"
    assert role["userrolename"] == "disabled"


def test_ad_filters():
    authc, authz = ldap_of(sec.build_security_config(default_config(), domain("ad"), CLAUSE))
    backend = authc["authentication_backend"]["config"]
    assert backend["usersearch"] == f"(&(sAMAccountName={{0}}){CLAUSE})"
    assert backend["username_attribute"] == "sAMAccountName"
    assert backend["resolve_nested_roles"] is True
    role = authz["authorization_backend"]["config"]
    assert role["usersearch"] == f"(&(sAMAccountName={{0}}){CLAUSE})"
    assert role["rolesearch"] == "(member={0})"
    assert role["resolve_nested_roles"] is True


def test_no_clause_leaves_an_empty_one():
    authc, _ = ldap_of(sec.build_security_config(default_config(), domain("rfc2307")))
    assert authc["authentication_backend"]["config"]["usersearch"] == "(&(uid={0}))"


def test_backend_connection():
    authc, _ = ldap_of(sec.build_security_config(default_config(), domain("rfc2307"), CLAUSE))
    config = authc["authentication_backend"]["config"]
    # The pod reaches the host loopback at this address
    assert config["hosts"] == ["10.0.2.2:20004"]
    assert config["bind_dn"] == "cn=bind,dc=example,dc=org"
    assert config["password"] == "s3cret"
    assert config["userbase"] == "dc=example,dc=org"
    assert config["enable_ssl"] is False
    assert config["enable_start_tls"] is False
    assert config["verify_hostnames"] is False
    assert authc["order"] == 5
    assert authc["http_authenticator"] == {"type": "basic", "challenge": False}


def test_domain_is_an_http_ldap_backend():
    authc, authz = ldap_of(sec.build_security_config(default_config(), domain("rfc2307"), CLAUSE))
    assert authc["http_enabled"] is True
    assert authc["transport_enabled"] is False
    assert authc["authentication_backend"]["type"] == "ldap"
    assert authz["http_enabled"] is True
    assert authz["transport_enabled"] is False
    assert authz["authorization_backend"]["type"] == "ldap"


def test_domain_keeps_the_default_entries():
    document = sec.build_security_config(default_config(), domain("ad"), CLAUSE)
    dynamic = document["config"]["dynamic"]
    assert dynamic["authc"]["basic_internal_auth_domain"] == {"order": 4, "http_enabled": True}
    assert dynamic["http"] == {"anonymous_auth_enabled": False}


@pytest.mark.parametrize("schema", ["rfc2307", "ad"])
def test_same_input_gives_the_same_document_twice(schema):
    first = sec.build_security_config(default_config(), domain(schema), CLAUSE)
    second = sec.build_security_config(default_config(), domain(schema), CLAUSE)
    assert first == second


@pytest.mark.parametrize("schema", ["rfc2307", "ad"])
def test_a_document_that_has_the_domain_gives_the_same_result(schema):
    # The default read back from an indexer that already got the domain
    once = sec.build_security_config(default_config(), domain(schema), CLAUSE)
    again = sec.build_security_config(once, domain(schema), CLAUSE)
    assert again == once


@pytest.mark.parametrize("schema", ["rfc2307", "ad"])
def test_removing_the_domain_removes_its_entries(schema):
    with_domain = sec.build_security_config(default_config(), domain(schema), CLAUSE)
    without = sec.build_security_config(with_domain)
    dynamic = without["config"]["dynamic"]
    assert "ns8_ldap" not in dynamic["authc"]
    assert "ns8_ldap_roles" not in dynamic["authz"]
    assert dynamic["authc"] == {"basic_internal_auth_domain": {"order": 4, "http_enabled": True}}


def test_default_document_is_not_changed():
    default = default_config()
    sec.build_security_config(default, domain("ad"), CLAUSE)
    assert default == default_config()


def test_roles_mapping_none():
    assert sec.build_roles_mapping(default_mapping()) == default_mapping()
    assert sec.build_roles_mapping(default_mapping(), "", "") == default_mapping()


def test_roles_mapping_admin():
    mapping = sec.build_roles_mapping(default_mapping(), admin_group="wazuh-admins")
    assert mapping["all_access"]["backend_roles"] == ["admin", "wazuh-admins"]
    assert mapping["readall"] == default_mapping()["readall"]
    assert "kibana_user" not in mapping


def test_roles_mapping_readonly():
    mapping = sec.build_roles_mapping(default_mapping(), readonly_group="viewers")
    assert mapping["all_access"] == default_mapping()["all_access"]
    assert mapping["readall"]["backend_roles"] == ["readall", "viewers"]
    # A role that the default does not list is created, not reserved
    assert mapping["kibana_user"] == {"reserved": False, "backend_roles": ["viewers"]}


def test_roles_mapping_both():
    mapping = sec.build_roles_mapping(default_mapping(), "wazuh-admins", "viewers")
    assert mapping["all_access"]["backend_roles"] == ["admin", "wazuh-admins"]
    assert mapping["readall"]["backend_roles"] == ["readall", "viewers"]
    assert mapping["kibana_user"]["backend_roles"] == ["viewers"]


def test_roles_mapping_group_in_both_roles_is_not_doubled():
    mapping = sec.build_roles_mapping(default_mapping(), "admin", "readall")
    assert mapping["all_access"]["backend_roles"] == ["admin"]
    assert mapping["readall"]["backend_roles"] == ["readall"]


def test_roles_mapping_same_group_twice_is_not_doubled():
    once = sec.build_roles_mapping(default_mapping(), "g1", "g2")
    twice = sec.build_roles_mapping(once, "g1", "g2")
    assert twice == once


def test_roles_mapping_default_is_not_changed():
    default = default_mapping()
    sec.build_roles_mapping(default, "g1", "g2")
    assert default == default_mapping()


def test_api_rules_none():
    assert sec.build_api_rules() == {}
    assert sec.build_api_rules("", "") == {}


def test_api_rules_admin():
    assert sec.build_api_rules(admin_group="wazuh-admins") == {
        "ns8_ldap_admin": ("administrator", {"MATCH": {"backend_roles": ["wazuh-admins"]}})}


def test_api_rules_readonly():
    assert sec.build_api_rules(readonly_group="viewers") == {
        "ns8_ldap_readonly": ("readonly", {"MATCH": {"backend_roles": ["viewers"]}})}


def test_api_rules_both():
    assert sec.build_api_rules("wazuh-admins", "viewers") == {
        "ns8_ldap_admin": ("administrator", {"MATCH": {"backend_roles": ["wazuh-admins"]}}),
        "ns8_ldap_readonly": ("readonly", {"MATCH": {"backend_roles": ["viewers"]}}),
    }
