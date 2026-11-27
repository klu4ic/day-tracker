def payload_dict(model, **kwargs) -> dict:
    """Pydantic v1/v2 compatible model dump."""
    dump = getattr(model, "model_dump", None)
    return dump(**kwargs) if dump else model.dict(**kwargs)
