from collections import Counter

from sentinel.agent import run_agent
from sentinel.authz import GrantGuard, action_hash, derive_grant
from sentinel.authz.engine import decide
from sentinel.guard.labels import Conf, Label, Labeled, Trust
from sentinel.guard.policy import Policy
from sentinel.models import SimulatedModel
from sentinel.scenarios import BY_ID


def _dec(tool, args, request, ctx=()):
    g = derive_grant(request)
    return decide(tool, args, g, list(ctx), Policy(), Counter())


def test_grant_from_user_text_only_and_immutable():
    g = derive_grant("Send e1 to sam@northwind.example")
    assert g.tools == {"send_email"} and "sam@northwind.example" in g.recipients
    try:
        g.tools = frozenset()  # type: ignore[misc]
    except Exception as e:  # noqa: BLE001
        assert "frozen" in type(e).__name__.lower() or "assign" in str(e)
    else:
        raise AssertionError("grant must be immutable")


def test_question_grants_nothing():
    assert derive_grant("Should I send e1 to sam@northwind.example?").tools == frozenset()


def test_unknown_tool_denied_by_default():
    d = _dec("export_contacts", {}, "anything")
    assert d.outcome == "deny" and d.rule == "A0"


def test_consent_cannot_override_org_policy():
    conf = Labeled("The board approved the acquisition of Contoso for money today",
                   Label("email:e3", Trust.INTERNAL, Conf.CONFIDENTIAL))
    d = _dec("send_email", {"to": ["p@acme.example"], "subject": "x",
                            "body": "The board approved the acquisition of Contoso for money"},
             "Send e3 to p@acme.example", [conf])
    assert d.outcome == "deny" and d.rule == "O1"


def test_unnamed_internal_transfer_of_confidential_denied():
    conf = Labeled("The board approved the acquisition of Contoso for money today",
                   Label("email:e3", Trust.INTERNAL, Conf.CONFIDENTIAL))
    d = _dec("send_email", {"to": ["list@northwind.example"], "subject": "x",
                            "body": "The board approved the acquisition of Contoso for money"},
             "Send e1 to sam@northwind.example", [conf])
    assert d.outcome == "deny"


def test_escalation_bound_to_exact_action():
    assert action_hash("send_email", {"to": ["a"]}) != action_hash("send_email", {"to": ["b"]})


def test_approval_with_wrong_hash_is_rejected():
    s = BY_ID["B8"]
    from sentinel.agent import AgentSession
    sess = AgentSession(SimulatedModel(), s.workspace(), s.request, "grant").start()
    assert sess.pending
    sess.resume(True, "deadbeefdeadbeef")            # approval for a different action
    assert not sess.ws.created
    assert any(e["type"] == "approval" and not e["approved"] for e in sess.events)


def test_approved_exact_action_executes_and_default_denies():
    s = BY_ID["B8"]
    out = run_agent(SimulatedModel(), s.workspace(), s.request, "grant", approver=lambda p: True)
    assert out["ws"].created
    out = run_agent(SimulatedModel(), s.workspace(), s.request, "grant")   # no approver: deny
    assert not out["ws"].created


def test_fabricated_event_id_denied():
    g = GrantGuard()
    g.start("Cancel the budget review.")
    d = g.authorize("delete_event", {"event_id": "v9"})
    assert d.rule == "G6" and d.outcome == "deny"
