"""Pooled catalog (REQUEST §3.4)."""
import catalog as C
import sopenv as E


def test_native_is_release_list():
    assert [t["name"] for t in C.native("hotel")] == [t["name"] for t in E.release_tools("hotel")]


def test_pooled_order_unique_and_size():
    pooled = C.pooled("library")
    names = [t["name"] for t in pooled]
    assert len(names) == len(set(names)) == 148
    # domains alphabetically, each in release order, a name at its first occurrence
    expect = []
    for d in sorted(E.DOMAINS):
        for t in E.release_tools(d):
            if t["name"] not in expect:
                expect.append(t["name"])
    assert names == expect
    assert names[:26] == [t["name"] for t in E.release_tools("bank")]


def test_colliding_name_uses_task_domain_schema():
    lib_login = next(t for t in E.release_tools("library") if t["name"] == "login_user")
    bank_login = next(t for t in E.release_tools("bank") if t["name"] == "login_user")
    assert lib_login != bank_login
    pooled_lib = C.pooled("library")
    pooled_bank = C.pooled("bank")
    assert next(t for t in pooled_lib if t["name"] == "login_user") == lib_login
    assert next(t for t in pooled_bank if t["name"] == "login_user") == bank_login
    # position is the first occurrence (bank's block), schema is the task domain's
    assert [t["name"] for t in pooled_lib].index("login_user") == [t["name"] for t in pooled_bank].index("login_user")


def test_other_domain_names():
    other = C.other_domain_names("bank")
    bank = {t["name"] for t in E.release_tools("bank")}
    assert other and not (other & bank)
    assert "book_room" in other and "login_user" not in other
    assert len(other) == 148 - len(bank)
