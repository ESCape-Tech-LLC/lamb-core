import logging

from lamb.middleware.base import LambMiddlewareMixin
from lamb.types.device_info_type import device_info_factory

logger = logging.getLogger(__name__)


__all__ = ["LambDeviceInfoMiddleware"]


class LambDeviceInfoMiddleware(LambMiddlewareMixin):
    """Middleware parse and append device info and locale to request"""

    sync_capable = True
    async_capable = True

    def before_request(self, request):
        """Attach parsed device info to the request.

        Builds a device info instance via ``device_info_factory`` (which
        parses the configured ``X-Lamb-Device-*`` headers) and stores it on
        ``request.lamb_device_info`` for downstream middleware and views.

        Args:
            request: The Django request being processed.

        Raises:
            Propagates exceptions from ``device_info_factory``: its internal
                ``parse_request`` swallows parsing errors (returns ``{}``)
                and normalizes the locale before construction, while the
                standard ``DeviceInfo.__post_init__`` degrades gracefully
                (invalid/missing/unsupported values fall back to the
                default), so
                ``ServerError`` is no longer reachable from this point —
                at most a custom ``LAMB_DEVICE_INFO_CLASS`` subclass could
                raise one by overriding ``__post_init__`` with its own
                fail-fast logic.
        """
        # attach device info
        request.lamb_device_info = device_info_factory(request)
        logger.debug(f"<{self.__class__.__name__}> attached: device_info={request.lamb_device_info}")
