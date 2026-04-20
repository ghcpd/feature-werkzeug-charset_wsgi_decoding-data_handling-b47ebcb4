"""Subclasses of the base request and response objects provided by
werkzeug. The subclasses know about their charset and implement some
additional functionality like the ability to link to view functions.

The Request and Response classes support charset-aware WSGI environ
decoding, allowing the application to properly handle multibyte
encoded path segments and query strings.
"""
from os.path import dirname
from os.path import join

from jinja2 import Environment
from jinja2 import FileSystemLoader
from werkzeug._internal import _wsgi_decoding_dance
from werkzeug.local import Local
from werkzeug.local import LocalManager
from werkzeug.wrappers import Request as BaseRequest
from werkzeug.wrappers import Response as BaseResponse


local = Local()
local_manager = LocalManager([local])
template_env = Environment(
    loader=FileSystemLoader(join(dirname(__file__), "templates"))
)
exported_views = {}

# Default charset used across the coolmagic application for
# WSGI environ value decoding and response encoding.
DEFAULT_CHARSET = "utf-8"


def decode_wsgi_value(value, charset=None):
    """Decode a raw WSGI environ string using the given charset.

    WSGI environ values are native strings that may contain encoded
    byte sequences. This helper applies the WSGI decoding dance to
    properly interpret those bytes according to the specified charset.

    :param value: The raw WSGI environ string value.
    :param charset: Target charset for decoding. Defaults to the
        application-wide ``DEFAULT_CHARSET``.
    :return: The decoded string.
    """
    if charset is None:
        charset = DEFAULT_CHARSET
    if value is None:
        return ""
    return _wsgi_decoding_dance(value, charset=charset)


def export(string, template=None, **extra):
    """
    Decorator for registering view functions and adding
    templates to it.  Supports an optional ``charset`` keyword
    argument that is forwarded to the ``TemplateResponse``.
    """
    response_charset = extra.pop("response_charset", None)

    def wrapped(f):
        endpoint = f"{f.__module__}.{f.__name__}"[16:]
        if template is not None:
            old_f = f

            def f(**kwargs):
                rv = old_f(**kwargs)
                if not isinstance(rv, Response):
                    rv = TemplateResponse(
                        template,
                        response_charset=response_charset,
                        **(rv or {}),
                    )
                return rv

            f.__name__ = old_f.__name__
            f.__doc__ = old_f.__doc__
        exported_views[endpoint] = (f, string, extra)
        return f

    return wrapped


def url_for(endpoint, **values):
    """
    Build a URL.

    If the current request's charset is set, environ values used
    during URL matching will be decoded using that charset.
    """
    return local.request.url_adapter.build(endpoint, values)


class Request(BaseRequest):
    """
    The concrete request object used in the WSGI application.
    It has some helper functions that can be used to build URLs.

    The ``charset`` attribute controls how WSGI environ values such
    as ``PATH_INFO`` and ``SCRIPT_NAME`` are decoded.  This enables
    proper handling of multibyte encoded URL segments.
    """

    charset = DEFAULT_CHARSET

    def __init__(self, environ, url_adapter):
        super().__init__(environ)
        self.url_adapter = url_adapter
        local.request = self

    def get_decoded_path(self):
        """Return the request path decoded with this request's charset.

        :return: The charset-decoded path string.
        """
        return decode_wsgi_value(
            self.environ.get("PATH_INFO", ""), charset=self.charset
        )

    def get_decoded_script_name(self):
        """Return the SCRIPT_NAME decoded with this request's charset.

        :return: The charset-decoded script name string.
        """
        return decode_wsgi_value(
            self.environ.get("SCRIPT_NAME", ""), charset=self.charset
        )


class ThreadedRequest:
    """
    A pseudo request object that always points to the current
    context active request.
    """

    def __getattr__(self, name):
        if name == "__members__":
            return [x for x in dir(local.request) if not x.startswith("_")]
        return getattr(local.request, name)

    def __setattr__(self, name, value):
        return setattr(local.request, name, value)


class Response(BaseResponse):
    """
    The concrete response object for the WSGI application.

    Supports a configurable ``charset`` that controls the encoding
    of the response body and the ``Content-Type`` charset parameter.
    """

    charset = DEFAULT_CHARSET
    default_mimetype = "text/html"


class TemplateResponse(Response):
    """
    Render a template to a response.

    Accepts an optional ``response_charset`` keyword that overrides
    the default charset on the rendered response object.
    """

    def __init__(self, template_name, response_charset=None, **values):
        from coolmagic import helpers

        values.update(request=local.request, h=helpers)
        template = template_env.get_template(template_name)
        Response.__init__(self, template.render(values))
        if response_charset is not None:
            self.charset = response_charset
