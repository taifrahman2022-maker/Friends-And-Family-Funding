"""Group proposals and voting. One active member = one vote. Votes are visible to every member."""
from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import Member, Proposal, Vote, utcnow
from ..schemas import ProposalCreateSchema, ReasonSchema, VoteSchema
from ..services.investments import eligible_members, refresh_status, tally
from ..utils.audit import audit
from ..utils.auth import FINANCE_ROLES, login_required
from ..utils.dates import today
from ..utils.errors import ApiError

bp = Blueprint("proposals", __name__, url_prefix="/api/proposals")


def proposal_dict(p: Proposal, detail: bool = False) -> dict:
    counts = tally(p)
    mine = next((v.choice for v in p.votes if g.user.member_id and v.member_id == g.user.member_id), None)
    d = {
        "id": p.id, "kind": p.kind, "title": p.title, "business_name": p.business_name,
        "amount_requested": p.amount_requested, "distribution_policy": p.distribution_policy,
        "threshold_pct": p.threshold_pct, "voting_deadline": p.voting_deadline, "status": p.status,
        "proposed_by": p.proposed_by.member.full_name if p.proposed_by.member else p.proposed_by.email,
        "created_at": p.created_at, "decided_at": p.decided_at,
        "votes": counts, "eligible": p.eligible_count or len(eligible_members()), "my_vote": mine,
        "yes_needed": (p.threshold_pct * (p.eligible_count or len(eligible_members()))) // 100 + 1,
    }
    if detail:
        from ..models import Investment
        inv = Investment.query.filter_by(proposal_id=p.id).first()
        d.update(
            description=p.description, policy_notes=p.policy_notes, document_url=p.document_url,
            investment_id=inv.id if inv else None,
            ballot=[{"member": v.member.full_name, "choice": v.choice, "comment": v.comment, "voted_at": v.voted_at}
                    for v in sorted(p.votes, key=lambda v: v.voted_at)],
        )
    return d


def _get(pid: int) -> Proposal:
    p = db.session.get(Proposal, pid)
    if p is None:
        raise ApiError("Proposal not found", 404)
    return p


def _refresh(proposals):
    if any(refresh_status(p, today()) for p in proposals):
        db.session.commit()


@bp.get("")
@login_required()
def list_proposals():
    q = Proposal.query
    if status := request.args.get("status"):
        q = q.filter_by(status=status)
    rows = q.order_by(Proposal.created_at.desc()).all()
    _refresh(rows)
    return jsonify([proposal_dict(p) for p in rows])


@bp.post("")
@login_required()
def create_proposal():
    data = ProposalCreateSchema().load(request.get_json(silent=True) or {})
    if data["voting_deadline"] < today():
        raise ApiError("The voting deadline can't be in the past", 422)
    if data["kind"] == "general":
        for k in ("business_name", "amount_requested", "distribution_policy", "policy_notes"):
            data[k] = None if k != "policy_notes" else data.get(k)
    p = Proposal(**data, proposed_by_id=g.user.id)
    db.session.add(p)
    db.session.flush()
    audit("proposal_created", "proposal", p.id, title=p.title, amount=p.amount_requested)
    from ..services.notify import notify
    notify("proposal_created", f"Vote needed: {p.title}", f"Voting closes {p.voting_deadline:%d %b %Y}.",
           f"/proposals/{p.id}", exclude_user_id=g.user.id, email=True)
    db.session.commit()
    return jsonify(proposal_dict(p, detail=True)), 201


@bp.get("/<int:pid>")
@login_required()
def get_proposal(pid):
    p = _get(pid)
    _refresh([p])
    return jsonify(proposal_dict(p, detail=True))


@bp.post("/<int:pid>/vote")
@login_required()
def vote(pid):
    data = VoteSchema().load(request.get_json(silent=True) or {})
    p = _get(pid)
    _refresh([p])
    if p.status != "open":
        raise ApiError(f"Voting has closed: this proposal was {p.status}", 409)
    member = db.session.get(Member, g.user.member_id) if g.user.member_id else None
    if member is None or member.status != "active":
        raise ApiError("Only active members can vote", 403)
    v = Vote.query.filter_by(proposal_id=p.id, member_id=member.id).first()
    previous = v.choice if v else None
    if v is None:
        v = Vote(proposal_id=p.id, member_id=member.id, choice=data["choice"], comment=data.get("comment"))
        db.session.add(v)
    else:  # members may change their vote while voting is open
        v.choice, v.comment, v.voted_at = data["choice"], data.get("comment"), utcnow()
    db.session.flush()
    db.session.expire(p, ["votes"])
    audit("vote_cast", "proposal", p.id, choice=data["choice"], previous=previous)
    refresh_status(p, today())
    db.session.commit()
    return jsonify(proposal_dict(p, detail=True))


@bp.post("/<int:pid>/withdraw")
@login_required()
def withdraw(pid):
    p = _get(pid)
    if p.proposed_by_id != g.user.id and g.user.role not in ("super_admin", "admin"):
        raise ApiError("Only the person who proposed it (or the Super Admin) can withdraw it", 403)
    if p.status != "open":
        raise ApiError("Only open proposals can be withdrawn", 409)
    p.status = "withdrawn"
    p.decided_at = utcnow()
    audit("proposal_withdrawn", "proposal", p.id)
    db.session.commit()
    return jsonify(proposal_dict(p, detail=True))


@bp.post("/<int:pid>/close")
@login_required(*FINANCE_ROLES)
def close(pid):
    """End voting early (e.g. at a meeting). The same rule applies: a majority of ALL active members must vote yes."""
    data = ReasonSchema().load(request.get_json(silent=True) or {})
    p = _get(pid)
    if p.status != "open":
        raise ApiError(f"This proposal is already {p.status}", 409)
    p.voting_deadline = min(p.voting_deadline, today())
    from datetime import timedelta
    refresh_status(p, today() + timedelta(days=1))  # evaluate as if the deadline has passed
    audit("proposal_closed_early", "proposal", p.id, reason=data["reason"], result=p.status)
    db.session.commit()
    return jsonify(proposal_dict(p, detail=True))
