"""Structured model responses and validation retries."""

from pydantic import ValidationError


class ModelInput(dict):
    """A JSON payload with a response schema for providers that support it."""

    def __init__(self, payload, *, response_schema):
        super().__init__(payload)
        self.response_schema = response_schema


def validated_response(invoke, operation, prompt, payload, validate, on_diagnostic):
    feedback = ""
    for attempt in range(2):
        try:
            return validate(invoke(operation, prompt + feedback, payload))
        except ValueError as error:
            if on_diagnostic is not None:
                on_diagnostic(f"{operation}_invalid_response")
            if isinstance(error, ValidationError):
                errors = error.errors(include_input=False, include_context=False)[:6]
                problem = ". ".join(
                    f"{'.'.join(map(str, item['loc'])) or 'response'}: {item['msg']}" for item in errors
                )
            else:
                problem = str(error)
            if attempt:
                raise ValueError(f"The tutor returned an invalid response after retrying. {problem}") from error
            feedback = f"\n\nThe previous response failed validation. Correct this and return the full JSON object. {problem}"
