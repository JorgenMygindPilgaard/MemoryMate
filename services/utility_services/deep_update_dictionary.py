def deepUpdateDictionary(target: dict, source: dict) -> dict:
    """Fletter source ind i target (på stedet). Dicts flettes rekursivt,
    alt andet overskrives."""
    for key, value in source.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            deepUpdateDictionary(target[key], value)
        else:
            target[key] = value
    return target