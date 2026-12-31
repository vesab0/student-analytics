from pydantic import AfterValidator


def required_text(empty: str, limit: int, too_long: str) -> AfterValidator:
    def check(value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError(empty)
        if len(value) > limit:
            raise ValueError(too_long)
        return value

    return AfterValidator(check)
