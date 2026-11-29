import json
import re
from functools import wraps

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.http import (
    Http404,
    HttpRequest,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseNotAllowed,
)
from django.utils.cache import patch_vary_headers
from django.utils.encoding import force_str
from django.views.decorators.http import require_safe

JSON_CONTENT_TYPE = f'application/json; charset={settings.DEFAULT_CHARSET}'


class JSONResponseMixin:
    """
    Response that will return JSON serialized value of the content.
    """

    INDENT = None

    def __init__(self, content, *args, **kwargs):
        indent = (1 if settings.DEBUG else None) if self.INDENT is None else self.INDENT
        json_content = json.dumps(
            content, cls=DjangoJSONEncoder, indent=indent, ensure_ascii=False
        )
        super().__init__(json_content, JSON_CONTENT_TYPE, *args, **kwargs)


class JSONResponse(JSONResponseMixin, HttpResponse):
    pass


class JSONResponseBadRequest(JSONResponseMixin, HttpResponseBadRequest):
    pass


def json_view(fn):
    @wraps(fn)
    def wrapper(request, *args, **kwargs):
        try:
            response = fn(request, *args, **kwargs)
        except Http404 as e:
            response = JSONResponse(
                {
                    'errors': [
                        {
                            'code': 'NOT FOUND',
                            'description': str(e),
                        }
                    ]
                },
                status=404,
            )
        if isinstance(response, HttpResponseNotAllowed):
            response = JSONResponse(
                {
                    'errors': [
                        {
                            'code': 'NOT ALLOWED',
                            'description': "Request method is not allowed",
                        }
                    ]
                },
                status=response.status_code,
            )
        if isinstance(response, HttpResponse):
            return response
        return JSONResponse(response)

    return wrapper


class APICORSMiddleware:
    """
    Add CORS headers and handle preflight OPTIONS requests for JSON/API endpoints.
    """

    ALLOW_METHODS = 'GET, HEAD, OPTIONS'
    ALLOW_HEADERS = 'Content-Type, Accept, Authorization'
    MAX_AGE = '86400'

    def __init__(self, get_response):
        self.get_response = get_response

    def is_api_request(self, request: HttpRequest) -> bool:
        return request.path_info.endswith('.json') or request.path_info.startswith('/api/')

    def _allowed_origins(self) -> set[str]:
        origins = getattr(settings, 'CORS_ALLOWED_ORIGINS', ()) or ()
        return {origin.rstrip('/') for origin in origins if origin}

    def _resolve_allow_origin(self, request: HttpRequest) -> tuple[str | None, bool]:
        if getattr(settings, 'CORS_ALLOW_ALL_ORIGINS', False):
            return '*', False
        allowed_origins = self._allowed_origins()
        if not allowed_origins:
            return None, False
        origin = request.headers.get('Origin', '').rstrip('/')
        if origin and origin in allowed_origins:
            return origin, True
        return None, True

    def __call__(self, request: HttpRequest):
        if not self.is_api_request(request):
            return self.get_response(request)

        allow_origin, vary_origin = self._resolve_allow_origin(request)

        if request.method == 'OPTIONS':
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)

        if vary_origin:
            patch_vary_headers(response, ('Origin',))

        if allow_origin:
            response['Access-Control-Allow-Origin'] = allow_origin
            if request.method == 'OPTIONS':
                response['Access-Control-Allow-Methods'] = self.ALLOW_METHODS
                response['Access-Control-Allow-Headers'] = self.ALLOW_HEADERS
                response['Access-Control-Max-Age'] = self.MAX_AGE

        return response


@json_view
@require_safe
def whoami(request: HttpRequest):
    def meta_name(m):
        return m[5:].replace('_', '-').title() if m.startswith('HTTP_') else m

    hidden_meta_re = re.compile(r'^(wsgi|uwsgi|HTTP_COOKIE|CSRF_COOKIE)')
    return {
        meta_name(meta): force_str(value)
        for (meta, value) in request.META.items()
        if not hidden_meta_re.match(meta)
    }
