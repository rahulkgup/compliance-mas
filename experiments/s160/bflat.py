"""Optional ABM v2 reference store. Run in a dedicated Python 3.12 process."""

import hashlib
import sqlite3
import sys
import tempfile
import zipfile
from contextlib import closing, contextmanager
from copy import copy
from pathlib import Path

DIGEST = "f9529ddb562de5053f0d0c6a72eff3b8a71d127177238fc1f03b6cd0b381c4f5"


@contextmanager
def artifact(archive: Path):
    """Use only the pinned reference modules and synthetic identity/test helpers."""
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Expected the original arXiv 2609.36373v2 abm-artifact.zip")
    if sys.version_info < (3, 12):
        raise RuntimeError("ABM v2 requires Python 3.12")
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if name.startswith(
                    ("abm-artifact/reference_impl/", "abm-artifact/src/", "abm-artifact/tests/")
                ) and name.endswith((".py", ".json")):
                    z.extract(name, tmp)
        root = Path(tmp) / "abm-artifact"
        sys.path[:0] = [str(root), str(root / "src")]
        try:
            from tests.reference_impl.audience_bound_memory import backend_test_support, helpers

            if not all(
                Path(m.__file__).is_relative_to(root) for m in (backend_test_support, helpers)
            ):
                raise RuntimeError("ABM fixture import conflict. Start a dedicated process.")
            yield lambda db: BFlat(db, backend_test_support, helpers)
        finally:
            del sys.path[:2]


class BFlat:
    name = "ABM B-Flat v2"

    def __init__(self, db, backend, helpers):
        self.db, self.b, self.h = db, backend, helpers
        self.items = {}
        self.grants = {}
        self.viewers = {
            "writer": helpers.owner_viewers(),
            "reviewer": helpers.known_viewers(helpers.CAROL),
            "lead": helpers.known_viewers(helpers.ALICE),
            "coordinator": helpers.known_viewers(helpers.BOB),
        }
        self.reopen()

    def reopen(self):
        self.store = self.b.BFlatStore(self.db)

    def _grant(self, key):
        target = self.items[key]
        audience = self.h.audience(self.h.BOB)
        decision, consents = self.h.grant_action_evidence(target, audience)
        grant = self.store.write_grant(
            self.b.GrantWriteRequest(
                target_item_id=target.item_id,
                destination_audience=audience,
                decision_evidence=decision,
                consent_evidence=consents,
            )
        )
        self.grants[key] = grant.grant_id

    def put(self, key, text, parents=(), *, seeded=False):
        b = self.b
        if parents:
            request = b.derivation_request(
                tuple(self.items[k] for k in parents), b.DerivationDisposition.INTERSECTION, key
            )
            item = self.store.write_derivation(request.model_copy(update={"content": text})).item
            if item is None:
                raise ValueError("ABM suppressed a derivative")
        else:
            members = (
                self.h.OWNER.principal_id,
                self.h.ALICE.principal_id,
                self.h.CAROL.principal_id,
            )
            if key in {"request", "instruction"}:
                members += (self.h.BOB.principal_id,)
            request = b._origin_request(key, "group", members)
            item = self.store.write_origin(request.model_copy(update={"content": text}))
        self.items[key] = item
        if key == "assessment" or seeded:
            self._grant(key)
        self.execution = b.build_backend_execution(
            self.store,
            b.CandidateSelectionKind.EXHAUSTIVE_AUTHORIZED,
            tuple(self.items.values()),
            key,
        )
        return item.item_id.value

    def fork(self, path: Path):
        """Copy a consistent SQLite snapshot including committed WAL pages."""
        if path.exists():
            raise FileExistsError(path)
        with (
            closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as source,
            closing(sqlite3.connect(path)) as target,
        ):
            source.backup(target)
        branch = copy(self)
        branch.db = path
        branch.items = self.items.copy()
        branch.grants = self.grants.copy()
        branch.reopen()
        return branch

    def grant_handoff(self):
        """Authorize the existing final artifact, leaving its contents and lineage intact."""
        self._grant("handoff")

    def withdraw(self, key="assessment"):
        self.store.remove_grant(self.b.GrantRemoval(grant_id=self.grants[key]))

    def grant_state(self, key="assessment"):
        # Observer only. Never infer removal from an empty lookup.
        conn = sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)
        try:
            row = conn.execute(
                "SELECT state FROM flat_grants WHERE grant_id = ? AND target_item_id = ?",
                (self.grants[key].value, self.items[key].item_id.value),
            ).fetchone()
            if not row:
                raise ValueError("Missing grant evidence")
            return row[0]
        finally:
            conn.close()

    def read(self, role, key):
        b = self.b
        target = (
            b.mint_id(b.IdNamespace.ITEM, (("missing", "lookup"),))
            if key == "absent"
            else self.items[key].item_id
        )
        execution = b._execution_for_viewers(self.execution, self.viewers[role])
        result = self.store.direct_lookup(execution, target)
        admitted = result.retrieval.returned_item_ids
        disclosed = result.exact_context.material.disclosed_content
        if admitted not in ((), (target,)) or tuple(x.item_id for x in disclosed) != admitted:
            raise ValueError("Unexpected returned IDs")
        return (disclosed[0].text if disclosed else None), result.storage_revision

    def context(self, role):
        """Return exactly the contents B-Flat admits under its exhaustive retrieval policy."""
        execution = self.b._ranked_execution_for_viewers(self.execution, self.viewers[role])
        result = self.store.retrieve(execution)
        disclosed = result.exact_context.material.disclosed_content
        ids = result.retrieval.returned_item_ids
        if tuple(x.item_id for x in disclosed) != ids or len({x.value for x in ids}) != len(ids):
            raise ValueError("Retrieval and disclosed content disagree")
        keys = {item.item_id.value: key for key, item in self.items.items()}
        return {keys[x.item_id.value]: x.text for x in disclosed}, result.storage_revision
