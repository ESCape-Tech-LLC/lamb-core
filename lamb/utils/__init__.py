from __future__ import annotations

import asyncio
import base64
import dataclasses
import enum
import functools
import io
import json
import logging
import platform
import re
import sys
import tempfile
import warnings
import zoneinfo
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from inspect import isclass
from typing import Any, BinaryIO, TypedDict, TypeVar
from urllib.parse import unquote
from xml.etree import cElementTree

import requests
import sqlalchemy
from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.core.files.uploadedfile import UploadedFile
from django.http import HttpRequest
from django.utils import timezone as d_timezone
from PIL import Image as PILImage
from sqlalchemy import Column, Select, asc, desc
from sqlalchemy.ext.declarative import DeclarativeMeta
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import ColumnProperty, Query
from sqlalchemy.orm.attributes import InstrumentedAttribute, QueryableAttribute

try:
    import cassandra
    from cassandra.cqlengine.query import ModelQuerySet
except ImportError:
    cassandra = None
    ModelQuerySet = None


import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession as SAAsyncSession

from lamb.exc import (
    ApiError,
    ExternalServiceError,
    ImproperlyConfiguredError,
    InvalidBodyStructureError,
    InvalidParamTypeError,
    InvalidParamValueError,
    ProgrammingError,
    RequestBodyTooBigError,
    ServerError,
)
from lamb.middleware.grequest import LambGRequestMiddleware
from lamb.utils.core import (
    DeprecationClassHelper,
    DeprecationClassMixin,
    compact,
    get_redis_url,
    import_by_name,
    list_chunks,
    masked_dict,
    masked_url,
    random_string,
)

from .dpath import dpath_value

__all__ = [
    "CONTENT_ENCODING_JSON",
    "CONTENT_ENCODING_MULTIPART",
    "CONTENT_ENCODING_XML",
    "TZ_MSK",
    "TZ_UTC",
    "DeprecationClassHelper",
    "DeprecationClassMixin",
    "LambRequest",
    "a_response_paginated",
    "async_download_images",
    "async_download_resources",
    "async_request_urls",
    "bank_card_type_parse",
    "check_device_info_versions_above",
    "compact",
    "datetime_begin",
    "datetime_end",
    "dpath_value",
    "file_is_svg",
    "get_columns",
    "get_current_request",
    "get_file_mime_type",
    "get_primary_keys",
    "get_redis_url",
    "get_request_accept_encoding",
    "get_request_body_encoding",
    "get_settings_value",
    "humanize_bytes",
    "image_convert_to_rgb",
    "image_decode_base64",
    "import_by_name",
    "inject_app_defaults",
    "inject_date_format",
    "list_chunks",
    "masked_dict",
    "masked_url",
    "parse_body_as_json",
    "random_string",
    "response_filtered",
    "response_paginated",
    "response_sorted",
    "str_coercible",
    "timed_lru_cache",
    "timed_lru_cache_clear",
    "tz_now",
]


logger = logging.getLogger(__name__)


class LambRequest(HttpRequest):
    """Class used only for proper type hinting in pycharm, does not guarantee that properties will exist.

    Type-hinting facade for the request attributes injected by the Lamb
    middleware chain. All attributes are initialized to ``None``; their
    runtime presence depends on the active middleware configuration.

    Attributes:
        lamb_db_session_map: Mapping of database keys to sync/async SQLAlchemy
            sessions (``dict[str, sqlalchemy.orm.Session |
            sqlalchemy.ext.asyncio.AsyncSession] | None``).
        lamb_db_session: Current sync/async SQLAlchemy session
            (``sqlalchemy.orm.Session |
            sqlalchemy.ext.asyncio.AsyncSession | None``).
        lamb_execution_meter: Execution time meter
            (``lamb.execution_time.ExecutionTimeMeter | None``).
        lamb_device_info: Parsed device info (``lamb.types.DeviceInfo | None``).
        lamb_locale: Resolved request locale
            (``lamb.types.locale_type.LambLocale | None``).
        xray: Distributed tracing identifier (``uuid.UUID | None``).
        xline: Distributed tracing line identifier (``uuid.UUID | None``).
    """

    def __init__(self):
        super().__init__()
        self.lamb_db_session_map = None
        self.lamb_db_session = None
        self.lamb_execution_meter = None
        self.lamb_device_info = None
        self.lamb_locale = None
        self.xray = None
        self.xline = None


# parsing
def parse_body_as_json(request: HttpRequest) -> dict | list:
    """Parse the request body as JSON into a dictionary or list.

    Args:
        request: Django ``HttpRequest`` whose ``body`` attribute holds the
            raw payload.

    Returns:
        The parsed JSON body as a ``dict`` or ``list``.

    Raises:
        RequestBodyTooBigError: When accessing ``request.body`` exceeds the
            server upload limit; wraps the original ``RequestDataTooBig`` in
            ``__cause__``.
        ServerError: When accessing ``request.body`` fails for any other
            reason (reason "Invalid request object"); the original exception
            is preserved in ``__cause__``.
        InvalidBodyStructureError: When the parsed JSON is neither a dict
            nor a list (reason "JSON body of request should be represented
            in a form of dictionary/array"), or when body parsing fails
            (reason "Could not parse body as JSON object", with the original
            ``ValueError`` from ``json.loads`` preserved in ``__cause__``).
    """
    try:
        body = request.body
    except RequestDataTooBig as e:
        raise RequestBodyTooBigError() from e
    except Exception as e:
        raise ServerError("Invalid request object") from e

    try:
        data = json.loads(body)
        if not isinstance(data, (dict | list)):
            raise InvalidBodyStructureError("JSON body of request should be represented in a form of dictionary/array")
        return data
    except ValueError as e:
        raise InvalidBodyStructureError("Could not parse body as JSON object") from e


# response utilities

PV = TypeVar("PV", list, Query, ModelQuerySet, Select)
_T = TypeVar("_T", bound=Any)

# TODO: move in external module
# TODO: support for different kind of paginations - naive(offset/limit), min value based, token based
# TODO: implement extended as paginator subclass
# TODO: remove result key variations - should be realized on project level base
# TODO: provide ability to override total calculator for known cases


@dataclasses.dataclass(frozen=True)
class _PaginationParams:
    offset: int
    limit: int
    total_omit: bool
    extend_include: bool
    extend_offset: int
    extend_limit: int


class PaginationResult(TypedDict):
    """Typed dictionary shape of the pagination utilities' result."""

    total_count: int | None
    offset: int
    limit: int
    items: list[_T]


def _response_pagination_params(
    request: LambRequest | None = None,
    params: dict | None = None,
    extend_include: bool = False,
) -> _PaginationParams:
    # TODO: move outside of utils to omit cycle loading
    from lamb.utils.transformers import transform_boolean

    # extract params
    if request is None and params is None:
        logger.error("Either request or params should be provided")
        raise ProgrammingError
    if request is not None and params is None:
        params = request.GET

    # total omit
    total_omit = dpath_value(
        params,
        settings.LAMB_PAGINATION_KEY_OMIT_TOTAL,
        str,
        transform=transform_boolean,
        default=False,
    )

    # offset
    # TODO: customize validators error raising to provide message and details within from dpath_value
    offset = dpath_value(params, settings.LAMB_PAGINATION_KEY_OFFSET, int, default=0)
    if offset < 0:
        raise InvalidParamValueError(
            "Invalid offset value for pagination", error_details={"key": settings.LAMB_PAGINATION_KEY_OFFSET}
        )

    # limit
    limit = dpath_value(params, settings.LAMB_PAGINATION_KEY_LIMIT, int, default=settings.LAMB_PAGINATION_LIMIT_DEFAULT)
    if limit < -1:
        raise InvalidParamValueError(
            "Invalid limit value for pagination", error_details={"key": settings.LAMB_PAGINATION_KEY_LIMIT}
        )
    if limit > settings.LAMB_PAGINATION_LIMIT_MAX:
        raise InvalidParamValueError(
            "Invalid limit value for pagination - exceed max available",
            error_details={"key": settings.LAMB_PAGINATION_KEY_LIMIT},
        )

    # calculate extended values
    extended_additional_count = 0
    if offset > 0:
        extended_offset = offset - 1
        extended_additional_count = extended_additional_count + 1
    else:
        extended_offset = offset

    if limit != -1:
        extended_additional_count = extended_additional_count + 1
        extended_limit = limit + extended_additional_count
    else:
        extended_limit = limit

    return _PaginationParams(
        total_omit=total_omit,
        offset=offset,
        limit=limit if limit != -1 else None,
        extend_offset=extended_offset,
        extend_limit=extended_limit,
        extend_include=extend_include,
    )


async def a_response_paginated[PV: (list, Query, ModelQuerySet, Select)](
    collection: PV,
    params: dict | None = None,
    db_session: SAAsyncSession | None = None,  # alchemy session
    count_expr: Callable[[PV], Awaitable[int]] | None = None,
    db_as_rows: bool = False,
) -> PaginationResult:
    """Paginate an async collection and build the pagination result dictionary.

    Async counterpart of :func:`response_paginated` for ``Select`` collections
    and plain lists. Limit/offset/total-omit parameters are resolved from
    ``params`` through the private ``_response_pagination_params`` helper.

    Args:
        collection: ``Select`` query or list to paginate.
        params: Dictionary with pagination parameter keys (limit/offset/
            total-omit); when omitted, parameter extraction raises.
        db_session: Async SQLAlchemy session, required for ``Select``
            collections whenever the total count is computed.
        count_expr: Optional async callable computing the total count for a
            ``Select`` collection; defaults to ``func.count()`` over a
            de-ordered subquery of the collection.
        db_as_rows: Fetch result rows instead of scalars (``execute`` instead
            of ``scalars``) for ``Select`` collections.

    Returns:
        Dictionary with the settings-driven total/offset/limit/items keys.

    Raises:
        ProgrammingError: Raised bare when no params are provided (delegated
            to ``_response_pagination_params``, reason logged as "Either
            request or params should be provided"), or when a ``Select``
            collection requires the total count but ``db_session`` is None
            (reason logged as "db_session cannot be None for Select
            pagination").
        InvalidParamValueError: Delegated from ``_response_pagination_params``
            for invalid offset (< 0) or limit (< -1, or above
            ``LAMB_PAGINATION_LIMIT_MAX``) values; ``error_details`` carries
            the offending settings key.
        NotImplementedError: Raised bare when the collection is neither a
            ``Select`` nor a ``list``.
    """

    # prepare
    _p = _response_pagination_params(params=params)
    offset = _p.offset
    limit = _p.limit
    total_omit = _p.total_omit

    # prepare result container
    result = {
        settings.LAMB_PAGINATION_KEY_TOTAL: None,
        settings.LAMB_PAGINATION_KEY_OFFSET: offset,
        settings.LAMB_PAGINATION_KEY_LIMIT: limit,
        settings.LAMB_PAGINATION_KEY_ITEMS: [],
    }

    if isinstance(collection, Select):
        # alchemy 2.0
        if db_session is None:
            logger.error("db_session cannot be None for Select pagination")
            raise ProgrammingError

        if not total_omit:
            # # previous
            # result[settings.LAMB_PAGINATION_KEY_TOTAL] = await db_session.scalar(
            #     sa.select(sa.func.count()).select_from(collection)
            # )
            # new
            # - use subquery version for sqlalchemy deprecation compatibility
            # - removes order_by to omit sorting step not required in count
            if count_expr is None:
                result[settings.LAMB_PAGINATION_KEY_TOTAL] = await db_session.scalar(
                    sa.select(sa.func.count()).select_from(collection.order_by(None).subquery())
                )
            else:
                result[settings.LAMB_PAGINATION_KEY_TOTAL] = await count_expr(collection)

        collection = collection.offset(offset)
        if limit:
            collection = collection.limit(limit)

        if not db_as_rows:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = (await db_session.scalars(collection)).all()
        else:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = (await db_session.execute(collection)).all()
    elif isinstance(collection, list):
        result[settings.LAMB_PAGINATION_KEY_TOTAL] = len(collection) if not total_omit else None

        if limit:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = collection[offset : offset + limit]
        else:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = collection[offset:]
    # elif cassandra is not None and isinstance(collection, ModelQuerySet):
    #     # Cassandra
    #     # NOTE: not checked - uncomment and check in case of usage
    #     result[settings.LAMB_PAGINATION_KEY_TOTAL] = await collection.count() if not total_omit else None
    #     if limit == -1:
    #         result[settings.LAMB_PAGINATION_KEY_ITEMS] = await collection.all()[offset:]
    #     else:
    #         result[settings.LAMB_PAGINATION_KEY_ITEMS] = await collection.all()[offset: offset + limit]
    else:
        logger.error(f"Unsupported collection type for async pagination: {collection.__class__}={collection}")
        raise NotImplementedError

    return result


def response_paginated[PV: (list, Query, ModelQuerySet, Select)](
    data: PV,
    request: LambRequest = None,
    params: dict | None = None,
    add_extended_query: bool = False,
) -> PaginationResult:
    """Pagination utility.

    Will search for limit/offset params in `request.GET` object and apply it to data, returning
    dictionary that includes info about real offset, limit, total_count, items.

    Args:
        data: Instance of list or query to be paginated.
        request: Http request (deprecated version); ``request.GET`` is used
            when ``params`` is not provided.
        params: Dictionary with params of pagination.
        add_extended_query: Flag to add to result extended version of data slice
            (including one more item from begin and and of slice).

    Returns:
        Dictionary with the settings-driven offset/limit/total/items keys
        (plus the extended-slice keys when ``add_extended_query`` is set for
        ``Query`` data).

    Raises:
        InvalidParamValueError: Raised directly for invalid offset (< 0),
            invalid limit (< -1), or a limit exceeding
            ``LAMB_PAGINATION_LIMIT_MAX``; ``error_details`` carries the
            offending settings key. Limit/offset/total-omit extraction
            delegates to ``dpath_value`` with explicit ``default`` values,
            so missing keys or conversion failures fall back to defaults
            instead of raising.
    """
    # extract params
    from lamb.utils.transformers import transform_boolean

    if request is not None and params is None:
        params = request.GET

    total_omit = dpath_value(
        params,
        settings.LAMB_PAGINATION_KEY_OMIT_TOTAL,
        str,
        transform=transform_boolean,
        default=False,
    )

    offset = dpath_value(params, settings.LAMB_PAGINATION_KEY_OFFSET, int, default=0)
    if offset < 0:
        raise InvalidParamValueError(
            "Invalid offset value for pagination", error_details=settings.LAMB_PAGINATION_KEY_OFFSET
        )

    limit = dpath_value(params, settings.LAMB_PAGINATION_KEY_LIMIT, int, default=settings.LAMB_PAGINATION_LIMIT_DEFAULT)
    if limit < -1:
        raise InvalidParamValueError(
            "Invalid limit value for pagination", error_details=settings.LAMB_PAGINATION_KEY_LIMIT
        )
    if limit > settings.LAMB_PAGINATION_LIMIT_MAX:
        raise InvalidParamValueError(
            "Invalid limit value for pagination - exceed max available",
            error_details=settings.LAMB_PAGINATION_KEY_LIMIT,
        )

    # calculate extended values
    extended_additional_count = 0
    if offset > 0:
        extended_offset = offset - 1
        extended_additional_count = extended_additional_count + 1
    else:
        extended_offset = offset

    if limit != -1:
        extended_additional_count = extended_additional_count + 1
        extended_limit = limit + extended_additional_count
    else:
        extended_limit = limit

    # prepare result container
    result = OrderedDict()
    result[settings.LAMB_PAGINATION_KEY_OFFSET] = offset
    result[settings.LAMB_PAGINATION_KEY_LIMIT] = limit

    if isinstance(data, Query):
        # SQL
        if not total_omit:
            result[settings.LAMB_PAGINATION_KEY_TOTAL] = data.count()
        else:
            result[settings.LAMB_PAGINATION_KEY_TOTAL] = None

        if limit == -1:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = data.offset(offset).all()
        else:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = data.offset(offset).limit(limit).all()

        if add_extended_query:
            if extended_limit == -1:
                result[settings.LAMB_PAGINATION_KEY_ITEMS_EXTENDED] = data.offset(extended_offset).all()
            else:
                result[settings.LAMB_PAGINATION_KEY_ITEMS_EXTENDED] = (
                    data.offset(extended_offset).limit(extended_limit).all()
                )
    elif cassandra is not None and isinstance(data, ModelQuerySet):
        # Cassandra

        result[settings.LAMB_PAGINATION_KEY_TOTAL] = data.count() if not total_omit else None
        if limit == -1:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = data.all()[offset:]
        else:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = data.all()[offset : offset + limit]
    elif isinstance(data, list):
        # List

        if not total_omit:
            result[settings.LAMB_PAGINATION_KEY_TOTAL] = len(data)
        else:
            result[settings.LAMB_PAGINATION_KEY_TOTAL] = None

        if limit == -1:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = data[offset:]
        else:
            result[settings.LAMB_PAGINATION_KEY_ITEMS] = data[offset : offset + limit]

        if add_extended_query:
            if extended_limit == -1:
                result[settings.LAMB_PAGINATION_KEY_ITEMS_EXTENDED] = data[offset:]
            else:
                result[settings.LAMB_PAGINATION_KEY_ITEMS_EXTENDED] = data[
                    extended_offset : extended_offset + extended_limit
                ]
    else:
        result = data

    return result


Sorter = tuple[str, Callable]


def _get_instance_sorting_attribute_names(ins: object) -> list[str]:
    # TODO: add support for instance and model class params
    # TODO: cache results
    # discover sortable attributes
    sortable_attributes = set()

    # append columns
    sortable_attributes.update(set(ins.mapper.column_attrs.values()))

    # append hybrid attributes
    sortable_attributes.update({ormd for ormd in ins.all_orm_descriptors if type(ormd) == hybrid_property})

    result = []
    for ormd in sortable_attributes:
        if isinstance(ormd, Column):
            orm_attr_name = ormd.name
        elif isinstance(ormd, ColumnProperty | QueryableAttribute):
            orm_attr_name = ormd.key
        elif isinstance(ormd, hybrid_property):
            orm_attr_name = ormd.__name__
        else:
            logger.warning(f"Unsupported orm_descriptor type: {ormd, ormd.__class__}")
            raise ServerError("Could not serialize data")
        result.append(orm_attr_name)

    return result


def _sorting_parse_sorter(raw_sorting_descriptor: str, model_inspection) -> Sorter:
    """Parse single sorting descriptor"""
    # check against regex and extract field and function
    full_regex = re.compile(r"^\w+{\w+}$")
    short_regex = re.compile(r"^\w+$")
    if full_regex.match(raw_sorting_descriptor) is not None:
        index = raw_sorting_descriptor.index("{")
        field = raw_sorting_descriptor[:index]
        sort_functor = raw_sorting_descriptor[index + 1 : -1]
    elif short_regex.match(raw_sorting_descriptor) is not None:
        field = raw_sorting_descriptor
        sort_functor = "desc"
    else:
        raise InvalidParamValueError(
            f"Invalid sorting descriptor format {raw_sorting_descriptor}",
            error_details={"key_path": "sorting", "descriptor": raw_sorting_descriptor},
        )

    # check against meta data
    sortable_attributes = _get_instance_sorting_attribute_names(model_inspection)
    field = field.lower()
    if field not in sortable_attributes:
        raise InvalidParamValueError(
            f"Invalid sorting_field value for descriptor {raw_sorting_descriptor}. Not found in model",
            error_details={"key_path": "sorting", "descriptor": raw_sorting_descriptor, "field": field},
        )

    sort_functor = sort_functor.lower()
    if sort_functor not in ["asc", "desc"]:
        raise InvalidParamValueError(
            f"Invalid sorting_direction value for descriptor {raw_sorting_descriptor}. Should be one [asc or desc]",
            error_details={"key_path": "sorting", "descriptor": raw_sorting_descriptor},
        )

    sort_functor = asc if sort_functor == "asc" else desc

    return field, sort_functor


def _sorting_parse_descriptors(raw_sorting_descriptors: str | None, model_inspection) -> list[Sorter]:
    """Parse list of sorting descriptors"""
    # early return and check params
    if raw_sorting_descriptors is None:
        return []
    if not isinstance(raw_sorting_descriptors, str):
        logger.warning(f"Invalid sorting descriptors type received: {raw_sorting_descriptors}")
        raise InvalidParamTypeError("Invalid sorting descriptors type")
    raw_sorting_descriptors = unquote(raw_sorting_descriptors)  # dirty hack for invalid arg transfer
    raw_sorting_descriptors = raw_sorting_descriptors.lower()

    # parse data
    sorting_descriptors_list = raw_sorting_descriptors.split(",")
    sorting_descriptors_list = [sd for sd in sorting_descriptors_list if len(sd) > 0]
    result = []
    for sd in sorting_descriptors_list:
        result.append(_sorting_parse_sorter(sd, model_inspection))
    return result


def _sorting_apply_sorters(
    sorters: list[Sorter],
    query: Query,
    model_class: DeclarativeMeta,
    check_duplicate: bool = True,
) -> Query:
    applied_sort_fields: list[str] = []
    for _sorting_field, _sorting_functor in sorters:
        if _sorting_field in applied_sort_fields and check_duplicate:
            logger.debug(f"skip duplicate sorting field: {_sorting_field}")
            continue
        logger.debug(f"apply sorter: {_sorting_field, _sorting_functor}")
        query = query.order_by(_sorting_functor(getattr(model_class, _sorting_field)))
        applied_sort_fields.append(_sorting_field)
    return query


SV = TypeVar("SV", Query, Select)


def response_sorted[SV: (Query, Select)](
    query: SV,
    model_class: DeclarativeMeta,
    params: dict,
    default_sorting: str | None = None,
    **kwargs,
) -> SV:
    """Apply order-by sortings to a sqlalchemy query instance from a params dictionary.

    Sorting descriptors are taken from the params dictionary
    (``LAMB_SORTING_KEY``) and from the optional ``start_sorting``/
    ``final_sorting`` kwargs; when no client descriptors are provided,
    ordering falls back to the primary key.

    Args:
        query: SQLAlchemy query instance to be sorted.
        model_class: Model class for columns introspection.
        params: Dictionary that contains params of sorting.
        default_sorting: Default sorting descriptors.
        **kwargs: Optional ``start_sorting`` (applied before all other
            descriptors) and ``final_sorting`` (final step; defaults to
            ordering by the primary key of the model class) descriptors.

    Returns:
        The query instance with the resolved order-by applied.

    Raises:
        ServerError: Raised bare when ``params`` is not a dict,
            ``model_class`` is not a ``DeclarativeMeta``, or ``query`` is
            neither ``Query`` nor ``Select`` (each with a dedicated
            "Improperly configured ..." message).
        InvalidParamValueError: Delegated from the private descriptor parsers
            for a malformed sorting descriptor or an unknown
            sorting field/direction (``error_details`` carries the key path,
            descriptor, and field/direction).
    """
    # check params
    if not isinstance(params, dict):
        raise ServerError("Improperly configured sorting params dictionary")
    if not isinstance(model_class, DeclarativeMeta):
        raise ServerError("Improperly configured model class meta-data for sorting introspection")
    if not isinstance(query, Query | Select):
        raise ServerError("Improperly configured query item for sorting")

    # prepare inspection and container
    model_inspection = inspect(model_class)

    # discover and apply start sorters
    all_sorters: list[Sorter] = []
    start_sorters = _sorting_parse_descriptors(
        raw_sorting_descriptors=kwargs.get("start_sorting"), model_inspection=model_inspection
    )
    logger.debug(f"sorters parsed start_sorting: {start_sorters}")
    all_sorters.extend(start_sorters)

    # discover and apply client sorters
    client_sorters = _sorting_parse_descriptors(
        raw_sorting_descriptors=dpath_value(params, settings.LAMB_SORTING_KEY, str, default=default_sorting),
        model_inspection=model_inspection,
    )
    logger.debug(f"sorters parsed client_sorters: {client_sorters}")
    all_sorters.extend(client_sorters)

    # discover and apply final sorters
    final_sorters = []
    if "final_sorting" in kwargs:
        # final_sorting exist - should parse and apply descriptors
        final_sorting_descriptors = kwargs["final_sorting"]
        if final_sorting_descriptors is not None:
            final_sorters = _sorting_parse_descriptors(
                raw_sorting_descriptors=final_sorting_descriptors, model_inspection=model_inspection
            )
            logger.debug(f"sorters parsed final_sorters [explicit]: {final_sorters}")
    else:
        # if final sorting omitted - use primary key
        primary_key_columns = [c.name for c in model_inspection.primary_key]
        primary_key_descriptors = ",".join([f"{pk_column}{{desc}}" for pk_column in primary_key_columns])
        primary_key_sorters = _sorting_parse_descriptors(
            raw_sorting_descriptors=primary_key_descriptors, model_inspection=model_inspection
        )
        logger.debug(f"sorters parsed final_sorters [implicit pkey]: {final_sorters}")
        final_sorters = primary_key_sorters

    # apply sorters
    all_sorters.extend(final_sorters)
    query = _sorting_apply_sorters(sorters=all_sorters, query=query, model_class=model_class, check_duplicate=True)

    return query


def response_filtered[SV: (Query, Select)](
    query: SV,
    filters: list[object],
    request: LambRequest | None = None,
    params: dict | None = None,
) -> SV:
    """Apply filter instances to a query based on request params.

    Args:
        query: SQLAlchemy query instance to be filtered.
        filters: List of ``Filter`` instances applied in order.
        request: Http request; ``request.GET`` is used when ``params`` is
            not provided.
        params: Dictionary with filtering params.

    Returns:
        The query instance with all filters applied.

    Raises:
        ServerError: Raised bare when ``query`` is neither ``Query`` nor
            ``Select``, or when an item of ``filters`` is not a ``Filter``
            instance (each with a dedicated "Improperly configured ..."
            message).
        InvalidParamValueError: Propagated unwrapped from
            ``Filter.apply_to_query`` implementations (e.g. multi-valued
            range comparisons in ``FieldValueFilter``).
        InvalidParamTypeError: Propagated unwrapped from ``Filter`` param
            extraction/conversion (``get_param_value`` wraps conversion
            failures ``from e``).
        InvalidBodyStructureError: Propagated unwrapped from JSON filter
            descriptor parsing (``JsonDataFilter``).
    """

    # TODO: fix typing for filters
    # TODO: auto discover request params if not provided
    # import lamb.utils.filters
    # from lamb.utils.filters import Filter
    # filters: List[Filter] = filters
    # check params override
    from lamb.utils.filters import Filter

    if request is not None and params is None:
        params = request.GET

    if not isinstance(query, Query | Select):
        logger.warning(f"Invalid query data type: {query}")
        raise ServerError("Improperly configured query item for filtering")

    for f in filters:
        if not isinstance(f, Filter):
            logger.warning(f"Invalid filters item data type: {f}")
            raise ServerError("Improperly configured filters for filtering")

    # apply filters
    for f in filters:
        query = f.apply_to_query(query=query, params=params)

    return query


# content/response encoding
CONTENT_ENCODING_JSON = "application/json"
CONTENT_ENCODING_XML = "application/xml"
CONTENT_ENCODING_MULTIPART = "multipart/form-data"


def _get_encoding_for_header(request: HttpRequest, header: str) -> str:
    """Extract header value from request and interpret it as encoding value
    :raises InvalidParamTypeError: In case header value is not of type string
    """
    # check param types
    if not isinstance(request, HttpRequest):
        raise InvalidParamTypeError("Invalid request instance datatype to determine encoding")
    if not isinstance(header, str):
        raise InvalidParamTypeError("Invalid header datatype to determine encoding")

    # extract header
    header = header.upper()
    header_value = request.META.get(header, "application/json")
    if not isinstance(header_value, str):
        raise InvalidParamTypeError("Invalid datatype of header value to determine encoding")

    header_value = header_value.lower()
    prefix_mapping = {
        "application/json": CONTENT_ENCODING_JSON,
        "application/xml": CONTENT_ENCODING_XML,
        "text/xml": CONTENT_ENCODING_XML,
        "multipart/form-data": CONTENT_ENCODING_MULTIPART,
    }
    result = header_value
    for key, value in prefix_mapping.items():
        if header_value.startswith(key):
            result = value
            break

    return result


def get_request_body_encoding(request: HttpRequest) -> str:
    """Extract request body encoding operating over Content-Type HTTP header.

    Args:
        request: Django ``HttpRequest`` whose ``CONTENT_TYPE`` header is
            inspected (defaults to ``application/json`` when absent).

    Returns:
        The resolved content encoding string.

    Raises:
        InvalidParamTypeError: Propagated unwrapped from the private
            ``_get_encoding_for_header`` (raised bare there) when ``request``
            is not an ``HttpRequest``, the header name is not a ``str``, or
            the header value is not a ``str``.
    """
    return _get_encoding_for_header(request, "CONTENT_TYPE")


def get_request_accept_encoding(request: HttpRequest) -> str:
    """Extract request accept encoding operating over Http-Accept HTTP header.

    Args:
        request: Django ``HttpRequest`` whose ``HTTP_ACCEPT`` header is
            inspected (defaults to ``application/json`` when absent).

    Returns:
        The resolved content encoding string.

    Raises:
        InvalidParamTypeError: Propagated unwrapped from the private
            ``_get_encoding_for_header`` (raised bare there) when ``request``
            is not an ``HttpRequest``, the header name is not a ``str``, or
            the header value is not a ``str``.
    """
    return _get_encoding_for_header(request, "HTTP_ACCEPT")


def get_current_request() -> LambRequest | None:
    """Return the request bound to the current context by the middleware chain.

    Delegates to ``LambGRequestMiddleware.get_request``, which reads the
    request context variable (default ``None``); no exceptions are raised.

    Returns:
        The current request, or ``None`` when no request is attached.
    """
    return LambGRequestMiddleware.get_request(None)


# datetime
def datetime_end(value: date | datetime) -> datetime:
    """Normalize a date/datetime to the end of its day (23:59:59.999999).

    Args:
        value: Date or datetime to normalize (its tzinfo is preserved).

    Returns:
        A ``datetime`` set to 23:59:59.999999 of the input's day.

    Raises:
        InvalidParamTypeError: Raised bare when ``value`` is neither a
            ``date`` nor a ``datetime`` (reason "Invalid data type for
            date/datetime convert").
    """
    if not isinstance(value, (date | datetime)):
        raise InvalidParamTypeError("Invalid data type for date/datetime convert")

    return datetime(
        year=value.year,
        month=value.month,
        day=value.day,
        hour=23,
        minute=59,
        second=59,
        microsecond=999,
        tzinfo=getattr(value, "tzinfo", None),
    )


def datetime_begin(value: date | datetime) -> datetime:
    """Normalize a date/datetime to the beginning of its day (00:00:00).

    Args:
        value: Date or datetime to normalize (its tzinfo is preserved).

    Returns:
        A ``datetime`` set to 00:00:00 of the input's day.

    Raises:
        InvalidParamTypeError: Raised bare when ``value`` is neither a
            ``date`` nor a ``datetime`` (reason "Invalid data type for
            date/datetime convert").
    """
    if not isinstance(value, (date | datetime)):
        raise InvalidParamTypeError("Invalid data type for date/datetime convert")

    return datetime(
        year=value.year,
        month=value.month,
        day=value.day,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
        tzinfo=getattr(value, "tzinfo", None),
    )


# other


def get_settings_value(*names, req_type: Callable | None = None, allow_none: bool = True, **kwargs):
    """Resolve the first existing setting value from a list of candidate names.

    Supports deprecated-name fallback: when multiple names are given, the
    first is the target and the rest are treated as deprecated aliases —
    each successful non-target lookup emits a ``DeprecationWarning``.

    Args:
        *names: Setting name(s) to look up, in priority order.
        req_type: Optional callable applied to the resolved value via
            ``dpath_value``.
        allow_none: Whether ``None`` values are acceptable (forwarded to
            ``dpath_value``).
        **kwargs: Extra keyword arguments forwarded to ``dpath_value``
            (e.g. ``default``).

    Returns:
        The resolved setting value, converted when ``req_type`` is provided.

    Raises:
        InvalidParamValueError: Raised bare when no setting name is provided
            (reason "At least one setting name required").
        ImproperlyConfiguredError: Raised when no candidate name resolves —
            bare after all names are exhausted, or wrapped ``from e`` when
            ``dpath_value`` failed with an exception outside the tolerated
            ``ImportError``/``AttributeError``/
            ``InvalidBodyStructureError`` set (e.g. ``InvalidParamTypeError``
            on ``req_type`` conversion); the original exception is preserved
            in ``__cause__``.
    """
    if len(names) == 0:
        raise InvalidParamValueError("At least one setting name required")
    elif len(names) == 1:
        names_msg = names[0]
    else:
        names_msg = f"{names[0]} ({'/'.join(names[1:])})"

    # check deprecations
    if len(names) > 1:
        target_setting_name = names[0]
        for name in names[1:]:
            try:
                _ = dpath_value(settings, key_path=name, req_type=req_type, allow_none=allow_none, **kwargs)
                warnings.warn(
                    f"Usage of deprecated settings name discovered {name}, use {target_setting_name} instead. "
                    f"If default or explicit value exist - value under {name} would be ignored",
                    DeprecationWarning,
                    stacklevel=2,
                )
            except ImportError, AttributeError, InvalidBodyStructureError:
                continue

    # extract value
    for index, name in enumerate(names):
        try:
            result = dpath_value(settings, key_path=name, req_type=req_type, allow_none=allow_none, **kwargs)
            if index > 0:
                warnings.warn(
                    f"Use of deprecated settings param {name}, use {names[0]} instead", DeprecationWarning, stacklevel=2
                )
            return result
        except ImportError, AttributeError, InvalidBodyStructureError:
            continue
        except Exception as e:
            raise ImproperlyConfiguredError(
                f"Could not locate {names_msg} settings value with params:"
                f" req_type={req_type}, allow_none={allow_none}, kwargs={kwargs}"
            ) from e
    raise ImproperlyConfiguredError(f"Could not locate {names_msg} settings value")


def inject_app_defaults(application: str):
    """Inject an application's default settings into the Django settings chain.

    Imports ``<application>.settings`` and copies every uppercase attribute
    into ``django.conf.global_settings`` (and into the active settings when
    not already present), then re-adapts the dpath dict implementation.
    Missing settings modules are silently skipped (``ImportError`` is
    swallowed).

    Args:
        application: Application package name whose ``settings`` module
            provides the defaults.

    Returns:
        None.

    Raises:
        ImproperlyConfiguredError: Propagated unwrapped from
            ``adapt_dict_impl`` when ``LAMB_DPATH_DICT_ENGINE`` holds an
            unknown engine value (raised bare, outside the ``ImportError``
            guard).
    """
    try:
        __import__(f"{application}.settings")
        import sys

        # Import our defaults, project defaults, and project settings
        _app_settings = sys.modules[f"{application}.settings"]
        _def_settings = sys.modules["django.conf.global_settings"]
        _settings = sys.modules["django.conf"].settings

        # Add the values from the application.settings module
        for _k in dir(_app_settings):
            if _k.isupper():
                # Add the value to the default settings module
                setattr(_def_settings, _k, getattr(_app_settings, _k))

                # Add the value to the settings, if not already present
                if not hasattr(_settings, _k):
                    setattr(_settings, _k, getattr(_app_settings, _k))

        from lamb.utils.dpath import adapt_dict_impl

        adapt_dict_impl()
    except ImportError:
        # Silently skip failing settings modules
        pass


def inject_date_format():
    """Patch the response date format to respect glibc usage on the platform.

    ``platform.libc_ver()`` detects glibc, whose ``strftime`` does not honor
    the ``%Y`` zero-padding behavior other libcs have; when glibc is
    detected, ``LAMB_RESPONSE_DATE_FORMAT`` is rewritten from ``%Y`` to
    ``%4Y`` and a warning is logged. Using ``libc_ver()`` keys the patch off
    the C library actually in use rather than the OS as a proxy.

    Returns:
        None.
    """
    # using libc_ver() means you are not using the OS as a proxy for which libc
    # library Python is using. And so your code will work on any OS, regardless
    # of which libc library has been used.
    if platform.libc_ver()[0] == "glibc":
        # use a glibc-only format option to get a 4 digit year
        logger.warning("Patching LAMB_RESPONSE_DATE_FORMAT to respect glibc usage on platform ")
        settings.LAMB_RESPONSE_DATE_FORMAT = settings.LAMB_RESPONSE_DATE_FORMAT.replace("%Y", "%4Y")


def check_device_info_versions_above(
    source: Any,
    versions: list[tuple[str, int]],
    default: bool,
    skip_options: bool = True,
) -> bool:
    """Application versions check function.

    If request/device_info object has info about platform and app build, it
    checks compatibility of versions: for matched platforms the ``app_build``
    field is compared and True/False is returned depending on the result.

    Args:
        source: ``HttpRequest`` instance (its ``lamb_device_info`` attribute
            is used) or a ``DeviceInfo`` object.
        versions: List of ``(platform, min_app_build)`` tuples defining the
            compatibility floor per platform.
        default: Value used when device_info, platform, or app_build is
            missing.
        skip_options: When True (default), OPTIONS requests short-circuit
            to True.

    Returns:
        True when every matched platform satisfies its version floor;
        ``default`` when the required device_info data is missing; False
        when a matched platform's build is below the floor.

    Raises:
        ServerError: Raised bare when ``source`` is neither an ``HttpRequest``
            nor a ``DeviceInfo`` object (reason "Invalid object received for
            version checking"). Per-entry errors inside the versions loop
            are logged and skipped, never raised.
    """

    from lamb.types.device_info_type import DeviceInfo

    # prepare params
    if isinstance(source, HttpRequest):
        if skip_options and source.method == "OPTIONS":
            return True
        _source = getattr(source, "lamb_device_info", None)
    else:
        _source = source

    if not isinstance(_source, DeviceInfo | None.__class__):
        logger.warning(f"received object: {source, source.__class__}")
        raise ServerError("Invalid object received for version checking")

    # early return
    if source is None:
        return default
    if _source.app_build is None:
        return default
    if _source.device_platform is None:
        return default

    for min_v in versions:
        try:
            _platform = min_v[0].lower()
            _min_app_build = int(min_v[1]) if not isinstance(min_v[1], int | float) else min_v[1]
            if _source.device_platform.lower() == _platform and _min_app_build > _source.app_build:
                return False
        except Exception:
            logger.exception(f"Skip above version checking for {min_v} cause of invalid structure")
            continue

    return True


def humanize_bytes(num, suffix="b"):
    """Format a byte count into a human-readable string with binary units.

    Args:
        num: Byte count to format.
        suffix: Unit suffix appended to the result (default "b").

    Returns:
        String such as "1.5M" — the value scaled by successive 1024x steps
        (K, M, G, T, P, E, Z, Y).
    """
    for unit in ("", "K", "M", "G", "T", "P", "E", "Z"):
        if abs(num) < 1024.0:
            return f"{num:3.1f}{unit}{suffix}"
        num /= 1024.0
    return f"{num:.1f}Y{suffix}"


BANK_CARDS_REGEX_MAPPING = {
    "VISA": re.compile(r"^4[0-9]{12}(?:[0-9]{3})?$"),
    "MASTER CARD": re.compile(r"^(?:5[1-5][0-9]{2}|222[1-9]|22[3-9][0-9]|2[3-6][0-9]{2}|27[01][0-9]|2720)[0-9]{12}$"),
    "AMERICAN EXPRESS": re.compile(r"^3[47][0-9]{13}$"),
    "JCB": re.compile(r"^(?:2131|1800|35\d{3})\d{11}$"),
    "DINERS CLUB": re.compile(r"^3(?:0[0-5]|[68][0-9])[0-9]{11}$"),
    "DISCOVER": re.compile(r"^6(?:011|5[0-9]{2})[0-9]{12}$"),
    "MIR": re.compile(r"^220[0-4][0-9]{12}$"),
}


def bank_card_type_parse(masked_pan: str) -> str | None:
    """Detect the bank card type from a masked PAN string.

    Strips masking characters, pads the card number from the last unknown
    symbol, and matches the result against the known card regex mapping.

    Args:
        masked_pan: Masked card number (e.g. "411111******1111").

    Returns:
        The card type name (e.g. "VISA", "MASTER CARD") or None when no
        pattern matches.
    """
    # replace masking symbols
    _pan = masked_pan
    _pan = _pan.replace("-", "")
    _pan = _pan.replace(" ", "")
    _pan = _pan.replace("X", "*")

    # padding from last unknown symbol
    if len(_pan) < 16 and "*" in _pan:
        last_index = _pan.rindex("*")
        _pan = _pan[:last_index] + "*" * (16 - len(_pan)) + _pan[last_index:]

    # finally replace
    _pan = _pan.replace("*", "0")
    card_type = None
    for result, regex in BANK_CARDS_REGEX_MAPPING.items():
        if regex.match(_pan) is not None:
            card_type = result
            break

    return card_type


# time cached
_timed_lru_cache_functions: dict[Callable, Callable] = {}


def timed_lru_cache(**timedelta_kwargs):
    """Decorator factory adding a TTL-based cache refresh on top of ``lru_cache``.

    The wrapped function is cached without a size limit; the cache is cleared
    on the first call at or after ``next_update`` (initially now plus the
    timedelta), after which the refresh window is recalculated.

    Args:
        **timedelta_kwargs: Keyword arguments forwarded to
            ``datetime.timedelta`` defining the cache lifetime (e.g. hours=1).

    Returns:
        Decorator wrapping the target function in a TTL-cleared ``lru_cache``.
    """

    def _wrapper(func):
        update_delta = timedelta(**timedelta_kwargs)
        next_update = datetime.now(tz=TZ_UTC) + update_delta
        func_full_name = f"{sys.modules[func.__module__].__name__}.{func.__name__}"
        logger.debug(f"timed_lru_cache initial update calculated: {func_full_name} -> {next_update}")
        # Apply @lru_cache to func with no cache size limit
        func_lru_cached = functools.lru_cache(None)(func)

        _timed_lru_cache_functions[func] = func_lru_cached
        logger.debug(f"time cached functions: {_timed_lru_cache_functions}")

        @functools.wraps(func_lru_cached)
        def _wrapped(*args, **kwargs):
            nonlocal next_update
            now = datetime.now(tz=TZ_UTC)
            if now >= next_update:
                func_lru_cached.cache_clear()
                next_update = now + update_delta
                logger.debug(f"timed_lru_cache next update calculated: {func_full_name} -> {next_update}")
            return func_lru_cached(*args, **kwargs)

        return _wrapped

    return _wrapper


def timed_lru_cache_clear():
    """Clear the caches of all functions wrapped by ``timed_lru_cache``.

    Returns:
        None; logs a warning listing each cleared function.
    """
    for _func, wrapped_func in _timed_lru_cache_functions.items():
        wrapped_func.cache_clear()
        logger.warning(f"time_lru_cache cleared for: {_func} -> {wrapped_func}")


# async downloads
@enum.unique
class AsyncFallStrategy(enum.StrEnum):
    """Fallback strategy for errors raised while downloading resources."""

    RAISING = "RAISING"
    NONE = "NONE"
    EXCEPTION = "EXCEPTION"


def _handle_async_fall(e: Exception, fall_strategy: AsyncFallStrategy):
    if fall_strategy == AsyncFallStrategy.RAISING:
        raise e
    elif fall_strategy == AsyncFallStrategy.NONE:
        return None
    elif fall_strategy == AsyncFallStrategy.EXCEPTION:
        return e
    else:
        logger.warning(f"Invalid strategy received: {fall_strategy}")
        raise ServerError("Invalid async fall strategy mode")


@sync_to_async
def _async_request_url(
    url: str | None, timeout, fall_strategy: AsyncFallStrategy, headers: dict[str, Any] | None = None
) -> requests.Response | Exception | None:
    logger.debug(f"downloading resource from url: {url}, timeout={timeout}, headers={headers}")
    if url is None:
        return None
    else:
        try:
            headers = headers or {}
            res = requests.get(url, timeout=timeout, headers=headers)
            if res.status_code != 200:
                raise ExternalServiceError(f"Could not download resource, invalid status: {url}")
            return res
        except requests.RequestException as e:
            return _handle_async_fall(e, fall_strategy)


async def _async_request_resources(
    urls: list[str | None], timeout: int, fall_strategy: AsyncFallStrategy, headers: dict[str, Any] | None = None
) -> list[requests.Response | Exception | None]:
    tasks = []
    for url in urls:
        tasks.append(_async_request_url(url=url, timeout=timeout, headers=headers, fall_strategy=fall_strategy))
    result = await asyncio.gather(*tasks)

    return result


def async_request_urls(
    urls: list[str | None],
    timeout=30,
    headers: dict[str, Any] | None = None,
    fall_strategy: AsyncFallStrategy = AsyncFallStrategy.RAISING,
) -> list[requests.Response | Exception | None]:
    """Download multiple URLs concurrently and return raw responses or errors.

    Each URL is fetched in its own task via ``_async_request_url``; error
    handling follows ``fall_strategy`` (RAISING re-raises, NONE swallows,
    EXCEPTION collects the error instance into the result list).

    Args:
        urls: List of URLs to download (``None`` entries are tolerated and
            forwarded to the downloader).
        timeout: Per-request timeout in seconds (default 30).
        headers: Optional headers sent with every request.
        fall_strategy: ``AsyncFallStrategy`` controlling error handling.

    Returns:
        List of ``requests.Response``, exception instances, or None per URL,
        in the same order as ``urls``.

    Raises:
        ExternalServiceError: Raised inside ``_async_request_url`` for a
            non-200 response status; NOT subject to ``fall_strategy`` — it
            propagates out of ``asyncio.gather`` unwrapped.
        requests.RequestException: Re-raised unwrapped when ``fall_strategy``
            is RAISING (delegated through ``_handle_async_fall``'s bare
            ``raise e``); with NONE/EXCEPTION strategies the error is
            returned in the result list instead.
    """
    loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(
            _async_request_resources(urls=urls, timeout=timeout, headers=headers, fall_strategy=fall_strategy)
        )
    finally:
        loop.close()
    return result


def async_download_resources(
    urls: list[str | None],
    timeout=30,
    headers: dict[str, Any] | None = None,
    fall_strategy: AsyncFallStrategy = AsyncFallStrategy.RAISING,
) -> list[bytes | None]:
    """Download multiple URLs concurrently and return their raw content bytes.

    Delegates to :func:`async_request_urls`, unwrapping each successful
    response into ``response.content``; error instances are passed through
    unchanged when the strategy collects them.

    Args:
        urls: List of URLs to download.
        timeout: Per-request timeout in seconds (default 30).
        headers: Optional headers sent with every request.
        fall_strategy: ``AsyncFallStrategy`` controlling error handling.

    Returns:
        List of response content bytes (or None/error instances per URL),
        in the same order as ``urls``.

    Raises:
        ExternalServiceError: Propagated unwrapped from the delegated
            ``async_request_urls`` for a non-200 response status (bypasses
            ``fall_strategy``).
        requests.RequestException: Re-raised unwrapped under the RAISING
            strategy (delegated propagation chain).
    """
    result = async_request_urls(urls=urls, timeout=timeout, headers=headers, fall_strategy=fall_strategy)
    result = [res.content if isinstance(res, requests.Response) else res for res in result]
    return result


def async_download_images(
    urls: list[str | None],
    timeout=30,
    headers: dict[str, Any] | None = None,
    fall_strategy: AsyncFallStrategy = AsyncFallStrategy.RAISING,
) -> list[PILImage.Image | None]:
    """Download multiple URLs concurrently and open each payload as a PIL image.

    Delegates to :func:`async_download_resources`; every decoded payload is
    opened via ``PILImage.open`` over an in-memory buffer.

    Args:
        urls: List of URLs to download.
        timeout: Per-request timeout in seconds (default 30).
        headers: Optional headers sent with every request.
        fall_strategy: ``AsyncFallStrategy`` controlling error handling.

    Returns:
        List of opened ``PILImage.Image`` objects (or None/error instances
        per URL), in the same order as ``urls``.

    Raises:
        ExternalServiceError: Propagated unwrapped from the delegated
            download chain for a non-200 response status (bypasses
            ``fall_strategy``).
        requests.RequestException: Re-raised unwrapped under the RAISING
            strategy (delegated propagation chain).
        UnidentifiedImageError: Errors raised while opening a payload go
            through ``_handle_async_fall`` — re-raised unwrapped under
            RAISING, collected under EXCEPTION, swallowed under NONE.
    """
    result = async_download_resources(urls=urls, timeout=timeout, headers=headers, fall_strategy=fall_strategy)
    buffer = []
    for res in result:
        try:
            if res is None:
                buffer.append(None)
                continue
            buffer.append(PILImage.open(io.BytesIO(res)))
        except Exception as e:
            buffer.append(_handle_async_fall(e, fall_strategy))
    return buffer


def str_coercible(cls):
    """Class decorator wiring ``__str__`` to the class's ``__unicode__`` method.

    Args:
        cls: Class defining ``__unicode__`` to back its string rendering.

    Returns:
        The same class with ``__str__`` assigned from ``__unicode__``.
    """

    def __str__(self):
        return self.__unicode__()

    cls.__str__ = __str__
    return cls


def get_columns(mixed):
    """Return a collection of all Column objects for given SQLAlchemy object.

    The type of the collection depends on the type of the object to return the
    columns from.

    Args:
        mixed: SA Table object, SA Mapper, SA declarative class, SA
            declarative class instance or an alias of any of these objects.

    Returns:
        Collection of ``Column`` objects for the given SQLAlchemy object.

    Raises:
        NoInspectionAvailable: Propagated unwrapped from ``sqlalchemy.inspect``
            when the object type cannot be inspected.
    """
    if isinstance(mixed, sqlalchemy.sql.selectable.Selectable):
        try:
            return mixed.selected_columns
        except AttributeError:  # SQLAlchemy <1.4
            return mixed.c
    if isinstance(mixed, sqlalchemy.orm.util.AliasedClass):
        return sqlalchemy.inspect(mixed).mapper.columns
    if isinstance(mixed, sqlalchemy.orm.Mapper):
        return mixed.columns
    if isinstance(mixed, InstrumentedAttribute):
        return mixed.property.columns
    if isinstance(mixed, ColumnProperty):
        return mixed.columns
    if isinstance(mixed, sqlalchemy.Column):
        return [mixed]
    if not isclass(mixed):
        mixed = mixed.__class__
    return sqlalchemy.inspect(mixed).columns


def get_primary_keys(mixed):
    """Return an OrderedDict of all primary keys for given SQLAlchemy object.

    Args:
        mixed: SA Table object, SA declarative class or SA declarative class
            instance.

    Returns:
        OrderedDict of primary key name to ``Column`` mappings.

    Raises:
        NoInspectionAvailable: Propagated unwrapped from ``sqlalchemy.inspect``
            (via ``get_columns``) when the object type cannot be inspected.
    """
    return OrderedDict(((key, column) for key, column in get_columns(mixed).items() if column.primary_key))


# image utils
def image_convert_to_rgb(image: PILImage.Image) -> PILImage.Image:
    """Convert an image to RGB mode, compositing transparency onto white.

    RGBA images are pasted onto a white RGB background using their alpha
    channel as the mask; other modes are converted directly.

    Args:
        image: PIL image to convert.

    Returns:
        The image in RGB mode.
    """
    if image.mode == "RGBA":
        image.load()
        background = PILImage.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.split()[3])
        return background
    else:
        return image.convert("RGB")


def file_is_svg(file: str | BinaryIO) -> bool:
    """Detect whether an SVG file (path or binary stream) is an SVG document.

    Args:
        file: Path or binary file object to parse.

    Returns:
        True when the root element is ``svg``; parse errors yield False
        instead of raising.
    """
    try:
        tag = next(cElementTree.iterparse(file, ("start",)))[1].tag
    except cElementTree.ParseError:
        return False

    return tag == "{http://www.w3.org/2000/svg}svg"


def image_decode_base64(b64image: str, verify: bool = False) -> PILImage:
    """Decode a base64 string into a PIL image.

    Args:
        b64image: Base64-encoded image payload.
        verify: When True, verifies the image data before opening (the image
            is re-opened afterwards because verification consumes the buffer).

    Returns:
        Opened ``PILImage.Image`` instance.

    Raises:
        binascii.Error: Propagated unwrapped from ``base64.b64decode`` on an
            invalid base64 payload (subclass of ``ValueError``).
        UnidentifiedImageError: Propagated unwrapped from ``PILImage.open``
            (and from ``verify``) when the decoded bytes are not a valid
            image.
    """
    img_bytes = base64.b64decode(b64image)

    buffer = io.BytesIO(img_bytes)
    image = PILImage.open(buffer)
    if verify:
        image.verify()
        image = PILImage.open(buffer)  # verify requires to re
    return image


def get_file_mime_type(src_file: str | bytes | UploadedFile) -> str:
    """Detect the MIME type of a file given as path, bytes, or upload.

    Args:
        src_file: Source file — a filesystem path, raw bytes, or a Django
            ``UploadedFile`` (read in chunks via a temporary file).

    Returns:
        Lowercase MIME type string (e.g. "image/png").

    Raises:
        ServerError: Raised bare for unsupported source object types (reason
            "Could not determine mime-type cause of invalid object").
        InvalidParamTypeError: Raised when MIME-type detection fails for any
            other reason (reason "Could not detect mime-type of uploaded
            file"); the original exception is preserved in ``__cause__``.
        ApiError: Re-raised unwrapped — the explicit ``except ApiError:
            raise`` clause passes any ApiError raised inside the body
            through without wrapping.
    """
    import magic

    try:
        if isinstance(src_file, UploadedFile):
            with tempfile.NamedTemporaryFile() as dst:
                for chunk in src_file.chunks():
                    dst.write(chunk)
                dst.seek(0)
                buffer = dst.read()
                src_file.seek(0)
        elif isinstance(src_file, str):
            with open(src_file, "rb") as src:
                buffer = src.read()
        elif isinstance(src_file, PILImage.Image):
            buffer = io.BytesIO()
            src_file.save(buffer, format=src_file.format)
            buffer = buffer.getvalue()
        elif isinstance(src_file, bytes):
            buffer = src_file
        else:
            logger.warning(
                f"Could not determine mime-type cause of invalid object: {src_file} of class {src_file.__class__}"
            )
            raise ServerError("Could not determine mime-type cause of invalid object")

        # determine mime-type
        mime_type = magic.Magic(mime=True).from_buffer(buffer)
        mime_type = mime_type.lower()
        return mime_type
    except ApiError:
        raise
    except Exception as e:
        raise InvalidParamTypeError("Could not detect mime-type of uploaded file") from e


# timezones
TZ_MSK = zoneinfo.ZoneInfo("Europe/Moscow")
TZ_UTC = UTC


def tz_now() -> datetime:
    """Return the current local time converted to UTC.

    Returns:
        Timezone-aware current ``datetime`` in UTC.
    """
    return d_timezone.now().astimezone(TZ_UTC)
