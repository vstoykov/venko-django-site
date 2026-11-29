from django.conf import settings
from django.core.exceptions import MiddlewareNotUsed
from django.db import connection
from django.utils.deprecation import MiddlewareMixin
from django.utils.encoding import DjangoUnicodeDecodeError, force_bytes, force_str
from django.utils.html import strip_spaces_between_tags as minify_html


class SQLPrintingMiddleware(MiddlewareMixin):
    """
    Middleware which prints out a list of all SQL queries done
    for each view that is processed. This is only useful for debugging.
    """

    def __init__(self, *args, **kwargs):
        if not settings.DEBUG:
            raise MiddlewareNotUsed
        super().__init__(*args, **kwargs)

    def process_response(self, request, response):
        if (
            len(connection.queries) == 0
            or request.path_info.startswith('/favicon.ico')
            or request.path_info.startswith(settings.STATIC_URL)
            or request.path_info.startswith(settings.MEDIA_URL)
        ):
            return response

        indentation = 2
        print(
            f"\n\n{' ' * indentation}\033[1;35m[SQL Queries for]\033[1;34m {request.path_info}\033[0m\n"
        )
        total_time = 0.0
        for query in connection.queries:
            nice_sql = query['sql'].replace('"', '').replace(',', ', ')
            sql = f"\033[1;31m[{query['time']}]\033[0m {nice_sql}"
            total_time += float(query['time'])
            print(f"{' ' * indentation}{sql}\n")
        replace_tuple = (" " * indentation, str(total_time))
        print("{}\033[1;32m[TOTAL TIME: {} seconds]\033[0m".format(*replace_tuple))
        return response


class XUACompatibleMiddleware(MiddlewareMixin):
    """
    Add a X-UA-Compatible header to the response
    This header tells to Internet Explorer to render page with latest
    possible version or to use chrome frame if it is installed.
    """

    def process_response(self, request, response):
        response['X-UA-Compatible'] = 'IE=edge,chrome=1'
        return response


class MinifyHTMLMiddleware(MiddlewareMixin):
    """
    Remove spaces between html tags

    Taken from django-pipeline but but modified to not be executed in debug.
    """

    def __init__(self, *args, **kwargs):
        if settings.DEBUG:
            raise MiddlewareNotUsed
        super().__init__(*args, **kwargs)

    def process_response(self, request, response):
        if response.has_header('Content-Type') and 'text/html' in response['Content-Type']:
            charset = response.charset
            try:
                response.content = force_bytes(
                    minify_html(force_str(response.content, encoding=charset).strip()),
                    encoding=charset,
                )
                response['Content-Length'] = len(response.content)
            except DjangoUnicodeDecodeError:
                # For some reason convertion can not be done.
                # Let's ignore the minification and return the response
                # as is.
                pass
        return response
