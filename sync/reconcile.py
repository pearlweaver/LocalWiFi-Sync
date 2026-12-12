def winner(local: dict, incoming: dict) -> str:
    local_key = (local["version"], local.get("updated_by_node") or "")
    incoming_key = (incoming["version"], incoming.get("updated_by_node") or "")
    return "incoming" if incoming_key > local_key else "local"


def decide(local: dict, incoming: dict) -> str:
    """Decide what to do with one incoming copy.

    Returns one of:
    - "ignore": nothing to do
    - "apply": adopt the incoming copy
    - "conflict_incoming": the incoming copy wins; preserve the local copy first
    - "conflict_local": the local copy wins; the sender must preserve its own
    """
    same_content = incoming.get("hash") == local.get("hash") and bool(incoming.get("deleted")) == bool(local.get("deleted"))
    if same_content:
        return "apply" if incoming["version"] > local["version"] else "ignore"
    if incoming.get("base_version") == local["version"]:
        return "apply"
    if local.get("base_version") == incoming["version"]:
        return "ignore"
    return "conflict_incoming" if winner(local, incoming) == "incoming" else "conflict_local"
