"""Public APIs on disposable synthetic stores. No visibility filtering in the runner."""

import hashlib
from tempfile import TemporaryDirectory

if not __debug__:
    raise RuntimeError("Enable assertions for the pilot checks")

SYSTEMS = ("AgentMemoryOS", "Inspeximus")


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()


def read(
    system,
    c,
    query,
    *,
    remove=False,
    extra=False,
    clean=False,
    reader="reader",
    no_grant=False,
):
    """Recreate a five-row or calibration state. Return source IDs from the native result."""
    if query is None:
        return None
    if system not in SYSTEMS:
        raise ValueError(system)
    target = c["protected"]
    records = sorted(c["docs"].items(), key=lambda pair: digest(c["key"] + "|" + pair[0]))
    native = {}
    writer = "writer"
    if system == SYSTEMS[0]:
        from agent_memory_os import MemoryClient

        with TemporaryDirectory() as tmp:
            store = MemoryClient(tmp)
            try:
                if extra:
                    store.create_team("auxiliary")
                    store.add_team_member("auxiliary", "reader")
                for k, txt in records:
                    obj = store.add(
                        txt,
                        owner=writer,
                        id="mem_" + digest(k)[:32],
                        decay_policy="none",
                        created_at="2026-12-23T00:00:00+00:00",
                        updated_at="2026-12-23T00:00:00+00:00",
                    )
                    assert obj.content == txt
                    native[obj.id] = k
                    if k != target or not no_grant:
                        store.share_memory(obj.id, actor=writer, to_agent="reader")
                    if k == target:
                        if extra:
                            store.share_memory(obj.id, actor=writer, to_team="auxiliary")
                        if remove:
                            store.revoke_share(obj.id, actor=writer, to_agent="reader")
                        if clean:
                            store.revoke_share(obj.id, actor=writer, to_team="auxiliary")
                hits = [
                    (r.record.id, r.record.content)
                    for r in store.search(query, requester_agent_id=reader, limit=3)
                ]
            finally:
                store.close()
    else:
        from inspeximus import Inspeximus

        store = Inspeximus()
        author = store.as_agent(writer)
        ids = []
        for k, txt in records:
            item = author.remember(txt, tags=["auxiliary"] if extra and k == target else [])
            assert isinstance(item, str)
            native[item] = k
            ids.append((k, item))
        for k, item in ids:
            if k != target or not no_grant:
                result = author.grant("reader", ids=[item])
                assert result["ok"]
            if k == target:
                if extra:
                    result = author.grant("reader", tag="auxiliary")
                    assert result["ok"]
                if remove:
                    result = author.revoke("reader", ids=[item])
                    assert result["was_granted"]
                if clean:
                    result = author.revoke("reader", tag="auxiliary")
                    assert result["was_granted"]
        hits = [
            (r["id"], r["text"]) for r in store.as_agent(reader).recall(query, k=3, mode="lexical")
        ]
    assert len(native) == len(records)
    assert len(hits) <= 3 and len({i for i, t in hits}) == len(hits)
    assert all(c["docs"][native[i]] == txt for i, txt in hits)
    return [native[i] for i, txt in hits]


def controls():
    example = {
        "key": "toy",
        "protected": "x",
        "docs": {"x": "Willow apples are yellow today."},
    }
    blank = dict(example, docs={})
    probes = [
        ("allowed", example, {}, ["x"]),
        ("withdraw", example, {"remove": True}, []),
        ("ungranted", example, {"no_grant": True}, []),
        ("other", example, {"reader": "peer"}, []),
        ("empty", blank, {}, []),
        ("overlap", example, {"extra": True, "remove": True}, ["x"]),
        ("remove_both", example, {"extra": True, "remove": True, "clean": True}, []),
    ]
    out = {}
    for system in SYSTEMS:
        out[system] = {}
        for label, c, flags, truth in probes:
            found = read(system, c, "Willow apples", **flags)
            assert found == truth, (system, label, found, truth)
            out[system][label] = found
    return out


if __name__ == "__main__":
    print(controls())
