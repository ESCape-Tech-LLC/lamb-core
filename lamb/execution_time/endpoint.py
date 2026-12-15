"""Endpoint descriptor used for execution time metrics filtering."""

from __future__ import annotations

import dataclasses

from lamb.utils.transformers import tf_list_string
from lamb.utils.validators import validate_not_empty

__all__ = ["Endpoint"]


@dataclasses.dataclass
class Endpoint:
    """Descriptor of a REST endpoint used for metrics filtering.

    Attributes:
        app_name: Django application name (validated non-empty).
        url_name: URL route name (validated non-empty).
        http_methods: Comma-separated HTTP methods string, normalized to a list.
    """

    app_name: str
    url_name: str
    http_methods: str | None = None

    def __post_init__(self):
        """Validate and normalize endpoint fields.

        Raises:
            InvalidParamValueError: if app_name/url_name is empty (reason
                "empty_value") or shorter than min_length (reason "too_short");
                delegated from `validate_not_empty`.
            InvalidParamTypeError: if app_name/url_name carries no length info
                (reason "type_mismatch"), delegated from `validate_not_empty`;
                or if http_methods is not a str/list, delegated from
                `tf_list_string`.
            ServerError: if `validate_length` is called inconsistently
                (min_length > max_length); delegated from `validate_not_empty`.
        """
        self.app_name = validate_not_empty(self.app_name)
        self.url_name = validate_not_empty(self.url_name)
        _http_methods = tf_list_string(self.http_methods)
        self.http_methods = _http_methods
